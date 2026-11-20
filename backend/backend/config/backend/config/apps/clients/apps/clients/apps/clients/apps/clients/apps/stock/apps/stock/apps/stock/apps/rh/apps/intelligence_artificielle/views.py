from rest_framework.views import APIView
from rest_framework.response import Response


class AIView(APIView):

    def post(self, request):

        question = request.data.get(
            "message",
            ""
        )

        return Response({
            "question": question,
            "reponse": "Module IA connecté avec succès"
        })