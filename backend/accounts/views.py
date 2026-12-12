from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import transaction
from rest_framework import status
from rest_framework.generics import CreateAPIView, GenericAPIView, RetrieveAPIView
from rest_framework.exceptions import ValidationError
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.throttling import AnonRateThrottle
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenObtainPairView, TokenRefreshView

from .models import EmailVerification
from .serializers import (
    CurrentAccountSerializer, ForgotPasswordSerializer, LoginSerializer, PasswordAwareRefreshSerializer,
    RegistrationSerializer, ResetPasswordSerializer, VerificationChallengeSerializer, VerifyEmailSerializer,
)
from .verification import confirm, issue_for, resend, reset_password, start_password_reset, verify_reset_code


class VerifiedSignupThrottle(AnonRateThrottle):
    scope = "verified-signup"
    rate = "20/hour"


class PasswordResetThrottle(AnonRateThrottle):
    scope = "password-reset"
    rate = "12/hour"


class RegistrationView(CreateAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = RegistrationSerializer

    def get_throttles(self):
        return [VerifiedSignupThrottle()] if settings.EMAIL_VERIFICATION_REQUIRED else super().get_throttles()

    def create(self, request, *args, **kwargs):
        if not settings.EMAIL_VERIFICATION_REQUIRED:
            return super().create(request, *args, **kwargs)
        email, password = request.data.get("email"), request.data.get("password")
        if request.data.get("confirm_password", password) != password:
            raise ValidationError({"confirm_password": "The passwords don’t match."})
        if isinstance(email, str) and isinstance(password, str):
            pending = EmailVerification.objects.select_related("user").filter(
                user__email=get_user_model().objects.normalize_email(email.strip()),
                user__is_active=False, purpose=EmailVerification.Purpose.SIGNUP,
                consumed_at__isnull=True,
            ).first()
            if pending and pending.user.check_password(password):
                return self._verification_response(pending)
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        with transaction.atomic():
            account = serializer.save(is_active=False)
            challenge = issue_for(account)
        return self._verification_response(challenge)

    def _verification_response(self, challenge):
        return Response(
            {"verification_required": True, "challenge": str(challenge.pk), "email": challenge.user.email},
            status=status.HTTP_202_ACCEPTED,
        )


class VerifyEmailView(GenericAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = VerifyEmailSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        account = confirm(serializer.validated_data["challenge"], serializer.validated_data["code"])
        refresh = RefreshToken.for_user(account)
        return Response({
            "access": str(refresh.access_token), "refresh": str(refresh),
            "account": CurrentAccountSerializer(account).data,
        })


class ResendEmailCodeView(GenericAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = VerificationChallengeSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        resend(serializer.validated_data["challenge"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class LoginView(TokenObtainPairView):
    serializer_class = LoginSerializer


class RefreshView(TokenRefreshView):
    serializer_class = PasswordAwareRefreshSerializer


class ForgotPasswordView(GenericAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    throttle_classes = (PasswordResetThrottle,)
    serializer_class = ForgotPasswordSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        challenge = start_password_reset(serializer.validated_data["email"])
        return Response({"challenge": str(challenge)}, status=status.HTTP_202_ACCEPTED)


class ResetPasswordView(GenericAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = ResetPasswordSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        reset_password(data["challenge"], data["reset_token"], data["password"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class VerifyResetCodeView(GenericAPIView):
    authentication_classes = ()
    permission_classes = (AllowAny,)
    serializer_class = VerifyEmailSerializer

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        data = serializer.validated_data
        token = verify_reset_code(data["challenge"], data["code"])
        return Response({"reset_token": token})


class CurrentAccountView(RetrieveAPIView):
    permission_classes = (IsAuthenticated,)
    serializer_class = CurrentAccountSerializer

    def get_object(self):
        return self.request.user
