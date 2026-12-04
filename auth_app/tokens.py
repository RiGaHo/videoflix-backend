"""Purpose-bound account activation tokens."""

from django.contrib.auth.tokens import PasswordResetTokenGenerator


class ActivationTokenGenerator(PasswordResetTokenGenerator):
    """Invalidate activation links as soon as an account is active."""

    key_salt = "auth_app.tokens.ActivationTokenGenerator"

    def _make_hash_value(self, user, timestamp):
        """Bind tokens to account state to prevent reuse after activation."""
        value = super()._make_hash_value(user, timestamp)
        return f"{value}{user.is_active}"


activation_token = ActivationTokenGenerator()
