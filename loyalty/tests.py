from datetime import timedelta
from unittest.mock import patch
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.test import Client, TestCase, override_settings
from django.urls import reverse
from django.utils import timezone
from .models import Claim, Program, Reward, Visit
from .services import create_token, cycle_number, cycle_position, redeem_claim, stamp_visit, valid_token

User = get_user_model()

class LoyaltyTests(TestCase):
    def setUp(self):
        cache.clear()
        Reward.objects.all().delete()
        self.reward = Reward.objects.create(food="Free grilled fish", visits_required=3)
        self.customer = User.objects.create_user(username="09171234567", first_name="Loyal Customer", password="Good-Food!2026")
        self.staff = User.objects.create_user(username="cashier", password="Strong-Cashier!2026", is_staff=True)
        self.client.force_login(self.customer)

    def test_scan_get_is_safe_and_post_records_only_once(self):
        url = reverse("scan", args=[create_token()])
        self.assertContains(self.client.get(url), "Checking in")
        self.assertEqual(Visit.objects.count(), 0)
        response = self.client.post(url, follow=True)
        self.assertContains(response, "Visit recorded!")
        self.assertContains(response, "Today’s stamp collected")
        self.assertEqual(Visit.objects.count(), 1)
        self.assertContains(self.client.post(url, follow=True), "already checked in today")
        self.assertEqual(Visit.objects.count(), 1)

    def test_invalid_or_expired_qr(self):
        with patch("django.core.signing.time.time", return_value=1):
            expired = create_token()
        self.assertFalse(valid_token(expired))
        for token in (expired, "tampered-token"):
            self.assertContains(self.client.post(reverse("scan", args=[token]), follow=True), "expired")
        self.assertEqual(Visit.objects.count(), 0)

    def test_qr_remains_valid_after_auth_registration(self):
        self.client.logout()
        url = reverse("scan", args=[create_token()])
        self.assertRedirects(self.client.get(url), reverse("login"))
        response = self.client.post(reverse("register"), {
            "name": "New Member", "phone": "+63 917 333 2222",
            "password1": "Good-Food!2030", "password2": "Good-Food!2030",
        })
        self.assertRedirects(response, url)
        self.assertEqual(Visit.objects.count(), 0)
        self.client.post(url)
        customer = User.objects.get(username="09173332222")
        self.assertEqual(customer.loyalty_visits.count(), 1)
        self.assertTrue(customer.check_password("Good-Food!2030"))

    def test_login_normalizes_phone(self):
        self.client.logout()
        response = self.client.post(reverse("login"), {"username":"+63 917 123 4567","password":"Good-Food!2026"})
        self.assertRedirects(response, reverse("dashboard"))

    def test_duplicate_phone_rejected(self):
        self.client.logout()
        response = self.client.post(reverse("register"), {"name":"Other","phone":"+639171234567","password1":"Other-Food!2030","password2":"Other-Food!2030"})
        self.assertContains(response, "already registered")
        self.assertEqual(User.objects.filter(username="09171234567").count(), 1)

    def test_multiple_rewards_and_redemption(self):
        other = Reward.objects.create(food="Free rice", visits_required=3)
        today = timezone.localdate()
        for days in (1, 2):
            Visit.objects.create(customer=self.customer, visit_date=today-timedelta(days=days))
        status, claims = stamp_visit(self.customer, create_token())
        self.assertEqual(status, "success")
        self.assertEqual(len(claims), 2)
        self.assertEqual({c.reward_id for c in claims}, {self.reward.id, other.id})
        self.assertContains(self.client.get(reverse("dashboard")), "Ready to redeem")
        self.assertEqual(stamp_visit(self.customer, create_token())[0], "duplicate")
        code = claims[0].code
        self.assertEqual(redeem_claim(code, self.customer)[0], "forbidden")
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse("staff_redeem"), {"code":code}), "Valid reward")
        self.assertEqual(Claim.objects.get(code=code).redeemed_at, None)
        self.assertContains(self.client.post(reverse("staff_confirm", args=[code]), follow=True), "redeemed successfully")
        self.assertEqual(Claim.objects.get(code=code).redeemed_by, self.staff)
        self.assertContains(self.client.post(reverse("staff_confirm", args=[code]), follow=True), "already been redeemed")

    def test_repeats_after_next_cycle_and_snapshots_food(self):
        today = timezone.localdate()
        for days in range(1, 13):
            Visit.objects.create(customer=self.customer, visit_date=today-timedelta(days=days))
        _, claims = stamp_visit(self.customer, create_token())
        self.assertEqual(claims[0].milestone, 13)
        self.reward.food = "New item"
        self.reward.save()
        self.assertEqual(Claim.objects.get(pk=claims[0].pk).food, "Free grilled fish")

    def test_pause_and_disabled_reward(self):
        program = Program.current()
        program.checkins_enabled = False
        program.save()
        self.assertEqual(stamp_visit(self.customer, create_token())[0], "paused")
        self.assertEqual(Visit.objects.count(), 0)
        program.checkins_enabled = True
        program.save()
        self.reward.active = False
        self.reward.save()
        today = timezone.localdate()
        for days in (1, 2):
            Visit.objects.create(customer=self.customer, visit_date=today-timedelta(days=days))
        self.assertEqual(stamp_visit(self.customer, create_token()), ("success", []))
        self.assertEqual(Claim.objects.count(), 0)

    def test_staff_pages_protected(self):
        for name in ("staff_dashboard", "staff_qr", "qr_image", "staff_redeem"):
            self.assertEqual(self.client.get(reverse(name)).status_code, 403)
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse("staff_dashboard")), "Show check-in QR")
        self.assertContains(self.client.get(reverse("staff_qr")), "Scan to earn a stamp")
        image = self.client.get(reverse("qr_image"))
        self.assertEqual(image.status_code, 200)
        self.assertEqual(image["Content-Type"], "image/png")
        self.assertTrue(image.content.startswith(b"\x89PNG"))
        self.assertIn("no-store", image["Cache-Control"])
        self.assertEqual(stamp_visit(self.staff, create_token())[0], "staff")

    def test_csrf_required(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.customer)
        self.assertEqual(client.post(reverse("scan", args=[create_token()])).status_code, 403)
        self.assertEqual(Visit.objects.count(), 0)

    def test_three_milestones_in_one_ten_visit_card(self):
        Reward.objects.create(food="Free rice", visits_required=5)
        Reward.objects.create(food="Free meal", visits_required=10)
        first_day = timezone.localdate()
        expected = {3: "Free grilled fish", 5: "Free rice", 10: "Free meal",
                    13: "Free grilled fish", 15: "Free rice", 20: "Free meal"}
        first_claim = None
        for number in range(1, 22):
            day = first_day + timedelta(days=number - 1)
            with patch("loyalty.services.timezone.localdate", return_value=day):
                status, earned = stamp_visit(self.customer, create_token())
                self.assertEqual(status, "success")
                self.assertEqual([claim.food for claim in earned], [expected[number]] if number in expected else [], f"visit {number}")
                if number == 3:
                    first_claim = earned[0]
                    self.assertEqual(redeem_claim(first_claim.code, self.staff)[0], "success")
                if number in (10, 20):
                    response = self.client.get(reverse("dashboard"))
                    self.assertEqual(response.context["position"], 10)
                    self.assertContains(response, "Card complete!")
                if number in (11, 21):
                    response = self.client.get(reverse("dashboard"))
                    self.assertEqual(response.context["position"], 1)
                    self.assertEqual(response.context["cycle_number"], (number - 1) // 10 + 1)
                    self.assertNotContains(response, "Card complete!")
        self.assertEqual(Visit.objects.count(), 21)
        self.assertEqual(Claim.objects.count(), 6)
        self.assertEqual(list(Claim.objects.order_by("milestone").values_list("milestone", flat=True)), list(expected))
        self.assertTrue(Claim.objects.get(pk=first_claim.pk).redeemed)
        self.assertEqual(Claim.objects.filter(redeemed_at__isnull=True).count(), 5)

    def test_existing_issued_rewards_are_preserved(self):
        day = timezone.localdate()
        visits = [Visit.objects.create(customer=self.customer, visit_date=day-timedelta(days=i)) for i in range(6, 0, -1)]
        old_claim = Claim.objects.create(customer=self.customer, reward=self.reward,
            earned_visit=visits[-1], food="Old free item", milestone=6, period=3)
        self.assertEqual(stamp_visit(self.customer, create_token()), ("success", []))
        self.assertEqual(self.client.get(reverse("dashboard")).context["position"], 7)
        self.assertEqual(Claim.objects.get(pk=old_claim.pk).food, "Old free item")
        self.assertEqual(redeem_claim(old_claim.code, self.staff)[0], "success")

    def test_card_bounds_and_reward_limit(self):
        self.assertEqual((cycle_position(0), cycle_number(0)), (0, 1))
        self.assertEqual((cycle_position(10), cycle_number(10)), (10, 1))
        self.assertEqual((cycle_position(11), cycle_number(11)), (1, 2))
        invalid = Reward(food="Out of card", visits_required=11)
        with self.assertRaises(ValidationError):
            invalid.full_clean()

    def test_stamp_labels_show_configured_free_food(self):
        Reward.objects.create(food="Garlic rice", visits_required=5)
        fish = Reward.objects.create(food="Grilled fish", visits_required=10)
        Reward.objects.create(food="Iced tea", visits_required=3)
        Reward.objects.create(food="Hidden item", visits_required=8, active=False)
        response = self.client.get(reverse("dashboard"))
        self.assertEqual(response.context["stamps"][2]["labels"], ["Free grilled fish", "Free Iced tea"])
        self.assertEqual(response.context["stamps"][4]["labels"], ["Free Garlic rice"])
        self.assertEqual(response.context["stamps"][9]["labels"], ["Free Grilled fish"])
        self.assertContains(response, '<small class="stamp-food">Free Grilled fish</small>', html=True)
        self.assertNotContains(response, "<small>Reward</small>", html=True)
        self.assertNotContains(response, "Free Free")
        self.assertNotContains(response, "Hidden item")
        fish.food = "Tempura"
        fish.save()
        self.assertContains(self.client.get(reverse("dashboard")), '<small class="stamp-food">Free Tempura</small>', html=True)

    def test_customer_dashboard_includes_in_app_scanner(self):
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, 'id="open-qr-scanner"')
        self.assertContains(response, 'Scan QR Code')
        self.assertContains(response, 'id="customer-qr-scanner"')
        self.assertContains(response, 'data-scan-path="/scan/QR_TOKEN_PLACEHOLDER/"')
        self.assertContains(response, 'loyalty/vendor/jsQR.js')
        self.assertContains(response, 'loyalty/scanner.js')
        self.client.force_login(self.staff)
        self.assertNotContains(self.client.get(reverse("staff_dashboard")), 'id="open-qr-scanner"')

    def test_install_page_is_public_and_does_not_record_visit(self):
        self.client.logout()
        response = self.client.get(reverse("install_app"))
        self.assertContains(response, "Add your loyalty app")
        self.assertContains(response, "Add to Home Screen")
        self.assertContains(response, reverse("dashboard"))
        self.assertContains(response, reverse("web_manifest"))
        self.assertEqual(Visit.objects.count(), 0)

    def test_manifest_and_root_service_worker(self):
        from django.contrib.staticfiles import finders
        self.client.logout()
        response = self.client.get(reverse("web_manifest"))
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/manifest+json")
        manifest = response.json()
        self.assertEqual(manifest["start_url"], "/")
        self.assertEqual(manifest["scope"], "/")
        self.assertEqual(manifest["display"], "standalone")
        self.assertTrue({"192x192", "512x512"}.issubset({x["sizes"] for x in manifest["icons"]}))
        for name in ("icon-192.png", "icon-512.png", "icon-maskable-512.png", "icon-180.png"):
            self.assertIsNotNone(finders.find("loyalty/icons/" + name))
        worker = self.client.get(reverse("service_worker"))
        self.assertEqual(worker.status_code, 200)
        self.assertEqual(worker["Service-Worker-Allowed"], "/")
        self.assertIn("no-store", worker["Cache-Control"])
        self.assertIn(b"Network-only", b"".join(worker.streaming_content))

    @override_settings(PUBLIC_BASE_URL="https://loyalty.example.com")
    def test_staff_install_qr_is_separate_and_permanent(self):
        self.assertEqual(self.client.get(reverse("staff_install_qr")).status_code, 403)
        self.assertEqual(self.client.get(reverse("install_qr_image")).status_code, 403)
        self.client.force_login(self.staff)
        self.assertContains(self.client.get(reverse("staff_dashboard")), "App install QR")
        page = self.client.get(reverse("staff_install_qr"))
        self.assertContains(page, "https://loyalty.example.com/install/")
        self.assertContains(page, "not for recording visits")
        first = self.client.get(reverse("install_qr_image"))
        second = self.client.get(reverse("install_qr_image"))
        self.assertEqual(first.status_code, 200)
        self.assertEqual(first["Content-Type"], "image/png")
        self.assertTrue(first.content.startswith(b"\x89PNG"))
        self.assertEqual(first.content, second.content)
        self.assertEqual(Visit.objects.count(), 0)

    def test_lugawan_branding_manifest_and_header(self):
        self.assertEqual(Program.current().name, "Lugawan sa Simbahan")
        response = self.client.get(reverse("dashboard"))
        self.assertContains(response, "Lugawan sa Simbahan Loyalty | My card")
        self.assertContains(response, "loyalty/icons/brand-bowl.png")
        self.assertNotContains(response, "Tawi-Tawi Seafood")
        manifest = self.client.get(reverse("web_manifest")).json()
        self.assertEqual(manifest["name"], "Lugawan sa Simbahan Loyalty")
        self.assertEqual(manifest["short_name"], "Lugawan")
        from django.contrib.staticfiles import finders
        from PIL import Image
        for filename, size in (("icon-180.png",180),("icon-192.png",192),("icon-512.png",512),("icon-maskable-512.png",512),("brand-bowl.png",512)):
            path = finders.find("loyalty/icons/" + filename)
            with Image.open(path) as icon:
                self.assertEqual(icon.size, (size, size))
