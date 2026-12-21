from django.db.models import Q
from rest_framework import permissions, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.response import Response
from rest_framework.views import APIView

from .models import Item


class CatalogPagination(PageNumberPagination):
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class CatalogItemListView(APIView):
    """GET /api/v1/catalog/items/?category=&q= (회원 전용)"""

    permission_classes = [permissions.IsAuthenticated]

    def get(self, request):
        qs = Item.objects.select_related("category").prefetch_related("item_tags__tag").order_by("id")
        category = (request.query_params.get("category") or "").strip()
        q = (request.query_params.get("q") or "").strip()

        if category:
            qs = qs.filter(
                Q(category__name__icontains=category)
                | Q(category__parent__name__icontains=category)
            )
        if q:
            qs = qs.filter(
                Q(name__icontains=q)
                | Q(external_id__icontains=q)
                | Q(category__name__icontains=q)
            )

        paginator = CatalogPagination()
        page = paginator.paginate_queryset(qs, request)
        data = [
            {
                "id": item.id,
                "source": item.source,
                "external_id": item.external_id,
                "category": item.category.name,
                "name": item.name,
                "image": item.image,
                "attributes": item.attributes,
                "rights": item.rights,
                "tags": [it.tag.name for it in item.item_tags.all()],
            }
            for item in page
        ]
        return paginator.get_paginated_response(data)
