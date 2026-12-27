"""Переименование таблиц recipes: foodgram_* -> recipes_.

Штатный AlterModelTable здесь не годится для реального DDL: auto-m2m
``Recipe.tags`` исторически живёт в таблице ``foodgram_recipe_tags``, а
имя through-таблицы в состоянии всегда выводится из текущего app_label
(= recipes_recipe_tags) - AlterModelTable не увидит старого имени.
Поэтому rename-ы выполняет RunSQL (Postgres и SQLite одинаково
обновляют FK-ссылки при RENAME), порядок - по зависимостям FK,
through-таблица последней. В обратную сторону не мигрирует (см.
users.0002_rename_tables).
"""

from django.db import migrations

_RENAMES = (
    ("foodgram_ingredient", "recipes_ingredient"),
    ("foodgram_tag", "recipes_tag"),
    ("foodgram_recipe", "recipes_recipe"),
    ("foodgram_recipeingredient", "recipes_recipeingredient"),
    # auto-m2m through Recipe.tags
    ("foodgram_recipe_tags", "recipes_recipe_tags"),
)


class Migration(migrations.Migration):

    dependencies = [
        ("recipes", "0001_initial"),
    ]

    operations = [
        migrations.SeparateDatabaseAndState(
            # state: db_table сбрасывается в None (= "по умолчанию", как
            # у реальных моделей без Meta.db_table), иначе autodetector
            # примет явное имя за очередной переезд.
            state_operations=[
                migrations.AlterModelTable(
                    name="Ingredient",
                    table=None,
                ),
                migrations.AlterModelTable(
                    name="Recipe",
                    table=None,
                ),
                migrations.AlterModelTable(
                    name="RecipeIngredient",
                    table=None,
                ),
                migrations.AlterModelTable(
                    name="Tag",
                    table=None,
                ),
            ],
            database_operations=[
                migrations.RunSQL(
                    sql=[
                        f'ALTER TABLE "{old}" RENAME TO "{new}";'
                        for old, new in _RENAMES
                    ],
                    reverse_sql=migrations.RunSQL.noop,
                ),
            ],
        ),
    ]
