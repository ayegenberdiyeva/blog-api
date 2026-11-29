from rest_framework import serializers, status
from rest_framework.decorators import action
from rest_framework.exceptions import NotFound
from rest_framework.permissions import (
    AllowAny,
    IsAuthenticatedOrReadOnly,
)
from rest_framework.request import Request
from rest_framework.response import Response
from rest_framework.viewsets import ViewSet

from django.core.cache import cache
from django.db.models import Count, Q, QuerySet
from django.shortcuts import get_object_or_404

from apps.api_mixins import SerializerValidationMixin
from apps.blog.constants import (
    CACHE_TIMEOUT_SECONDS,
    CATEGORIES_CACHE_KEY,
    MAX_DATABASE_ID,
    TAGS_CACHE_KEY,
)
from apps.blog.models import Category, Comment, Post, Tag
from apps.blog.pagination import PostPagination
from apps.blog.permissions import PostPermission
from apps.blog.serializers import (
    CategorySerializer,
    CommentSerializer,
    CommentWriteSerializer,
    PostDetailSerializer,
    PostListSerializer,
    PostWriteSerializer,
    TagSerializer,
)
from apps.blog.tasks import send_new_comment_email


class CachedListMixins:
    cache_key: str
    serializer_class: type[serializers.ModelSerializer]
    queryset: QuerySet

    def list(self, request: Request) -> Response:
        data = cache.get(self.cache_key)

        if data is None:
            data = list(self.serializer_class(self.queryset.all(), many=True).data)
            cache.set(self.cache_key, data, CACHE_TIMEOUT_SECONDS)

        return Response(data)


class CategoryViewSet(CachedListMixins, ViewSet):
    permission_classes = [AllowAny]
    cache_key = CATEGORIES_CACHE_KEY
    serializer_class = CategorySerializer
    queryset = Category.objects.order_by("name")


class TagViewSet(CachedListMixins, ViewSet):
    permission_classes = [AllowAny]
    cache_key = TAGS_CACHE_KEY
    serializer_class = TagSerializer
    queryset = Tag.objects.order_by("name")


class PostLookupMixin:
    def post_queryset(self) -> QuerySet[Post]:
        return (
            Post.objects.select_related("author", "category")
            .prefetch_related("tags")
            .annotate(comments_count=Count("comments"))
            .order_by("-created_at", "-pk")
        )

    def find_post(
        self,
        request: Request,
        pk: str,
        *,
        published_only: bool = False,
    ) -> Post:
        raw_pk = str(pk)

        if not raw_pk.isascii() or not raw_pk.isdecimal():
            raise NotFound()

        if len(raw_pk) > len(str(MAX_DATABASE_ID)):
            raise NotFound()

        post_id = int(raw_pk)
        if not 0 < post_id <= MAX_DATABASE_ID:
            raise NotFound()

        queryset = self.post_queryset()

        if published_only:
            queryset = queryset.filter(status=Post.Status.PUBLISHED)
        else:
            visibility = Q(status=Post.Status.PUBLISHED)

            if request.user.is_authenticated:
                visibility |= Q(author_id=request.user.pk)

            queryset = queryset.filter(visibility)

        return get_object_or_404(queryset, pk=post_id)


class PostViewSet(
    SerializerValidationMixin,
    PostLookupMixin,
    ViewSet,
):
    permission_classes = [
        IsAuthenticatedOrReadOnly,
        PostPermission,
    ]
    lookup_value_regex = r"[0-9]+"

    def list(self, request: Request) -> Response:
        queryset = self.post_queryset().filter(status=Post.Status.PUBLISHED)

        category = request.query_params.get("category")
        if category is not None:
            queryset = queryset.filter(category__slug=category)

        paginator = PostPagination()
        page = paginator.paginate_queryset(
            queryset,
            request,
            view=self,
        )
        serializer = PostListSerializer(page, many=True)

        return paginator.get_paginated_response(serializer.data)

    def retrieve(
        self,
        request: Request,
        pk: str | None = None,
    ) -> Response:
        post = self.find_post(request, pk)
        self.check_object_permissions(request, post)
        return Response(PostDetailSerializer(post).data)

    def create(self, request: Request) -> Response:
        serializer = self.validated_serializer(
            PostWriteSerializer,
            request.data,
        )
        post = self.save_validated(
            serializer,
            author=request.user,
        )
        post = self.find_post(request, str(post.pk))
        return Response(
            PostDetailSerializer(post).data,
            status=status.HTTP_201_CREATED,
        )

    def partial_update(
        self,
        request: Request,
        pk: str | None = None,
    ) -> Response:
        post = self.find_post(request, pk)
        self.check_object_permissions(request, post)

        serializer = self.validated_serializer(
            PostWriteSerializer,
            request.data,
            instance=post,
            partial=True,
        )
        self.save_validated(serializer)

        post = self.find_post(request, str(post.pk))
        return Response(PostDetailSerializer(post).data)

    def destroy(
        self,
        request: Request,
        pk: str | None = None,
    ) -> Response:
        post = self.find_post(request, pk)
        self.check_object_permissions(request, post)
        post.delete()

        return Response(status=status.HTTP_204_NO_CONTENT)

    @action(
        detail=True,
        methods=["get", "post"],
        url_path="comments",
        permission_classes=[IsAuthenticatedOrReadOnly],
    )
    def comments(
        self,
        request: Request,
        pk: str | None = None,
    ) -> Response:
        post = self.find_post(request, pk, published_only=True)

        if request.method == "GET":
            comments = (
                Comment.objects.filter(post=post)
                .select_related("author")
                .order_by("created_at", "pk")
            )
            return Response(CommentSerializer(comments, many=True).data)

        serializer = self.validated_serializer(
            CommentWriteSerializer,
            request.data,
        )
        comment = self.save_validated(
            serializer,
            post=post,
            author=request.user,
        )

        if comment.author_id != post.author_id:
            send_new_comment_email.delay(comment.pk)

        return Response(
            CommentSerializer(comment).data,
            status=status.HTTP_201_CREATED,
        )
