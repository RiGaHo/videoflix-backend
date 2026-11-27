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
    serializer_class = RegistrationSerializer
    permission_classes = [AllowAny]
    authentication_classes = []


class ActivationView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request, uidb64, token):
        activate_user(uidb64, token)
        return Response({"message": "Account successfully activated."})


class LoginView(TokenViewBase):
    serializer_class = LoginSerializer
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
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
    serializer_class = RefreshSerializer
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
        data = {"refresh": refresh_cookie(request)}
        serializer = self.get_serializer(data=data)
        serializer.is_valid(raise_exception=True)
        access = serializer.validated_data["access"]
        response = Response({"detail": "Token refreshed", "access": access})
        set_token_cookie(response, "access_token", access)
        return response


class LogoutView(TokenViewBase):
    serializer_class = LogoutSerializer
    permission_classes = [AllowAny]

    def post(self, request, *args, **kwargs):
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
    serializer_class = PasswordResetSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({
            "detail": "An email has been sent to reset your password.",
        })


class PasswordConfirmView(GenericAPIView):
    serializer_class = PasswordConfirmSerializer
    permission_classes = [AllowAny]
    authentication_classes = []

    def get_serializer_context(self):
        return super().get_serializer_context() | self.kwargs

    def post(self, request, uidb64, token):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response({
            "detail": "Your Password has been successfully reset.",
        })
