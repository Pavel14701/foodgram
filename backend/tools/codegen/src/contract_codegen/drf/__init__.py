"""Слой DRF-транспорта: раскладка, автосвязка, эмиттеры, движок.

Знает конвенции Django REST Framework (роутер, сериализаторы,
ViewSet, Command-DTO) и шаблоны Actor/runtime/foundation, но не знает
конкретного проекта: пути и строки приходят в CodegenConfig от
проектного слоя (foodgram.entry).
"""
