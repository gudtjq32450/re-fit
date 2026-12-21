import re

from django.contrib.auth import get_user_model
from django.db import IntegrityError, transaction
from django.shortcuts import get_object_or_404
from rest_framework import permissions, status
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Design, Preset

User = get_user_model()

ALLOWED_COLORS = {
    "black": "#111827",
    "navy": "#1e3a5f",
    "white": "#f8fafc",
    "cream": "#f5f0e1",
    "charcoal": "#374151",
    "khaki": "#6b705c",
    "burgundy": "#6b1f2b",
    "indigo": "#314975",
    "gray": "#94a3b8",
}
ALLOWED_SIZES = ["XS", "S", "M", "L", "XL", "2XL", "3XL"]
BLOCKED_BRANDS = [
    "supreme", "louis vuitton", "gucci", "chanel", "balenciaga",
    "nike", "adidas", "prada", "dior", "hermes", "stussy",
    "슈프림", "루이비통", "구찌", "샤넬", "발렌시아가", "나이키", "아디다스",
]

COLOR_KEYWORDS = {
    "검정": "black", "검은": "black", "블랙": "black", "black": "black",
    "네이비": "navy", "남색": "navy", "navy": "navy",
    "흰": "white", "화이트": "white", "white": "white",
    "크림": "cream", "cream": "cream",
    "차콜": "charcoal", "회색": "gray", "그레이": "gray", "gray": "gray",
    "카키": "khaki", "버건디": "burgundy", "인디고": "indigo",
}


def serialize_design(d: Design) -> dict:
    return {
        "id": d.id,
        "slot": d.slot,
        "name": d.name,
        "preset_id": d.preset_id,
        "model_code": d.preset.model.code,
        "material_code": d.preset.material.code,
        "options": d.options,
        "thumbnail": d.thumbnail,
        "revision": d.revision,
        "source_post_id": d.source_post_id,
        "updated_at": d.updated_at,
    }


class StudioPresetListView(APIView):
    """GET /api/v1/studio/presets/?model_id= (회원 전용)"""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = Preset.objects.select_related("model", "material").order_by("id")
        model_id = request.query_params.get("model_id")
        if model_id:
            if model_id.isdigit():
                qs = qs.filter(model_id=int(model_id))
            else:
                qs = qs.filter(model__code=model_id)
        data = [
            {
                "id": p.id,
                "model": {
                    "id": p.model.id,
                    "code": p.model.code,
                    "name": p.model.name,
                    "glb": p.model.glb,
                    "version": p.model.version,
                },
                "material": {
                    "id": p.material.id,
                    "code": p.material.code,
                    "name": p.material.name,
                    "texture": p.material.texture,
                    "composition": p.material.composition,
                    "gsm_weight": p.material.gsm_weight,
                },
                "allowed_sizes": p.allowed_sizes or ALLOWED_SIZES,
                "allowed_colors": p.allowed_colors or list(ALLOWED_COLORS.keys()),
                "allowed_lighting": p.allowed_lighting or ["studio", "daylight", "fluorescent", "night", "streetlight"],
                "version": p.version,
            }
            for p in qs
        ]
        return Response(data)


class StudioEditView(APIView):
    """POST /api/v1/studio/edits/ — validates brand guardrail and returns structured patch"""

    permission_classes = [permissions.IsAuthenticated]

    def post(self, request):
        draft = request.data.get("draft") or {}
        prompt = (request.data.get("prompt") or "").strip()
        revision = int(draft.get("revision", 1))

        lowered = prompt.lower()
        blocked = [b for b in BLOCKED_BRANDS if b in lowered]
        if blocked:
            return Response(
                {
                    "code": "TRADEMARK_BLOCKED",
                    "detail": f"상표권 보호 브랜드({', '.join(blocked)}) 요청은 차단되었습니다.",
                },
                status=status.HTTP_400_BAD_REQUEST,
            )

        patch = {}
        alternatives = []

        for kw, color_key in COLOR_KEYWORDS.items():
            if kw in lowered:
                patch["color"] = color_key
                break

        size_match = re.search(r"\b(XS|S|M|L|XL|2XL|3XL)\b", prompt.upper())
        if size_match:
            patch["size"] = size_match.group(1)
        elif "크게" in prompt or "키워" in prompt:
            cur = str(draft.get("size", "M")).upper()
            if cur in ALLOWED_SIZES:
                idx = min(len(ALLOWED_SIZES) - 1, ALLOWED_SIZES.index(cur) + 1)
                patch["size"] = ALLOWED_SIZES[idx]
        elif "작게" in prompt or "줄여" in prompt:
            cur = str(draft.get("size", "M")).upper()
            if cur in ALLOWED_SIZES:
                idx = max(0, ALLOWED_SIZES.index(cur) - 1)
                patch["size"] = ALLOWED_SIZES[idx]

        if not patch:
            alternatives.append("색상(예: 검은색, 네이비) 또는 사이즈(XS~3XL)를 지정해 보세요.")

        return Response(
            {
                "revision": revision,
                "patch": patch,
                "alternatives": alternatives,
            }
        )


class DesignListCreateView(APIView):
    """GET / POST /api/v1/designs/ — 계정당 최대 5슬롯 트랜잭션 잠금"""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        designs = (
            Design.objects.filter(owner=request.user)
            .select_related("preset__model", "preset__material")
            .order_by("slot")
        )
        return Response(
            {
                "limit": Design.MAX_SLOTS,
                "used": designs.count(),
                "results": [serialize_design(d) for d in designs],
            }
        )

    def post(self, request):
        name = (request.data.get("name") or "내 커스텀 디자인").strip()
        preset_id = request.data.get("preset_id")
        options = request.data.get("options") or {}
        source_post_id = request.data.get("source_post_id")

        if not preset_id:
            return Response({"detail": "preset_id가 필요합니다."}, status=status.HTTP_400_BAD_REQUEST)
        preset = get_object_or_404(Preset.objects.select_related("model", "material"), pk=preset_id)

        with transaction.atomic():
            # Lock user row to avoid concurrent slot race conditions
            User.objects.select_for_update().get(pk=request.user.pk)
            used_slots = set(
                Design.objects.filter(owner=request.user).values_list("slot", flat=True)
            )
            free_slot = next((s for s in range(1, Design.MAX_SLOTS + 1) if s not in used_slots), None)
            if free_slot is None:
                return Response(
                    {
                        "code": "DESIGN_LIMIT",
                        "limit": Design.MAX_SLOTS,
                        "used": len(used_slots),
                    },
                    status=status.HTTP_409_CONFLICT,
                )
            try:
                design = Design.objects.create(
                    owner=request.user,
                    slot=free_slot,
                    name=name,
                    preset=preset,
                    options=options,
                    source_post_id=source_post_id,
                    revision=1,
                )
            except IntegrityError:
                return Response(
                    {"code": "DESIGN_LIMIT", "limit": Design.MAX_SLOTS, "used": Design.MAX_SLOTS},
                    status=status.HTTP_409_CONFLICT,
                )

        return Response(serialize_design(design), status=status.HTTP_201_CREATED)


class DesignDetailView(APIView):
    """GET / PATCH / DELETE /api/v1/designs/{id}/ — 소유자 전용 + revision 충돌 409"""

    permission_classes = [permissions.IsAuthenticated]

    def _get_owned(self, request, pk):
        design = get_object_or_404(
            Design.objects.select_related("preset__model", "preset__material"),
            pk=pk,
        )
        if design.owner_id != request.user.id:
            return None, Response({"detail": "권한이 없습니다."}, status=status.HTTP_403_FORBIDDEN)
        return design, None

    def get(self, request, pk):
        design, err = self._get_owned(request, pk)
        if err:
            return err
        return Response(serialize_design(design))

    def patch(self, request, pk):
        with transaction.atomic():
            design, err = self._get_owned(request, pk)
            if err:
                return err

            incoming_rev = request.data.get("revision")
            if incoming_rev is None or int(incoming_rev) != design.revision:
                return Response(
                    {
                        "code": "REVISION_CONFLICT",
                        "expected_revision": design.revision,
                        "received_revision": incoming_rev,
                    },
                    status=status.HTTP_409_CONFLICT,
                )

            if "name" in request.data:
                design.name = str(request.data["name"]).strip() or design.name
            if "options" in request.data and isinstance(request.data["options"], dict):
                design.options = {**design.options, **request.data["options"]}
            if "preset_id" in request.data:
                design.preset = get_object_or_404(Preset, pk=request.data["preset_id"])
            if "thumbnail" in request.data:
                design.thumbnail = str(request.data["thumbnail"])

            design.revision += 1
            design.save()
        return Response(serialize_design(design))

    def delete(self, request, pk):
        design, err = self._get_owned(request, pk)
        if err:
            return err
        design.delete()
        return Response(status=status.HTTP_204_NO_CONTENT)
