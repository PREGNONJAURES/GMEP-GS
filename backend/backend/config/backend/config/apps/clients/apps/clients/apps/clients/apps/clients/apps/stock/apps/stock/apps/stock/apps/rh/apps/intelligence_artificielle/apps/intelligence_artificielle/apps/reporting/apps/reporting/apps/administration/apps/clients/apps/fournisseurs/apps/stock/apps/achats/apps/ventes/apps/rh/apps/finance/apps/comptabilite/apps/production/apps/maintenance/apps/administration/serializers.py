from rest_framework import serializers

from .models import (
    Utilisateur,
    Role,
    Permission
)


class PermissionSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = Permission

        fields = "__all__"


class RoleSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = Role

        fields = "__all__"


class UtilisateurSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = Utilisateur

        fields = "__all__"