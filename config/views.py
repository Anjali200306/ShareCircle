
from django.shortcuts import render

from communities.models import Membership


def home(request):
    """Display the ShareCircle homepage."""

    user_memberships = []

    if request.user.is_authenticated:
        user_memberships = Membership.objects.filter(
            user=request.user,
            status=Membership.Status.APPROVED,
            community__is_active=True
        ).select_related(
            "community"
        ).order_by(
            "community__name"
        )

    return render(
        request,
        "home.html",
        {
            "user_memberships": user_memberships
        }
    )
