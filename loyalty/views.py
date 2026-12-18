from io import BytesIO
from pathlib import Path
from functools import wraps

import qrcode
from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.db import IntegrityError
from django.http import FileResponse, HttpResponse, HttpResponseForbidden, JsonResponse
from django.shortcuts import redirect, render
from django.urls import reverse
from django.templatetags.static import static
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_POST, require_safe

from .forms import LoginForm, RegisterForm
from .models import CYCLE_LENGTH, Claim, Program, Reward, Visit
from .services import create_token, cycle_number, cycle_position, redeem_claim, stamp_visit, valid_token

def staff_required(view):
    @wraps(view)
    @login_required
    def wrapper(request, *args, **kwargs):
        if not request.user.is_staff:
            return HttpResponseForbidden("Staff access only.")
        return view(request, *args, **kwargs)
    return wrapper

def after_auth(request):
    token = request.session.get("pending_checkin")
    if token and not request.user.is_staff:
        return redirect("scan", token=token)
    request.session.pop("pending_checkin", None)
    return redirect("staff_dashboard" if request.user.is_staff else "dashboard")

@never_cache
@require_http_methods(["GET", "POST"])
def sign_in(request):
    if request.user.is_authenticated:
        return after_auth(request)
    form = LoginForm(request, data=request.POST if request.method == "POST" else None)
    if request.method == "POST":
        # Basic per-process IP throttle. Use a shared cache or reverse proxy limit in production.
        key = "loyalty.login." + request.META.get("REMOTE_ADDR", "unknown")
        attempts = cache.get(key, 0)
        if attempts >= 15:
            form.add_error(None, "Too many attempts. Please wait 10 minutes and try again.")
        elif form.is_valid():
            cache.delete(key)
            login(request, form.get_user())
            return after_auth(request)
        else:
            cache.set(key, attempts + 1, 600)
    return render(request, "loyalty/auth.html", {"form": form, "mode": "login"})

@never_cache
@require_http_methods(["GET", "POST"])
def register(request):
    if request.user.is_authenticated:
        return after_auth(request)
    form = RegisterForm(request.POST if request.method == "POST" else None)
    if request.method == "POST" and form.is_valid():
        try:
            user = form.save()
        except IntegrityError:
            form.add_error("phone", "This mobile number is already registered.")
        else:
            login(request, user)
            messages.success(request, "Your digital loyalty card is ready!")
            return after_auth(request)
    return render(request, "loyalty/auth.html", {"form": form, "mode": "register"})

@require_POST
def sign_out(request):
    logout(request)
    return redirect("login")

@never_cache
@login_required
def dashboard(request):
    if request.user.is_staff:
        return redirect("staff_dashboard")
    total = request.user.loyalty_visits.count()
    position = cycle_position(total)
    rewards = list(Reward.objects.filter(active=True, visits_required__range=(1, CYCLE_LENGTH)))
    milestone_labels = {}
    for reward in rewards:
        food = reward.food.strip()
        # Menu entries sometimes already include "Free"; do not repeat it.
        label = "Free " + (food[5:].lstrip() if food.lower().startswith("free ") else food)
        milestone_labels.setdefault(reward.visits_required, []).append(label)
    reward_cards = [{
        "food": reward.food, "description": reward.description,
        "target": reward.visits_required,
        "reached": position >= reward.visits_required,
        "remaining": max(0, reward.visits_required - position),
    } for reward in rewards]
    stamps = [{
        "number": i, "filled": i <= position, "milestone": i in milestone_labels,
        "labels": milestone_labels.get(i, []),
    } for i in range(1, CYCLE_LENGTH + 1)]
    claims = request.user.loyalty_claims.all()
    return render(request, "loyalty/dashboard.html", {
        "total": total, "reward_cards": reward_cards, "position": position,
        "cycle_number": cycle_number(total), "cycle_length": CYCLE_LENGTH,
        "cycle_complete": position == CYCLE_LENGTH, "stamps": stamps,
        "available": claims.filter(redeemed_at__isnull=True),
        "redeemed": claims.filter(redeemed_at__isnull=False)[:10],
        "visits": request.user.loyalty_visits.all()[:12],
        "visited_today": request.user.loyalty_visits.filter(visit_date=timezone.localdate()).exists(),
    })

@never_cache
@require_http_methods(["GET", "POST"])
def scan(request, token):
    if not valid_token(token):
        request.session.pop("pending_checkin", None)
        messages.error(request, "This QR code has expired. Please scan the current QR at the cashier.")
        return redirect("dashboard")
    if not request.user.is_authenticated:
        request.session["pending_checkin"] = token
        return redirect("login")
    if request.user.is_staff:
        messages.error(request, "Use a customer account to collect loyalty stamps.")
        return redirect("staff_dashboard")
    if request.method == "GET":
        return render(request, "loyalty/scan.html", {"token": token})
    request.session.pop("pending_checkin", None)
    status, claims = stamp_visit(request.user, token)
    if status == "success":
        messages.success(request, "Visit recorded! You've earned one loyalty stamp.")
        for claim in claims:
            messages.success(request, f"Reward unlocked: {claim.food}! Show your reward code at the cashier.")
    elif status == "duplicate":
        messages.info(request, "You've already checked in today. Come back tomorrow for another stamp.")
    elif status == "expired":
        messages.error(request, "QR expired. Please scan again.")
    else:
        messages.error(request, "Check-ins are currently unavailable. Please ask the cashier.")
    return redirect("dashboard")

@never_cache
@staff_required
def staff_dashboard(request):
    today = timezone.localdate()
    return render(request, "loyalty/staff.html", {
        "invalid_rewards": Reward.objects.filter(active=True, visits_required__gt=CYCLE_LENGTH).count(),
        "today_count": Visit.objects.filter(visit_date=today).count(),
        "ready_count": Claim.objects.filter(redeemed_at__isnull=True).count(),
        "redeemed_count": Claim.objects.filter(redeemed_at__date=today).count(),
        "recent_visits": Visit.objects.select_related("customer")[:15],
        "recent_redemptions": Claim.objects.filter(redeemed_at__isnull=False).select_related("customer", "redeemed_by").order_by("-redeemed_at")[:10],
    })

@never_cache
@staff_required
def staff_qr(request):
    return render(request, "loyalty/qr.html")

@never_cache
@staff_required
def qr_image(request):
    if not Program.current().checkins_enabled:
        return HttpResponse("Check-ins are paused.", status=409)
    path = reverse("scan", kwargs={"token": create_token()})
    url = (settings.PUBLIC_BASE_URL + path) if settings.PUBLIC_BASE_URL else request.build_absolute_uri(path)
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=10, border=4)
    qr.add_data(url)
    qr.make(fit=True)
    buffer = BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(buffer, format="PNG")
    return HttpResponse(buffer.getvalue(), content_type="image/png")

@never_cache
@staff_required
@require_http_methods(["GET", "POST"])
def staff_redeem(request, code=None):
    if code is None:
        code = request.GET.get("code", "").strip().upper()
    if not code:
        return render(request, "loyalty/redeem.html")
    if request.method == "POST":
        status, claim = redeem_claim(code, request.user)
        if status == "success":
            messages.success(request, f"{claim.food} was redeemed successfully.")
        elif status == "already":
            messages.info(request, "That reward has already been redeemed.")
        else:
            messages.error(request, "Reward code not found.")
        return redirect("staff_redeem")
    claim = Claim.objects.select_related("customer").filter(code=code).first()
    return render(request, "loyalty/redeem.html", {"claim":claim, "searched":True, "code":code})


@never_cache
@require_safe
def install_app(request):
    return render(request, "loyalty/install.html")


@never_cache
@require_safe
def web_manifest(request):
    name = Program.current().name
    short_name = name if len(name) <= 14 else name.split()[0][:14]
    root = reverse("dashboard")
    return JsonResponse({
        "id": root,
        "name": f"{name} Loyalty",
        "short_name": short_name or "Loyalty",
        "description": "Collect restaurant visits and redeem free food on your digital loyalty card.",
        "start_url": root,
        "scope": root,
        "display": "standalone",
        "theme_color": "#086a72",
        "background_color": "#fff9ef",
        "icons": [
            {"src": static("loyalty/icons/icon-192.png"), "sizes": "192x192", "type": "image/png", "purpose": "any"},
            {"src": static("loyalty/icons/icon-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "any"},
            {"src": static("loyalty/icons/icon-maskable-512.png"), "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
        ],
    }, content_type="application/manifest+json")


@require_safe
def service_worker(request):
    # Serve at the origin root to allow the PWA's root scope; not a hashed static URL.
    path = Path(__file__).resolve().parent / "static" / "loyalty" / "service-worker.js"
    response = FileResponse(path.open("rb"), content_type="application/javascript")
    response["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response["Service-Worker-Allowed"] = "/"
    return response


def installation_url(request):
    path = reverse("install_app")
    base = getattr(settings, "PUBLIC_BASE_URL", "").rstrip("/")
    return (base + path) if base else request.build_absolute_uri(path)


@never_cache
@staff_required
@require_safe
def staff_install_qr(request):
    return render(request, "loyalty/install_qr.html", {"install_url": installation_url(request)})


@never_cache
@staff_required
@require_safe
def install_qr_image(request):
    # Permanent public installation link, deliberately without a visit token.
    qr = qrcode.QRCode(error_correction=qrcode.constants.ERROR_CORRECT_M, box_size=13, border=4)
    qr.add_data(installation_url(request))
    qr.make(fit=True)
    buffer = BytesIO()
    qr.make_image(fill_color="black", back_color="white").save(buffer, format="PNG")
    return HttpResponse(buffer.getvalue(), content_type="image/png")
