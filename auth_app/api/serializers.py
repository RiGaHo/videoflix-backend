"""Account input validation and documented representations."""

from django.contrib.auth import authenticate
from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError
from rest_framework import serializers
from rest_framework_simplejwt.exceptions import InvalidToken, TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import RefreshToken

from auth_app.models import User
from auth_app.services import (
    INVALID_INPUT,
    register_user,
    reset_password,
    send_reset_email,
)


class RegistrationSerializer(serializers.ModelSerializer):
    """Create inactive accounts and return the required activation token."""

    confirmed_password = serializers.CharField(
        write_only=True, trim_whitespace=False
    )

    class Meta:
        model = User
        fields = ["email", "password", "confirmed_password"]
        extra_kwargs = {
            "password": {"write_only": True, "trim_whitespace": False},
        }

    def run_validation(self, data=serializers.empty):
        """Use the same public error for all invalid registration inputs."""
        try:
            return super().run_validation(data)
        except serializers.ValidationError:
            raise serializers.ValidationError(
                {"detail": INVALID_INPUT}
            ) from None

    def validate_email(self, value):
        value = value.lower()
        if User.objects.filter(email__iexact=value).exists():
            raise serializers.ValidationError(INVALID_INPUT)
        return value

    def validate(self, attrs):
        if attrs["password"] != attrs.pop("confirmed_password"):
            raise serializers.ValidationError(INVALID_INPUT)
        validate_password(attrs["password"], User(email=attrs["email"]))
        return attrs

    def create(self, validated_data):
        try:
            return register_user(**validated_data)
        except IntegrityError:
            raise serializers.ValidationError(
                {"detail": INVALID_INPUT}
            ) from None

    def to_representation(self, instance):
        user, token = instance
        return {"user": {"id": user.pk, "email": user.email}, "token": token}


class LoginSerializer(serializers.Serializer):
    """Validate email credentials without revealing account state."""

    email = serializers.EmailField()
    password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        user = authenticate(
            request=self.context.get("request"),
            email=attrs["email"].lower(), password=attrs["password"],
        )
        if user is None:
            raise serializers.ValidationError(INVALID_INPUT)
        refresh = RefreshToken.for_user(user)
        return {
            "user": user, "refresh": refresh, "access": refresh.access_token,
        }


class RefreshSerializer(TokenRefreshSerializer):
    """Translate invalid JWTs to the documented HTTP 401 response."""

    def validate(self, attrs):
        try:
            return super().validate(attrs)
        except TokenError as error:
            raise InvalidToken() from error


class LogoutSerializer(serializers.Serializer):
    """Invalidate a refresh token without requiring an access token."""

    refresh = serializers.CharField()

    def validate(self, attrs):
        try:
            RefreshToken(attrs["refresh"]).blacklist()
        except TokenError as error:
            raise InvalidToken() from error
        return attrs


class PasswordResetSerializer(serializers.Serializer):
    """Accept an email without disclosing whether an account exists."""

    email = serializers.EmailField()

    def create(self, validated_data):
        send_reset_email(validated_data["email"])
        return validated_data


class PasswordConfirmSerializer(serializers.Serializer):
    """Validate matching passwords before consuming a reset link."""

    new_password = serializers.CharField(trim_whitespace=False)
    confirm_password = serializers.CharField(trim_whitespace=False)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["confirm_password"]:
            raise serializers.ValidationError(INVALID_INPUT)
        validate_password(attrs["new_password"])
        return attrs

    def create(self, validated_data):
        return reset_password(
            self.context["uidb64"], self.context["token"],
            validated_data["new_password"],
        )
