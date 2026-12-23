from django.conf import settings
from django.contrib.auth import authenticate, login, logout
from django.core.exceptions import ValidationError as DjangoValidationError
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from .models import Installation, User
from .services import initialize_accounts


def account_data(user):
    if not user.is_authenticated:
        return None
    return {"id": user.pk, "username": user.username, "role": user.role}


class Credentials(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(
        trim_whitespace=False, max_length=1024, write_only=True
    )


class SetupCredentials(serializers.Serializer):
    admin_username = serializers.CharField(max_length=150)
    admin_password = serializers.CharField(
        trim_whitespace=False, max_length=1024, write_only=True
    )
    user_username = serializers.CharField(max_length=150)
    user_password = serializers.CharField(
        trim_whitespace=False, max_length=1024, write_only=True
    )


class LoginThrottle(AnonRateThrottle):
    rate = "10/min"


@method_decorator(never_cache, name="dispatch")
class SessionView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        pending = (
            not Installation.objects.get(pk=1).initialized and not User.objects.exists()
        )
        return Response(
            {
                "user": account_data(request.user),
                "csrf_token": get_token(request),
                "setup_required": pending and settings.ALLOW_SETUP,
            }
        )


@method_decorator(csrf_protect, name="dispatch")
class SetupView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    def post(self, request):
        if not settings.ALLOW_SETUP:
            raise PermissionDenied("请由服务器维护人员执行 initialize 命令。")
        serializer = SetupCredentials(data=request.data)
        serializer.is_valid(raise_exception=True)
        try:
            user = initialize_accounts(**serializer.validated_data)
        except DjangoValidationError as exc:
            raise ValidationError(exc.messages) from exc
        login(request, user, backend="django.contrib.auth.backends.ModelBackend")
        return Response(
            {"user": account_data(user), "csrf_token": get_token(request)}, status=201
        )


@method_decorator(csrf_protect, name="dispatch")
class LoginView(APIView):
    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    def post(self, request):
        serializer = Credentials(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = authenticate(request, **serializer.validated_data)
        if user is None:
            return Response({"message": "用户名或密码不正确。"}, status=400)
        login(request, user)
        return Response({"user": account_data(user), "csrf_token": get_token(request)})


class LogoutView(APIView):
    def post(self, request):
        logout(request)
        return Response({"csrf_token": get_token(request)})
