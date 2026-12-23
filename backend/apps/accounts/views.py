from django.contrib.auth import authenticate, login, logout, update_session_auth_hash
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import csrf_protect
from rest_framework import serializers
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework.views import APIView

from .services import change_password


def account_data(user):
    if not user.is_authenticated:
        return None
    return {"id": user.pk, "username": user.username, "role": user.role}


class Credentials(serializers.Serializer):
    username = serializers.CharField(max_length=150)
    password = serializers.CharField(
        trim_whitespace=False, max_length=1024, write_only=True
    )


class PasswordChange(serializers.Serializer):
    old_password = serializers.CharField(
        trim_whitespace=False, max_length=1024, write_only=True
    )
    new_password = serializers.CharField(
        trim_whitespace=False, max_length=1024, write_only=True
    )
    new_password_confirm = serializers.CharField(
        trim_whitespace=False, max_length=1024, write_only=True
    )

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password_confirm": ["两次输入的新密码不一致。"]}
            )
        return attrs


class LoginThrottle(AnonRateThrottle):
    rate = "10/min"


@method_decorator(never_cache, name="dispatch")
class SessionView(APIView):
    permission_classes = [AllowAny]

    def get(self, request):
        return Response(
            {
                "user": account_data(request.user),
                "csrf_token": get_token(request),
                "setup_required": False,
            }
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


@method_decorator(never_cache, name="dispatch")
class PasswordChangeView(APIView):
    def post(self, request):
        serializer = PasswordChange(data=request.data)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        account = change_password(
            request.user.pk, values["old_password"], values["new_password"]
        )
        update_session_auth_hash(request, account)
        return Response({"csrf_token": get_token(request)})
