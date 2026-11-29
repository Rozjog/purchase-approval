from typing import Any

from django.views.generic.base import ContextMixin


class DataMixin(ContextMixin):

    title_page: str | None = None
    paginate_by: int | None = 5

    def get_mixin_context(
        self,
        context: dict[str, Any],
        **kwargs: Any,
    ) -> dict[str, Any]:

        if self.title_page:
            context["title"] = self.title_page

        context.update(kwargs)

        return context

    def get_context_data(
        self,
        **kwargs: Any,
    ) -> dict[str, Any]:

        context = super().get_context_data(**kwargs)

        return self.get_mixin_context(context)
