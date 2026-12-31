"""getRecipeLink: постоянная ссылка и 404."""

from http import HTTPStatus

import pytest
from django.test import Client

from recipes.models import Recipe

pytestmark = pytest.mark.api


def test_get_link_200(anon_client: Client, recipe: Recipe) -> None:
    """Ссылка = {BASE_URL}/recipes/{id}/, не shortlink."""
    response = anon_client.get(f"/api/v1/recipes/{recipe.pk}/get-link/")
    assert response.status_code == HTTPStatus.OK
    body = response.json()
    link = body["link"]
    assert link.endswith(f"/recipes/{recipe.pk}/")
    assert link.startswith("http")


def test_get_link_404(anon_client: Client) -> None:
    """Несуществующий рецепт -> 404."""
    response = anon_client.get("/api/v1/recipes/9999/get-link/")
    assert response.status_code == HTTPStatus.NOT_FOUND
