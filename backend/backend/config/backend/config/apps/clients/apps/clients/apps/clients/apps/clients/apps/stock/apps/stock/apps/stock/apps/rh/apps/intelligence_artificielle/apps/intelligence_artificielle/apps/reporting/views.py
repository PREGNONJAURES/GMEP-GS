from rest_framework.views import APIView
from rest_framework.response import Response


class DashboardStats(APIView):

    def get(self, request):

        return Response({

            "clients": 1250,

            "produits": 850,

            "commandes": 350,

            "revenu": 25000000

        })