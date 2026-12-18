from django.conf import settings
from django.contrib.auth import get_user_model
from django.core import signing
from django.db import transaction
from django.utils import timezone

from .models import CYCLE_LENGTH, Claim, Program, Reward, Visit

SALT = "loyalty.restaurant.visit.v1"

def cycle_position(total):
    """Display the completed card at 10; restart at 1 on the next visit."""
    return (total - 1) % CYCLE_LENGTH + 1 if total else 0

def cycle_number(total):
    return (total - 1) // CYCLE_LENGTH + 1 if total else 1

def create_token():
    return signing.dumps({"kind": "restaurant-checkin"}, salt=SALT)

def valid_token(token):
    if not isinstance(token, str) or len(token) > 500:
        return False
    try:
        return signing.loads(token, salt=SALT, max_age=settings.CHECKIN_MAX_AGE) == {"kind": "restaurant-checkin"}
    except signing.BadSignature:
        return False

@transaction.atomic
def stamp_visit(user, token):
    if not valid_token(token):
        return "expired", []
    if not Program.current().checkins_enabled:
        return "paused", []
    # Serialize check-ins for this customer under PostgreSQL.
    customer = get_user_model().objects.select_for_update().get(pk=user.pk)
    if customer.is_staff:
        return "staff", []
    visit, created = Visit.objects.get_or_create(customer=customer, visit_date=timezone.localdate())
    if not created:
        return "duplicate", []
    total = Visit.objects.filter(customer=customer).count()
    earned = []
    position = cycle_position(total)
    for reward in Reward.objects.filter(active=True, visits_required=position):
        earned.append(Claim.objects.create(
            customer=customer, reward=reward, earned_visit=visit,
            food=reward.food, milestone=total, period=reward.visits_required,
        ))
    return "success", earned

@transaction.atomic
def redeem_claim(code, staff):
    if not staff.is_active or not staff.is_staff:
        return "forbidden", None
    claim = Claim.objects.select_for_update().filter(code=code.strip().upper()).first()
    if not claim:
        return "not_found", None
    if claim.redeemed:
        return "already", claim
    claim.redeemed_at = timezone.now()
    claim.redeemed_by = staff
    claim.save(update_fields=["redeemed_at", "redeemed_by"])
    return "success", claim
