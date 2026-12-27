"""Сидирование Foodgram из data/: логика management-команд сидов.

Весь сид (теги, ингредиенты, юзеры, рецепты, блоки контента) живёт
здесь; management-команды остаются тонкой CLI-обвязкой (SRP). Точка
входа полного сида - ``seed_all``; частичные сиды (``seed_demo``)
используют модули пакета напрямую.

Формат /data/recipes.json (маунтится из data/), опциональные поля
обогащения (обратно совместимо - старый recipes.json без них работает
как раньше):
- элемент ingredients с "alternatives": [{name, amount}, ...] - строки
  одной группы взаимозаменяемых (uuid4 на группу, RecipeIngredient.group);
- "attachments": [{"kind": "link", "url": ...} | {"kind": "image",
  "file": "photos/extra/XXX.jpg"}] - ЛЕГАСИ-формат: конвертируется в
  блоки контента (RecipeBlock): text -> text-блок (order 0), вложения -
  image/video_link блоки с продолжением нумерации; файл резолвится
  относительно data-dir и загружается в storage под ключом
  recipes/{author_id}/attachments/{recipe:03d}-{n}-{filename};
- "blocks": [{"kind": "text", "text": str} | {"kind": "image", "file":
  "photos/extra/XXX.jpg", "layout": "normal"|"wide"|"float_left"|
  "float_right"} | {"kind": "video_link", "url": str} | {"kind":
  "gallery", "items": [file, ...], "layout": "normal"|"strip"|
  "carousel"|"collage"}] - ЯВНЫЕ блоки контента: используются
  как есть (порядок массива = order с 0), legacy-конвертация
  text+attachments не выполняется. Пути файлов - относительно data-dir
  (те же, что у attachments). Чужой/неизвестный layout молча
  заменяется на "normal", отсутствующий файл - предупреждение и
  пропуск блока.
"""

from foodgram.seeding.service import seed_all

__all__ = ["seed_all"]
