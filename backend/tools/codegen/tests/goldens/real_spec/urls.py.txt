"""Автогенерируется contract-codegen - не править руками."""

from rest_framework.routers import SimpleRouter

from api.generated import viewsets

# Регистрации в порядке тегов спеки; маршрут элемента каждого
# ViewSet несёт lookup_value_regex [1-9][0-9]*, поэтому конкретные
# пути (users/me, subscriptions, download_shopping_cart)
# не проглатываются шаблонным маршрутом при любом порядке.
router = SimpleRouter()
router.register("api/v1/auth/token", viewsets.AuthViewSet, basename="auth")
router.register("api/v1/users", viewsets.UsersViewSet, basename="users")
router.register(
    "api/v1/users", viewsets.SubscriptionsViewSet, basename="subscriptions"
)
router.register(
    "api/v1/mailings/unsubscribe",
    viewsets.MailingsViewSet,
    basename="mailings",
)
router.register(
    "api/v1/uploads/presign", viewsets.UploadsViewSet, basename="uploads"
)
router.register("api/v1/recipes", viewsets.RecipesViewSet, basename="recipes")
router.register(
    "api/v1/ingredients", viewsets.IngredientsViewSet, basename="ingredients"
)
router.register("api/v1/tags", viewsets.TagsViewSet, basename="tags")

urlpatterns = router.urls
