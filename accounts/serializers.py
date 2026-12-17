from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError

from rest_framework import serializers
from accounts.models import User


class UserSerializer(serializers.ModelSerializer):
    password = serializers.CharField(
        write_only=True,
        required=False,
        trim_whitespace=False,
    )

    class Meta:
        model = User
        fields = (
            "id",
            "username",
            "email",
            "first_name",
            "last_name",
            "role",
            "is_active",
            "password"
        )
        read_only_fields = ("id",)

    def validate(self, attrs):
        if self.instance is None:
            password = attrs.get("password")

            if not password:
                raise serializers.ValidationError({"password": "Password is required."})

            user = User(
                username=attrs.get("username", ""),
                email=attrs.get("email", ""),
                first_name=attrs.get("first_name", ""),
                last_name=attrs.get("last_name", ""),
            )

            try:
                validate_password(password, user=user)
            except ValidationError as exc:
                raise serializers.ValidationError({"password": exc.messages})

        else:
            if "password" in attrs:
                raise serializers.ValidationError(
                    {"password": "Password updates are not supported."}
                )

            if self.instance.pk == self.context["request"].user.pk:
                if attrs.get("role", self.instance.role) != self.instance.role:
                    raise serializers.ValidationError(
                        {"role": "You cannot change your own role."}
                    )

                if attrs.get("is_active") is False:
                    raise serializers.ValidationError(
                        {"is_active": "You cannot deactivate yourself."}
                    )

        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    new_password = serializers.CharField(
        write_only=True,
        trim_whitespace=False,
    )

    def validate_current_password(self, value):
        user = self.context["request"].user

        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")

        return value

    def validate_new_password(self, value):
        user = self.context["request"].user

        try:
            validate_password(value, user=user)
        except ValidationError as exc:
            raise serializers.ValidationError(exc.messages)

        return value
