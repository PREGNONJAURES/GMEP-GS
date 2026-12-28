import mimetypes
from pathlib import Path

from django.http import FileResponse, Http404, JsonResponse
from django.utils.decorators import method_decorator
from django.views.csrf import csrf_failure as default_csrf_failure
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.generic import TemplateView

PROJECT_ROOT = Path(__file__).resolve().parents[3]
FRONTEND_ASSETS = {
    "images/Designer.png": PROJECT_ROOT / "images" / "Designer.png",
    "api.js": PROJECT_ROOT / "api.js",
    "login.js": PROJECT_ROOT / "login.js",
    "gs.css": PROJECT_ROOT / "gs.css",
    "ui.js": PROJECT_ROOT / "ui.js",
    "home-visuals.js": PROJECT_ROOT / "home-visuals.js",
    "password-reset.js": PROJECT_ROOT / "password-reset.js",
    "api/dashboard/dashboard.js": PROJECT_ROOT / "api" / "dashboard" / "dashboard.js",
    "api/dashboard/legal-rules.js": PROJECT_ROOT / "api" / "dashboard" / "legal-rules.js",
    "api/dashboard/modules.js": PROJECT_ROOT / "api" / "dashboard" / "modules.js",
    "api/dashboard/small-business-sectors.js": (
        PROJECT_ROOT / "api" / "dashboard" / "small-business-sectors.js"
    ),
}


@method_decorator(ensure_csrf_cookie, name="dispatch")
class DashboardPageView(TemplateView):
    template_name = "index.html"


def frontend_asset(request, asset_path):
    file_path = FRONTEND_ASSETS.get(asset_path)
    if file_path is None:
        raise Http404("Fichier frontend introuvable.")

    content_type, _ = mimetypes.guess_type(file_path.name)
    response = FileResponse(
        file_path.open("rb"),
        content_type=content_type or "application/octet-stream",
    )
    response["Cache-Control"] = "no-store"
    return response


def csrf_failure(request, reason=""):
    if request.path.startswith("/api/"):
        return JsonResponse(
            {
                "code": "csrf_failed",
                "detail": (
                    "La requête a été refusée par la protection CSRF. "
                    "Actualisez la page et réessayez."
                ),
            },
            status=403,
        )
    return default_csrf_failure(request, reason=reason)
