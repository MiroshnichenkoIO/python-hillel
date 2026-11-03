from django.contrib.auth import get_user_model
from rest_framework import serializers

User = get_user_model()


class UserUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = User
        fields = ["first_name", "last_name", "email"]

    def validate_email(self, value):
        if not value.endswith("@company.com"):
            raise serializers.ValidationError("Дозволені лише корпоративні email-адреси")
