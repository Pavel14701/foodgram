"""Юнит-тесты рендера писем (шаблоны mailings/email/*).

Контекст один для обоих видов писем: name (обращение), link
(фронтовый маршрут с "сырым" токеном), ttl_hours (срок жизни ссылки).
Subject - одна строка без перевода строки; в текстах есть и кнопка,
и продублированная ссылкой-текстом ссылка.
"""

import pytest

from mailings.services.letters import render_email

pytestmark = pytest.mark.unit

CONTEXT = {
    "name": "Анна",
    "link": "http://localhost:5173/email-confirm?token=raw-secret",
    "ttl_hours": 72,
}


def test_confirm_email_subject_is_single_line() -> None:
    """Subject - одна строка с вордмарком Foodgram."""
    subject, _, _ = render_email(kind="confirm_email", context=CONTEXT)
    assert "\n" not in subject
    assert "Foodgram" in subject


def test_confirm_email_text_has_name_link_ttl() -> None:
    """Текст: обращение, ссылка с токеном и срок жизни."""
    _, text, _ = render_email(kind="confirm_email", context=CONTEXT)
    assert "Анна" in text
    assert "http://localhost:5173/email-confirm?token=raw-secret" in text
    assert "72" in text


def test_confirm_email_html_has_button_and_plain_link() -> None:
    """HTML: кнопка #000000 с href и продублированная ссылкой-текстом."""
    _, _, html = render_email(kind="confirm_email", context=CONTEXT)
    # Кнопка-ссылка чёрным цветом (#000000) и дублирующий текст
    assert 'href="http://localhost:5173/email-confirm?token=raw-secret"' in (
        html
    )
    assert "#000000" in html
    assert "Анна" in html
    assert "72" in html


def test_reset_password_render() -> None:
    """Письмо сброса: все три части рендерятся с контекстом."""
    context = {
        "name": "Иван",
        "link": "http://localhost/reset-password/confirm?token=raw2",
        "ttl_hours": 1,
    }
    subject, text, html = render_email(kind="reset_password", context=context)
    assert "сброс" in subject.lower() or "пароля" in subject.lower()
    assert "Иван" in text
    assert "http://localhost/reset-password/confirm?token=raw2" in text
    assert 'href="http://localhost/reset-password/confirm?token=raw2"' in html


def test_html_name_is_autoescaped() -> None:
    """Имя экранируется в HTML (автоэскейп Django-шаблонов)."""
    context = {
        "name": "<script>",
        "link": "http://localhost/email-confirm?token=t",
        "ttl_hours": 72,
    }
    _, _, html = render_email(kind="confirm_email", context=context)
    assert "<script>" not in html
    assert "&lt;script&gt;" in html


# --- Массовые рассылки (new_recipe/newsletter/digest) --------------------

#: Приветствие + 2 абзаца рассылки
PARAGRAPH_COUNT = 3
#: Сколько пунктов дайджеста сверх показанных (для "И ещё N")
DIGEST_EXTRA_COUNT = 3

RECIPE_CONTEXT: dict[str, object] = {
    "name": "Анна",
    "author_name": "Иван",
    "recipe_name": "Борщ",
    "recipe_url": "http://localhost:5173/recipes/42/",
    "image_url": "http://localhost:3902/foodgram/recipes/1/x.png",
    "unsubscribe_url": "http://localhost:5173/unsubscribe?token=sig1",
}

NEWSLETTER_CONTEXT: dict[str, object] = {
    "name": "Анна",
    "paragraphs": ["Первый абзац новости", "Второй абзац"],
    "unsubscribe_url": "http://localhost:5173/unsubscribe?token=sig2",
}

DIGEST_CONTEXT: dict[str, object] = {
    "name": "Анна",
    "items": [
        {"name": "Блины", "author": "Иван", "url": "http://r/1/"},
        {"name": "Оладьи", "author": "Мария", "url": "http://r/2/"},
    ],
    "extra_count": DIGEST_EXTRA_COUNT,
    "catalog_url": "http://localhost:5173/recipes/",
    "unsubscribe_url": "http://localhost:5173/unsubscribe?token=sig3",
}


class TestNewRecipeTemplate:
    """Письмо подписчику о новом рецепте автора."""

    def test_render_all_parts_with_context(self) -> None:
        subject, text, html = render_email(
            kind="new_recipe",
            context=RECIPE_CONTEXT,
        )
        assert "\n" not in subject
        assert "Иван" in subject and "Борщ" in subject
        # Обращение к получателю, ссылка на рецепт
        assert "Анна" in text
        assert "http://localhost:5173/recipes/42/" in text
        # Обложка - только URL
        assert "http://localhost:3902/foodgram/recipes/1/x.png" in text
        assert 'src="http://localhost:3902/foodgram/recipes/1/x.png"' in html

    def test_unsubscribe_footer_everywhere(self) -> None:
        _, text, html = render_email(
            kind="new_recipe",
            context=RECIPE_CONTEXT,
        )
        for body in (text, html):
            assert "http://localhost:5173/unsubscribe?token=sig1" in body

    def test_cover_is_optional(self) -> None:
        context: dict[str, object] = {**RECIPE_CONTEXT, "image_url": None}
        _, text, html = render_email(kind="new_recipe", context=context)
        assert "Обложка" not in text
        assert "<img" not in html

    def test_recipient_name_not_replaced_by_author(self) -> None:
        """Чужих данных нет: обращение - получатель, не автор."""
        _, text, html = render_email(
            kind="new_recipe",
            context=RECIPE_CONTEXT,
        )
        # "Здравствуйте, Анна!" - имя получателя; Иван - только как автор
        assert "Здравствуйте, Анна!" in text
        assert "Здравствуйте, Иван!" not in text
        assert "Здравствуйте, Иван!" not in html


class TestNewsletterTemplate:
    """Админская рассылка: абзацы текста в фирменном шаблоне."""

    def test_render_paragraphs(self) -> None:
        subject, text, html = render_email(
            kind="newsletter",
            context=NEWSLETTER_CONTEXT,
        )
        assert "\n" not in subject
        assert "Первый абзац новости" in text
        assert "Второй абзац" in text
        # Каждый абзац - отдельный <p> в фирменном шаблоне
        # Приветствие + 2 абзаца - отдельные <p> фирменного шаблона
        assert html.count("<p style=") >= PARAGRAPH_COUNT
        assert "Первый абзац новости" in html
        assert "Второй абзац" in html

    def test_unsubscribe_footer_everywhere(self) -> None:
        _, text, html = render_email(
            kind="newsletter",
            context=NEWSLETTER_CONTEXT,
        )
        for body in (text, html):
            assert "http://localhost:5173/unsubscribe?token=sig2" in body

    def test_paragraphs_autoescaped(self) -> None:
        context = {
            **NEWSLETTER_CONTEXT,
            "paragraphs": ["<b>жирный</b>"],
        }
        _, _, html = render_email(kind="newsletter", context=context)
        assert "<b>жирный</b>" not in html
        assert "&lt;b&gt;жирный&lt;/b&gt;" in html


class TestDigestTemplate:
    """Еженедельный дайджест: пункты, "и ещё N", футер отписки."""

    def test_render_items_and_extra_count(self) -> None:
        subject, text, html = render_email(
            kind="digest",
            context=DIGEST_CONTEXT,
        )
        assert "\n" not in subject
        assert "— Блины (Иван): http://r/1/" in text
        assert "— Оладьи (Мария): http://r/2/" in text
        extra_note = f"И ещё {DIGEST_EXTRA_COUNT}"
        assert extra_note in text
        assert "http://localhost:5173/recipes/" in text
        assert 'href="http://r/1/"' in html
        assert extra_note in html

    def test_unsubscribe_footer_everywhere(self) -> None:
        _, text, html = render_email(
            kind="digest",
            context=DIGEST_CONTEXT,
        )
        for body in (text, html):
            assert "http://localhost:5173/unsubscribe?token=sig3" in body

    def test_empty_items_render_without_extra(self) -> None:
        context: dict[str, object] = {
            **DIGEST_CONTEXT,
            "items": [],
            "extra_count": 0,
        }
        _, text, html = render_email(kind="digest", context=context)
        assert "И ещё" not in text
        assert "И ещё" not in html
