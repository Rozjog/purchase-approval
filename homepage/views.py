from django.shortcuts import render
from django.views.generic import TemplateView

from purchase_approval.utils import DataMixin


class HomePageView(DataMixin, TemplateView):

    title_page = "Главная"
    template_name = "homepage/index.html"


def page_not_found(request, exception):
    return render(
        request,
        "homepage/404.html",
        status=404,
    )
