
from purchase_requests.models import Request


def purchase_context(request):

    return {
        "site_name": "Purchase Approval",
        "requests_count": (
            Request.objects.accessible_to(request.user).created().count()
        ),
    }
