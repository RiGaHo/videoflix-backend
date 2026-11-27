"""Account input validation and documented representations."""

from django.contrib.auth.password_validation import validate_password
from django.db import IntegrityError
from rest_framework import serializers

from auth_app.models import User
from auth_app.services import INVALID_INPUT, register_user


class RegistrationSerializer(serializers.ModelSerializer):
    """Create inactive accounts and return the required activation token."""

    confirmed_password = serializers.CharField(write_only=True)

    class Meta:
        model = User
        fields = ["email", "password", "confirmed_password"]
        extra_kwargs = {"password": {"write_only": True}}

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
