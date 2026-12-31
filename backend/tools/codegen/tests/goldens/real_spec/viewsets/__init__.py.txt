"""Автогенерируется contract-codegen - не править руками."""

from api.generated.viewsets.auth import (
    AuthViewSet,
)
from api.generated.viewsets.catalog import (
    IngredientsViewSet,
    TagsViewSet,
)
from api.generated.viewsets.mailings import (
    MailingsViewSet,
)
from api.generated.viewsets.recipes import (
    RecipesViewSet,
)
from api.generated.viewsets.subscriptions import (
    SubscriptionsViewSet,
)
from api.generated.viewsets.uploads import (
    UploadsViewSet,
)
from api.generated.viewsets.users import (
    UsersViewSet,
)

__all__ = [
    "AuthViewSet",
    "IngredientsViewSet",
    "MailingsViewSet",
    "RecipesViewSet",
    "SubscriptionsViewSet",
    "TagsViewSet",
    "UploadsViewSet",
    "UsersViewSet",
]
