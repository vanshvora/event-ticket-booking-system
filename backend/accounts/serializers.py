from django.contrib.auth import get_user_model, password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import IntegrityError, transaction
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer


User = get_user_model()


class RegistrationSerializer(serializers.ModelSerializer):
    password = serializers.CharField(write_only=True, trim_whitespace=False)
    duplicate_email_message = "A user with this email address already exists."

    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "password")
        # Check uniqueness after applying the user manager's normalization.
        extra_kwargs = {"email": {"validators": []}}

    def validate_email(self, email):
        email = User.objects.normalize_email(email)
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError(self.duplicate_email_message, code="unique")
        return email

    def validate(self, attrs):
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
    def validate_email(self, email):
        return User.objects.normalize_email(email)


class CurrentAccountSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ("id", "email", "first_name", "last_name", "is_staff")
        read_only_fields = fields
