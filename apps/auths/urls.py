from rest_framework.routers import SimpleRouter

from django.urls import path

from apps.auths.views import HeaderTokenRefreshView, UserViewSet

app_name = "auths"

router = SimpleRouter(trailing_slash=False)
router.register(r"users", UserViewSet, basename="user")

urlpatterns = [
    *router.urls,
    path(
        "token/refresh",
        HeaderTokenRefreshView.as_view(),
        name="token-refresh",
    ),
]
