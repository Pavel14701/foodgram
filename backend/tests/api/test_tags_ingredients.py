"""Тесты справочников: теги (плоский массив) и ингредиенты (пагинация)."""

from http import HTTPStatus

import pytest
from django.test import Client

from recipes.models import (
    Ingredient,
    Tag,
)

pytestmark = pytest.mark.api


def test_list_tags_flat_array(anon_client: Client, tag: Tag) -> None:
    """ListTags -> плоский массив TagOut, не envelope."""
    response = anon_client.get("/api/v1/tags/")
    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert isinstance(body, list)
    assert body[0]["slug"] == "breakfast"
    assert "count" not in body


def test_search_ingredients_pagination(
    anon_client: Client,
    ingredient: Ingredient,
) -> None:
    """searchIngredients: envelope + name__icontains фильтр."""
    response = anon_client.get("/api/v1/ingredients/?name=ука")
    assert response.status_code == HTTPStatus.OK
    body = response.json()
    assert body["count"] == 1
    assert body["page"]["object_list"][0]["name"] == "Мука"

    empty = anon_client.get("/api/v1/ingredients/?name=НЕТ").json()
    assert empty["count"] == 0
