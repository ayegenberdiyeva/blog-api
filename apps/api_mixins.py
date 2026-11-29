from typing import Any

from rest_framework import serializers
from rest_framework.exceptions import ValidationError

from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from django.db.models import Model


class SerializerValidationMixin:
    def validated_serializer(
        self,
        serializer_class: type[serializers.ModelSerializer]
        | type[serializers.Serializer],
        data: Any,
        *,
        instance: Model | None = None,
        partial: bool = False,
    ) -> Any:
        serializer = serializer_class(
            instance=instance,
            data=data,
            partial=partial,
        )
        serializer.is_valid(raise_exception=True)
        return serializer

    def save_validated(self, serializer: Any, **kwargs: Any) -> Any:
        try:
            with transaction.atomic():
                return serializer.save(**kwargs)
        except DjangoValidationError as e:
            raise ValidationError(e.messages) from e
        except IntegrityError as e:
            raise ValidationError("The data conflicts with an existing record.") from e
