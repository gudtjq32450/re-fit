from django.db import transaction
from django.db.models import Count, F
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.studio.models import Design

from .models import Comment, Like, Post, Report


def serialize_post(post: Post, like_count=None) -> dict:
    return {
        "id": post.id,
        "author": {"id": post.author_id, "nickname": getattr(post.author, "username", "")},
        "title": post.title,
        "snapshot": post.snapshot,
        "preview": post.preview,
        "allow_remix": post.allow_remix,
        "view_count": post.view_count,
        "like_count": like_count if like_count is not None else post.likes.count(),
        "status": post.status,
        "published_at": post.published_at,
    }


class PostListCreateView(APIView):
    """GET 공개 목록 / POST 본인 디자인 스냅샷 게시"""

    def get_permissions(self):
        if self.request.method == "GET":
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get(self, request):
        sort = request.query_params.get("sort", "latest")
        q = (request.query_params.get("q") or "").strip()

        qs = (
            Post.objects.filter(status=Post.Status.PUBLISHED)
            .select_related("author")
            .annotate(likes_total=Count("likes"))
        )
        if q:
            qs = qs.filter(title__icontains=q)
        if sort == "popular":
            qs = qs.order_by("-likes_total", "-published_at", "-id")
        else:
            qs = qs.order_by("-published_at", "-id")

        return Response([serialize_post(p, p.likes_total) for p in qs[:50]])

    def post(self, request):
        design_id = request.data.get("design_id")
        title = (request.data.get("title") or "").strip()
        allow_remix = bool(request.data.get("allow_remix", True))

        if not design_id or not title:
            return Response(
                {"detail": "design_id와 title이 필요합니다."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        design = get_object_or_404(
            Design.objects.select_related("preset__model", "preset__material"),
            pk=design_id,
        )
        if design.owner_id != request.user.id:
            return Response({"detail": "본인 디자인만 게시할 수 있습니다."}, status=status.HTTP_403_FORBIDDEN)

        # Copy snapshot so future edits/deletions to original Design never mutate published Post
        snapshot = {
            "preset_id": design.preset_id,
            "model_code": design.preset.model.code,
            "material_code": design.preset.material.code,
            "options": dict(design.options or {}),
            "name": design.name,
        }
        post = Post.objects.create(
            author=request.user,
            source_design=design,
            title=title,
            snapshot=snapshot,
            preview=design.thumbnail,
            allow_remix=allow_remix,
            status=Post.Status.PUBLISHED,
        )
        return Response(
            {"post_id": post.id, **serialize_post(post, 0)},
            status=status.HTTP_201_CREATED,
        )


class PostDetailView(APIView):
    """GET 공개 상세 / PATCH·DELETE 작성자 전용"""

    def get_permissions(self):
        if self.request.method == "GET":
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get(self, request, pk):
        post = get_object_or_404(Post.objects.select_related("author"), pk=pk, status=Post.Status.PUBLISHED)
        return Response(serialize_post(post))

    def patch(self, request, pk):
        post = get_object_or_404(Post.objects.select_related("author"), pk=pk)
        if post.author_id != request.user.id:
            return Response({"detail": "권한이 없습니다."}, status=status.HTTP_403_FORBIDDEN)
        if "title" in request.data:
            post.title = str(request.data["title"]).strip() or post.title
        if "allow_remix" in request.data:
            post.allow_remix = bool(request.data["allow_remix"])
        post.save()
        return Response(serialize_post(post))

    def delete(self, request, pk):
        post = get_object_or_404(Post, pk=pk)
        if post.author_id != request.user.id:
            return Response({"detail": "권한이 없습니다."}, status=status.HTTP_403_FORBIDDEN)
        post.status = Post.Status.DELETED
        post.save(update_fields=["status"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class PostViewCountView(APIView):
    """POST /api/v1/posts/{id}/view/ — 원자적 조회수 +1"""

    permission_classes = [permissions.AllowAny]

    def post(self, request, pk):
        updated = Post.objects.filter(pk=pk, status=Post.Status.PUBLISHED).update(
            view_count=F("view_count") + 1
        )
        if not updated:
            return Response({"detail": "게시글을 찾을 수 없습니다."}, status=status.HTTP_404_NOT_FOUND)
        post = Post.objects.select_related("author").get(pk=pk)
        return Response(serialize_post(post))


class PostRemixView(APIView):
    """POST /api/v1/posts/{id}/remix/ — 서버 권한 재검사 후 새 초안 반환 (슬롯 미차감)"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        post = get_object_or_404(Post, pk=pk)
        if post.status != Post.Status.PUBLISHED or not post.allow_remix:
            return Response(
                {"code": "REMIX_FORBIDDEN", "detail": "이 게시글은 복제할 수 없습니다."},
                status=status.HTTP_403_FORBIDDEN,
            )
        snap = post.snapshot or {}
        return Response(
            {
                "source_post_id": post.id,
                "draft": {
                    "preset_id": snap.get("preset_id"),
                    "name": f"{post.title} (리믹스)",
                    "options": dict(snap.get("options") or {}),
                    "revision": 1,
                },
            }
        )


class PostLikeView(APIView):
    """PUT / DELETE /api/v1/posts/{id}/likes/ — 멱등 좋아요 토글"""

    permission_classes = [permissions.IsAuthenticated]

    def put(self, request, pk):
        post = get_object_or_404(Post, pk=pk, status=Post.Status.PUBLISHED)
        Like.objects.get_or_create(user=request.user, post=post)
        return Response({"liked": True, "like_count": post.likes.count()})

    def delete(self, request, pk):
        post = get_object_or_404(Post, pk=pk, status=Post.Status.PUBLISHED)
        Like.objects.filter(user=request.user, post=post).delete()
        return Response({"liked": False, "like_count": post.likes.count()})


class PostCommentListCreateView(APIView):
    """GET 공개 목록 / POST 회원 댓글 작성"""

    def get_permissions(self):
        if self.request.method == "GET":
            return [permissions.AllowAny()]
        return [permissions.IsAuthenticated()]

    def get(self, request, pk):
        post = get_object_or_404(Post, pk=pk, status=Post.Status.PUBLISHED)
        comments = post.comments.select_related("author").all()
        return Response(
            [
                {
                    "id": c.id,
                    "author": {"id": c.author_id, "nickname": getattr(c.author, "username", "")},
                    "body": c.body,
                    "created_at": c.created_at,
                }
                for c in comments
            ]
        )

    def post(self, request, pk):
        post = get_object_or_404(Post, pk=pk, status=Post.Status.PUBLISHED)
        body = (request.data.get("body") or "").strip()
        if not body:
            return Response({"detail": "댓글 내용을 입력하세요."}, status=status.HTTP_400_BAD_REQUEST)
        c = Comment.objects.create(post=post, author=request.user, body=body)
        return Response(
            {
                "id": c.id,
                "author": {"id": c.author_id, "nickname": getattr(c.author, "username", "")},
                "body": c.body,
                "created_at": c.created_at,
            },
            status=status.HTTP_201_CREATED,
        )


class CommentDeleteView(APIView):
    """DELETE /api/v1/comments/{id}/ — 작성자 전용"""

    permission_classes = [permissions.IsAuthenticated]

    def delete(self, request, pk):
        comment = get_object_or_404(Comment, pk=pk)
        if comment.author_id != request.user.id:
            return Response({"detail": "권한이 없습니다."}, status=status.HTTP_403_FORBIDDEN)
        comment.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReportCreateView(APIView):
    """POST /api/v1/reports/ — 회원 신고 접수"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        target_type = request.data.get("target_type")
        target_id = request.data.get("target_id")
        reason = (request.data.get("reason") or "").strip()
        if target_type not in dict(Report.TargetType.choices) or not target_id or not reason:
            return Response({"detail": "target_type, target_id, reason이 필요합니다."}, status=status.HTTP_400_BAD_REQUEST)
        report = Report.objects.create(
            reporter=request.user,
            target_type=target_type,
            target_id=int(target_id),
            reason=reason,
        )
        return Response({"id": report.id, "status": report.status}, status=status.HTTP_201_CREATED)
