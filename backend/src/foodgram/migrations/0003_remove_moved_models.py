"""Удаление переехавших моделей из состояния приложения foodgram.

Каталог и корзина разъехались по отдельным аппам; state-копии в foodgram больше не соответствуют коду, поэтому
autodetector требует их удаления. Реальные таблицы к этому моменту уже
переименованы миграциями ``0002_rename_tables`` доменных приложений,
поэтому все операции — ``SeparateDatabaseAndState`` с пустыми
``database_operations``: данные и таблицы не затрагиваются.

User/AuthToken/Subscription остаются в этом приложении (см. models.py —
почему домен пользователей не переезжает), поэтому их состояние здесь
не трогается. Порядок в списке — алфавитный, для детерминизма.
"""

from django.db import migrations


class Migration(migrations.Migration):

    dependencies = [
        ("cart", "0002_rename_tables"),
        ("foodgram", "0002_auth_token_expiry"),
        ("recipes", "0002_rename_tables"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            database_operations=[],
            state_operations=[
                migrations.DeleteModel(name="Favorite"),
                migrations.DeleteModel(name="Ingredient"),
                migrations.DeleteModel(name="Recipe"),
                migrations.DeleteModel(name="RecipeIngredient"),
                migrations.DeleteModel(name="ShoppingCart"),
                migrations.DeleteModel(name="Tag"),
            ],
        ),
    ]
