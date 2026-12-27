"""Переименование таблиц cart: foodgram_* -> cart_.

Favorite/ShoppingCart не имеют m2m, поэтому штатный AlterModelTable
корректен: старое имя берётся из db_table в state (ещё ``foodgram_*``).

В state db_table сбрасывается в None (= "по умолчанию"), а не в
конкретное имя: у реальных моделей Meta.db_table нет, и autodetector
сравнивает значения опций буквально (явное ``cart_favorite`` против
"не задано" распознался бы как новый переезд).
В обратную сторону не мигрирует (см. recipes.0002_rename_tables).
"""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("cart", "0001_initial"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[
                migrations.AlterModelTable(
                    name="Favorite",
                    table="cart_favorite",
                ),
                migrations.AlterModelTable(
                    name="ShoppingCart",
                    table="cart_shoppingcart",
                ),
            ],
            state_operations=[
                migrations.AlterModelTable(
                    name="Favorite",
                    table=None,
                ),
                migrations.AlterModelTable(
                    name="ShoppingCart",
                    table=None,
                ),
            ],
        ),
    ]
