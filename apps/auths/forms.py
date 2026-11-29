"""Admin forms compatible with AbstractBaseUser and email login."""

from unfold.forms import UserChangeForm, UserCreationForm

from apps.auths.models import User


class AdminUserCreationForm(UserCreationForm):
    class Meta:
        model = User
        fields = ("email", "first_name", "last_name")


class AdminUserChangeForm(UserChangeForm):
    class Meta:
        model = User
        fields = "__all__"
