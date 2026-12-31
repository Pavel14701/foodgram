"""Корневые URL: админка  + API + OpenAPI-документация."""

from django.contrib import admin
from django.urls import include, path
from django.views.generic import RedirectView, TemplateView

from api.docs import openapi_json
from api.docs_access import staff_docs

urlpatterns = [
    # Админка - staff-only (вход через bootstrap_admin), см. README.
    # Стоит до API-роутера: у него все пути конкретные (/api/...),
    # префиксов-перехватчиков нет.
    path("admin/", admin.site.urls),
    path("", include("api.generated.urls")),
    # Документация: staff-only в проде, открыта при DEBUG
    # (см. api/docs_access). Схема - сгенерированная копия бандла
    # спеки (api/docs.py); UI - локальные шаблоны с CDN-скриптами.
    # /api/docs/ без суффикса - это адрес из README, отдаём редирект
    # на redoc, чтобы ссылка из документации не вела на 404.
    path(
        "api/docs/",
        staff_docs(
            RedirectView.as_view(pattern_name="redoc", permanent=False)
        ),
        name="docs",
    ),
    path(
        "api/docs/openapi.json/",
        staff_docs(openapi_json),
        name="openapi-json",
    ),
    path(
        "api/docs/redoc/",
        staff_docs(
            TemplateView.as_view(template_name="api/redoc.html"),
        ),
        name="redoc",
    ),
    path(
        "api/docs/swagger/",
        staff_docs(
            TemplateView.as_view(template_name="api/swagger.html"),
        ),
        name="swagger",
    ),
]
