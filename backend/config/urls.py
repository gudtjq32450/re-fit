from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from apps.accounts.v1_views import SignupV1View
from apps.catalog.views import CatalogItemListView
from apps.community.views import (
    CommentDeleteView,
    PostCommentListCreateView,
    PostDetailView,
    PostLikeView,
    PostListCreateView,
    PostRemixView,
    PostViewCountView,
    ReportCreateView,
)
from apps.recommendations.views import SessionChoiceView, SessionCreateView
from apps.studio.views import (
    DesignDetailView,
    DesignListCreateView,
    StudioEditView,
    StudioPresetListView,
)

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="swagger-ui"),

    # === 2026-12-21 Finalized REST API v1 ===
    path("api/v1/auth/signup/", SignupV1View.as_view(), name="v1-auth-signup"),
    path("api/v1/auth/token/", TokenObtainPairView.as_view(), name="v1-auth-token"),
    path("api/v1/auth/token/refresh/", TokenRefreshView.as_view(), name="v1-auth-refresh"),

    path("api/v1/catalog/items/", CatalogItemListView.as_view(), name="v1-catalog-items"),

    path("api/v1/studio/presets/", StudioPresetListView.as_view(), name="v1-studio-presets"),
    path("api/v1/studio/edits/", StudioEditView.as_view(), name="v1-studio-edits"),

    path("api/v1/sessions/", SessionCreateView.as_view(), name="v1-sessions-create"),
    path("api/v1/sessions/<int:pk>/choices/", SessionChoiceView.as_view(), name="v1-sessions-choice"),

    path("api/v1/designs/", DesignListCreateView.as_view(), name="v1-designs-list"),
    path("api/v1/designs/<int:pk>/", DesignDetailView.as_view(), name="v1-designs-detail"),

    path("api/v1/posts/", PostListCreateView.as_view(), name="v1-posts-list"),
    path("api/v1/posts/<int:pk>/", PostDetailView.as_view(), name="v1-posts-detail"),
    path("api/v1/posts/<int:pk>/view/", PostViewCountView.as_view(), name="v1-posts-view"),
    path("api/v1/posts/<int:pk>/remix/", PostRemixView.as_view(), name="v1-posts-remix"),
    path("api/v1/posts/<int:pk>/likes/", PostLikeView.as_view(), name="v1-posts-likes"),
    path("api/v1/posts/<int:pk>/comments/", PostCommentListCreateView.as_view(), name="v1-posts-comments"),
    path("api/v1/comments/<int:pk>/", CommentDeleteView.as_view(), name="v1-comments-delete"),
    path("api/v1/reports/", ReportCreateView.as_view(), name="v1-reports-create"),
]

if settings.DEBUG:
    urlpatterns += static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT)
