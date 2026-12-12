from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework.exceptions import AuthenticationFailed
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer, TokenRefreshSerializer
from rest_framework_simplejwt.settings import api_settings
from rest_framework_simplejwt.utils import get_md5_hash_password


User = get_user_model()


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False, required=False)
    duplicate_email_message = "A user with this email address already exists."

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "password", "confirm_password")
        # Check uniqueness after applying the user manager's normalization.
        extra_kwargs = {"email": {"validators": []}}

    def validate_email(self, email):
        email = User.objects.normalize_email(email)
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError(self.duplicate_email_message, code="unique")
        return email

    def validate(self, attrs):
        if attrs.pop("confirm_password", attrs["password"]) != attrs["password"]:
            raise serializers.ValidationError({"confirm_password": "The passwords don’t match."})
        account = User(
            email=attrs["email"],
            first_name=attrs.get("first_name", ""),
            last_name=attrs.get("last_name", ""),
        )
        try:
            password_validation.validate_password(attrs["password"], user=account)
        except DjangoValidationError as exc:
            raise serializers.ValidationError({"password": exc.messages}) from exc
        return attrs

    def create(self, validated_data):
        try:
            with transaction.atomic():
                return User.objects.create_user(**validated_data)
        except IntegrityError as exc:
            if User.objects.filter(email=validated_data["email"]).exists():
                raise serializers.ValidationError(
                    {"email": self.duplicate_email_message}, code="unique"
                ) from exc
            raise


class LoginSerializer(TokenObtainPairSerializer):
    default_error_messages = {"no_active_account": "Email or password is incorrect."}

    def validate_email(self, email):
        return User.objects.normalize_email(email)

    def validate(self, attrs):
        result = super().validate(attrs)
        request = self.context.get("request")
        if request is not None and request.query_params.get("include") == "account":
            result["account"] = CurrentAccountSerializer(self.user).data
        return result


class PasswordAwareRefreshSerializer(TokenRefreshSerializer):
    def validate(self, attrs):
        refresh = self.token_class(attrs["refresh"])
        user = User.objects.filter(
            **{api_settings.USER_ID_FIELD: refresh.get(api_settings.USER_ID_CLAIM)}
        ).first()
        if not api_settings.USER_AUTHENTICATION_RULE(user) or (
            refresh.get(api_settings.REVOKE_TOKEN_CLAIM) != get_md5_hash_password(user.password)
        ):
            raise AuthenticationFailed("Your session expired. Sign in to continue.")
        return {"access": str(refresh.access_token)}


class VerificationChallengeSerializer(serializers.Serializer):
    challenge = serializers.UUIDField()


class VerifyEmailSerializer(VerificationChallengeSerializer):
    code = serializers.RegexField(r"^[0-9]{6}$", min_length=6, max_length=6)


class ForgotPasswordSerializer(serializers.Serializer):
    email = serializers.EmailField(max_length=254)


class ResetPasswordSerializer(VerificationChallengeSerializer):
    reset_token = serializers.RegexField(r"^[A-Za-z0-9_-]{43}$", min_length=43, max_length=43)
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    confirm_password = serializers.CharField(write_only=True, trim_whitespace=False)

    def validate(self, attrs):
        if attrs["password"] != attrs["confirm_password"]:
            raise serializers.ValidationError({"confirm_password": "The passwords don’t match."})
        return attrs


class CurrentAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "is_staff")
        read_only_fields = fields
