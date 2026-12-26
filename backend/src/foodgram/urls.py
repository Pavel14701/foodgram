"""Корневые URL: админка  + API + OpenAPI-документация."""

from django.contrib import admin
from django.urls import include, path
from dmr.openapi import build_schema
from dmr.openapi.views import OpenAPIJsonView, RedocView, SwaggerView

from api.docs_access import staff_docs
from api.generated.urls import router

schema = build_schema(router)

urlpatterns = [
    # Админка — staff-only (вход через bootstrap_admin), см. README.
    # Стоит до API-роутера: у него все пути конкретные (/api/...),
    # префиксов-перехватчиков нет.
    path("admin/", admin.site.urls),
    path("", include("api.generated.urls")),
    # Документация: staff-only в проде, открыта при DEBUG
    # (см. api/docs_access).
    path(
        "api/docs/openapi.json/",
        staff_docs(OpenAPIJsonView.as_view(schema)),
        name="openapi-json",
    ),
    path(
        "api/docs/redoc/",
        staff_docs(RedocView.as_view(schema)),
        name="redoc",
    ),
    path(
        "api/docs/swagger/",
        staff_docs(SwaggerView.as_view(schema)),
        name="swagger",
    ),
]
