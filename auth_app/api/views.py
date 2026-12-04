"""Public account endpoints with explicitly declared permissions."""

from rest_framework.generics import CreateAPIView, GenericAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework_simplejwt.views import TokenViewBase

from auth_app.services import activate_user

from .cookies import clear_token_cookies, refresh_cookie, set_token_cookie
from .serializers import (
    LoginSerializer,
    LogoutSerializer,
    PasswordConfirmSerializer,
    PasswordResetSerializer,
    RefreshSerializer,
    RegistrationSerializer,
)


class RegistrationView(CreateAPIView):
    """Accept public signups with activation setup via the serializer."""
    serializer_class = RegistrationSerializer
    permission_classes = [AllowAny]
    authentication_classes = []


class ActivationView(APIView):
    """Accept emailed activation links before an account can sign in."""
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, uidb64, token):
        """Consume the link and report successful account activation."""
        activate_user(uidb64, token)
        return Response({"message": "Account successfully activated."})


class LoginView(TokenViewBase):
    """Establish cookie credentials for authenticated frontend requests."""
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        """Validate credentials and set JWT cookies for subsequent requests."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        user = data["user"]
        response = Response({"detail": "Login successful", "user": {
            "id": user.pk, "username": user.email,
        }})
        set_token_cookie(response, "access_token", data["access"])
        set_token_cookie(response, "refresh_token", data["refresh"])
        return response


class RefreshView(TokenViewBase):
    """Renew frontend access using the existing refresh cookie."""
    serializer_class = RefreshSerializer
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        """Validate the refresh cookie and return a new access token."""
        data = {"refresh": refresh_cookie(request)}
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        access = serializer.validated_data["access"]
        response = Response({"detail": "Token refreshed", "access": access})
        set_token_cookie(response, "access_token", access)
        return response


class LogoutView(TokenViewBase):
    """Invalidate refresh credentials and clear frontend token cookies."""
    serializer_class = LogoutSerializer
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        """Blacklist the refresh token before clearing the browser cookies."""
        data = {"refresh": refresh_cookie(request)}
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        response = Response({"detail": (
            "Logout successful! All tokens will be deleted. "
            "Refresh token is now invalid."
        )})
        clear_token_cookies(response)
        return response


class PasswordResetView(GenericAPIView):
    """Request recovery mail without disclosing whether an account exists."""
    serializer_class = PasswordResetSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        """Send eligible reset mail and return a generic acknowledgement."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({
            "detail": "An email has been sent to reset your password.",
        })


class PasswordConfirmView(GenericAPIView):
    """Apply a new password through a validated email recovery link."""
    serializer_class = PasswordConfirmSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def get_serializer_context(self):
        """Pass URL credentials to the serializer for reset-link validation."""
        return super().get_serializer_context() | self.kwargs

    def post(self, request, uidb64, token):
        """Validate and apply the new password from the recovery form."""
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({
            "detail": "Your Password has been successfully reset.",
        })
