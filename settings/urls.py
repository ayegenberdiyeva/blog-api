from django.contrib import admin
from django.urls import include, path

urlpatterns = [
    path("admin/", admin.site.urls),
    path("api/auths/v1/", include("apps.auths.urls")),
    path("api/blog/v1/", include("apps.blog.urls")),
]
