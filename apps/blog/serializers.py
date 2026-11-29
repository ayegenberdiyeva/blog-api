from typing import Any

from rest_framework import serializers

from django.utils.text import slugify

from apps.auths.serializers import PublicUserSerializer
from apps.blog.constants import SLUG_FIRST_SUFFIX, SLUG_MAX_LENGTH
from apps.blog.models import Category, Comment, Post, Tag


class CategorySerializer(serializers.ModelSerializer):
    class Meta:
        model = Category
        fields = ("id", "name", "slug")


class TagSerializer(serializers.ModelSerializer):
    class Meta:
        model = Tag
        fields = ("id", "name", "slug")


class PostListSerializer(serializers.ModelSerializer):
    author = PublicUserSerializer(read_only=True)
    category = CategorySerializer(read_only=True)
    tags = TagSerializer(many=True, read_only=True)
    comments_count = serializers.IntegerField(read_only=True)

    class Meta:
        model = Post
        fields = (
            "id",
            "title",
            "slug",
            "author",
            "category",
            "tags",
            "comments_count",
            "created_at",
        )


class PostDetailSerializer(PostListSerializer):
    class Meta(PostListSerializer.Meta):
        fields = PostListSerializer.Meta.fields + (
            "body",
            "updated_at",
        )


class PostWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        fields = ("title", "body", "category", "tags", "status")

    def create(self, validated_data: dict[str, Any]) -> Post:
        base = slugify(validated_data["title"]) or "post"
        base = base[:SLUG_MAX_LENGTH]

        used_slugs = set(Post.objects.values_list("slug", flat=True))
        slug = base
        suffix = SLUG_FIRST_SUFFIX

        while slug in used_slugs:
            ending = f"-{suffix}"
            slug = f"{base[: SLUG_MAX_LENGTH - len(ending)]}{ending}"
            suffix += 1

        validated_data["slug"] = slug
        return super().create(validated_data)


class CommentSerializer(serializers.ModelSerializer):
    author = PublicUserSerializer(read_only=True)

    class Meta:
        model = Comment
        fields = ("id", "author", "body", "created_at")
        read_only_fields = ("id", "author", "created_at")


class CommentWriteSerializer(serializers.ModelSerializer):
    class Meta:
        model = Comment
        fields = ("body",)
