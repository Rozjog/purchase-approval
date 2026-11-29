from django.shortcuts import render
from django.views.generic import TemplateView

from purchase_approval.utils import DataMixin


class HomePageView(DataMixin, TemplateView):

    template_name = "homepage/index.html"
    title_page = "Главная"


def page_not_found(request, exception):
    return render(
        request,
        "homepage/404.html",
        status=404,
    )
