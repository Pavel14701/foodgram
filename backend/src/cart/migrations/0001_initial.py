"""Начальная миграция cart: перенос исторических моделей из foodgram.

Состояние моделей (Favorite/ShoppingCart) дословно повторяет то, которое
оставил foodgram.0001 (включая уникальности с новыми именами
``cart_favorite_uq``/``cart_shoppingcart_uq`` — шаблон
``%(app_label)s_%(class)s_uq`` абстрактной базы разрешается по
app_label), но с ``db_table`` = старыми таблицами ``foodgram_*``:
физически их создаёт старая история, поэтому все операции —
``SeparateDatabaseAndState`` с пустыми ``database_operations``.
Таблицы переименует cart.0002_rename_tables.
"""

import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("foodgram", "0002_auth_token_expiry"),
        ("recipes", "0001_initial"),
        # FK user — на пользователя (settings.AUTH_USER_MODEL).
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.CreateModel(
                    name="Favorite",
                    fields=[
                        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                        ("recipe", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="favorited_by", to="recipes.recipe")),
                        ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="favorites", to=settings.AUTH_USER_MODEL)),
                    ],
                    options={
                        "db_table": "foodgram_favorite",
                        "abstract": False,
                        "constraints": [
                            models.UniqueConstraint(fields=("user", "recipe"), name="cart_favorite_uq"),
                        ],
                    },
                ),
                migrations.CreateModel(
                    name="ShoppingCart",
                    fields=[
                        ("id", models.BigAutoField(auto_created=True, primary_key=True, serialize=False, verbose_name="ID")),
                        ("recipe", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="in_carts", to="recipes.recipe")),
                        ("user", models.ForeignKey(on_delete=django.db.models.deletion.CASCADE, related_name="cart", to=settings.AUTH_USER_MODEL)),
                    ],
                    options={
                        "db_table": "foodgram_shoppingcart",
                        "abstract": False,
                        "constraints": [
                            models.UniqueConstraint(fields=("user", "recipe"), name="cart_shoppingcart_uq"),
                        ],
                    },
                ),
            ],
        ),
    ]
