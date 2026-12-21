from django.conf import settings
from django.db import models


class Post(models.Model):
    class Status(models.TextChoices):
        PUBLISHED = "published", "공개"
        BLINDED = "blinded", "블라인드"
        DELETED = "deleted", "삭제됨"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_posts",
    )
    source_design = models.ForeignKey(
        "studio.Design",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="published_posts",
    )
    title = models.CharField(max_length=150)
    snapshot = models.JSONField(default=dict)
    preview = models.CharField(max_length=500, blank=True, default="")
    allow_remix = models.BooleanField(default=True)
    view_count = models.PositiveIntegerField(default=0)
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PUBLISHED)
    published_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "community_posts"
        ordering = ["-published_at", "-id"]


class PostTag(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="post_tags")
    tag = models.ForeignKey("catalog.StyleTag", on_delete=models.CASCADE, related_name="post_tags")

    class Meta:
        db_table = "community_post_tags"
        unique_together = ("post", "tag")


class Comment(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_comments",
    )
    body = models.TextField()
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "community_comments"
        ordering = ["created_at", "id"]


class Like(models.Model):
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="community_likes",
    )
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="likes")
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "community_likes"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "post"],
                name="uniq_community_like_user_post",
            )
        ]


class Report(models.Model):
    class TargetType(models.TextChoices):
        POST = "post", "게시글"
        COMMENT = "comment", "댓글"
        DESIGN = "design", "디자인"

    class Status(models.TextChoices):
        PENDING = "pending", "접수"
        REVIEWED = "reviewed", "검토중"
        BLINDED = "blinded", "블라인드 처리"

    reporter = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="submitted_reports",
    )
    target_type = models.CharField(max_length=20, choices=TargetType.choices)
    target_id = models.PositiveBigIntegerField()
    reason = models.TextField()
    status = models.CharField(max_length=20, choices=Status.choices, default=Status.PENDING)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        db_table = "community_reports"
        ordering = ["-created_at"]
