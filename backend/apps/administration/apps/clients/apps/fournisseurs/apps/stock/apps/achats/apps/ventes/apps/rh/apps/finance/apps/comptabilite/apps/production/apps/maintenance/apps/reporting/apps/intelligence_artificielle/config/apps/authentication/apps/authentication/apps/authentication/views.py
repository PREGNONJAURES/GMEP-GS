from rest_framework.views import APIView

from rest_framework.response import Response

from rest_framework.permissions import (
    IsAuthenticated
)

from rest_framework import status

from rest_framework_simplejwt.tokens import (
    RefreshToken
)


# =====================================
# PROFIL UTILISATEUR
# =====================================

class ProfileView(APIView):

    permission_classes = [
        IsAuthenticated
    ]

    def get(self, request):

        u = request.user

        return Response({

            "id": u.id,

            "username": u.username,

            "email": u.email,

            "first_name": u.first_name,

            "last_name": u.last_name

        })


# =====================================
# DECONNEXION
# =====================================

class LogoutView(APIView):

    permission_classes = [
        IsAuthenticated
    ]

    def post(self, request):

        try:

            refresh_token = request.data.get(
                "refresh"
            )

            if not refresh_token:

                return Response(

                    {
                        "message":
                        "Refresh token requis"
                    },

                    status=status.HTTP_400_BAD_REQUEST

                )

            token = RefreshToken(
                refresh_token
            )

            token.blacklist()

            return Response({

                "message":
                "Déconnexion réussie"

            })

        except Exception:

            return Response(

                {
                    "message":
                    "Token invalide"
                },

                status=status.HTTP_400_BAD_REQUEST

            )


# =====================================
# CHANGEMENT MOT DE PASSE
# =====================================

class ChangePasswordView(APIView):

    permission_classes = [
        IsAuthenticated
    ]

    def post(self, request):

        user = request.user

        password = request.data.get(
            "password"
        )

        confirm_password = request.data.get(
            "confirm_password"
        )

        if not password:

            return Response(

                {
                    "message":
                    "Mot de passe requis"
                },

                status=status.HTTP_400_BAD_REQUEST

            )

        if password != confirm_password:

            return Response(

                {
                    "message":
                    "Les mots de passe ne correspondent pas"
                },

                status=status.HTTP_400_BAD_REQUEST

            )

        user.set_password(
            password
        )

        user.save()

        return Response({

            "message":
            "Mot de passe mis à jour"

        })