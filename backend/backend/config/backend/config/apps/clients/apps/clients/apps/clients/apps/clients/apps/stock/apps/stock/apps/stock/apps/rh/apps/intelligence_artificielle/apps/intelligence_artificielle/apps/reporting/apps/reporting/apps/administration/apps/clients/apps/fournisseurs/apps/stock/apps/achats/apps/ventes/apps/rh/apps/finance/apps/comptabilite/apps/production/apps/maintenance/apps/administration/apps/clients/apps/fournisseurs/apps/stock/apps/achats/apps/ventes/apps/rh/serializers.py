from rest_framework import serializers

from .models import (
    Departement,
    Employe,
    Conge
)


class DepartementSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = Departement

        fields = "__all__"


class EmployeSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = Employe

        fields = "__all__"


class CongeSerializer(
    serializers.ModelSerializer
):

    class Meta:

        model = Conge

        fields = "__all__"
