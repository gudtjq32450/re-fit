from datetime import timedelta

from django.db import transaction
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.catalog.models import Item
from apps.studio.models import Preset

from .models import Choice, Retrieval, Session


def _pick_candidates(exclude_ids=None, query_attrs=None, count=5):
    qs = Item.objects.select_related("category").order_by("id")
    if exclude_ids:
        qs = qs.exclude(id__in=exclude_ids)
    items = list(qs[:120])
    if query_attrs:
        color = str(query_attrs.get("color", "")).lower()
        garment = str(query_attrs.get("garment_type", "")).lower()
        scored = []
        for it in items:
            attrs = it.attributes or {}
            score = 0
            if color and color in str(attrs.get("color", attrs.get("baseColour", ""))).lower():
                score += 2
            if garment and garment in str(attrs.get("garment_type", it.category.name)).lower():
                score += 2
            scored.append((score, it))
        scored.sort(key=lambda x: (-x[0], x[1].id))
        items = [it for _, it in scored]

    # Prefer distinct categories for initial diversity
    picked = []
    seen_cats = set()
    for it in items:
        if it.category_id not in seen_cats:
            picked.append(it)
            seen_cats.add(it.category_id)
        if len(picked) >= count:
            break
    if len(picked) < count:
        picked_ids = {p.id for p in picked}
        for it in items:
            if it.id not in picked_ids:
                picked.append(it)
            if len(picked) >= count:
                break
    return picked


def _serialize_item(item: Item) -> dict:
    return {
        "id": item.id,
        "external_id": item.external_id,
        "category": item.category.name,
        "name": item.name,
        "image": item.image,
        "attributes": item.attributes,
    }


class SessionCreateView(APIView):
    """POST /api/v1/sessions/ — 회원 전용 취향 선택 세션 시작"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        candidates = _pick_candidates(count=5)
        session = Session.objects.create(
            owner=request.user,
            step=1,
            expires_at=timezone.now() + timedelta(hours=2),
        )
        return Response(
            {
                "session_id": session.id,
                "step": session.step,
                "candidates": [_serialize_item(c) for c in candidates],
            },
            status=status.HTTP_201_CREATED,
        )


class SessionChoiceView(APIView):
    """POST /api/v1/sessions/{id}/choices/ — 후보 선택 누적 및 3회차 이상 초안/Top-3 반환"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request, pk):
        session = get_object_or_404(Session, pk=pk)
        if session.owner_id != request.user.id:
            return Response({"detail": "권한이 없습니다."}, status=status.HTTP_403_FORBIDDEN)
        if session.expires_at < timezone.now():
            return Response({"detail": "세션이 만료되었습니다."}, status=status.HTTP_400_BAD_REQUEST)

        step = int(request.data.get("step", session.step))
        item_id = request.data.get("item_id")
        if not item_id:
            return Response({"detail": "item_id가 필요합니다."}, status=status.HTTP_400_BAD_REQUEST)

        selected = get_object_or_404(Item.objects.select_related("category"), pk=item_id)
        offered_ids = request.data.get("offered_ids")
        if offered_ids and selected.id not in [int(x) for x in offered_ids]:
            return Response(
                {"detail": "현재 후보에 없는 상품은 선택할 수 없습니다."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        with transaction.atomic():
            Choice.objects.update_or_create(
                session=session,
                step=step,
                defaults={
                    "offered_ids": offered_ids or [selected.id],
                    "selected_item": selected,
                },
            )
            exclude_ids = list(
                Choice.objects.filter(session=session).values_list("selected_item_id", flat=True)
            )
            next_step = step + 1
            session.step = next_step
            session.save(update_fields=["step"])

        # After 3 selections, return top-3 references + initial studio draft
        if step >= 3:
            refs = _pick_candidates(
                exclude_ids=exclude_ids,
                query_attrs=selected.attributes,
                count=3,
            )
            Retrieval.objects.create(
                session=session,
                item_ids=[r.id for r in refs],
                scores=[1.0, 0.85, 0.75][: len(refs)],
                model_version="attribute-match-v1",
            )
            preset = Preset.objects.order_by("id").first()
            return Response(
                {
                    "session_id": session.id,
                    "step": next_step,
                    "completed": True,
                    "draft": {
                        "preset_id": preset.id if preset else None,
                        "name": f"{selected.category.name} 커스텀 초안",
                        "options": {
                            "color": (selected.attributes or {}).get("color", "black"),
                            "size": "L",
                            "lighting": "studio",
                        },
                        "revision": 1,
                    },
                    "references": [_serialize_item(r) for r in refs],
                }
            )

        next_candidates = _pick_candidates(
            exclude_ids=exclude_ids,
            query_attrs=selected.attributes,
            count=5,
        )
        return Response(
            {
                "session_id": session.id,
                "step": next_step,
                "completed": False,
                "candidates": [_serialize_item(c) for c in next_candidates],
            }
        )
