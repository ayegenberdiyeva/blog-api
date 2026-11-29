from typing import Any

from rest_framework import status
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView

from apps.api_mixins import SerializerValidationMixin
from apps.auths.constants import (
    ACCESS_TOKEN_HEADER,
    REFRESH_TOKEN_HEADER,
)
from apps.auths.serializers import (
    LoginSerializer,
    ProfileSerializer,
    RegisterSerializer,
)


class UserViewSet(SerializerValidationMixin, ViewSet):
    @action(
        detail=False,
        methods=["post"],
        permission_classes=[AllowAny],
        authentication_classes=[],
    )
    def register(self, request: Request) -> Response:
        serializer = self.validated_serializer(
            RegisterSerializer,
            data=request.data,
        )
        user = self.save_validated(serializer)

        return Response(
            ProfileSerializer(user).data,
            status=status.HTTP_201_CREATED,
        )

    @action(
        detail=False,
        methods=["post"],
        permission_classes=[AllowAny],
        authentication_classes=[],
    )
    def login(self, request: Request) -> Response:
        serializer = self.validated_serializer(
            LoginSerializer,
            data=request.data,
        )
        user = serializer.validated_data["user"]
        refresh = RefreshToken.for_user(user)

        return Response(
            ProfileSerializer(user).data,
            headers={
                ACCESS_TOKEN_HEADER: str(refresh.access_token),
                REFRESH_TOKEN_HEADER: str(refresh),
            },
        )

    @action(detail=False, methods=["get", "patch"])
    def me(self, request: Request) -> Response:
        if request.method == "PATCH":
            serializer = self.validated_serializer(
                ProfileSerializer,
                data=request.data,
                instance=request.user,
                partial=True,
            )
            self.save_validated(serializer)

        return Response(ProfileSerializer(request.user).data)


class HeaderTokenRefreshView(TokenRefreshView):
    def post(
        self,
        request: Request,
        *args: Any,
        **kwargs: Any,
    ) -> Response:
        response = super().post(request, *args, **kwargs)
        if response.status_code == status.HTTP_200_OK:
            response[ACCESS_TOKEN_HEADER] = response.data["access"]
            response.data = {}
        return response
