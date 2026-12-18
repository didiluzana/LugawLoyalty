import secrets
from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

CYCLE_LENGTH = 10

def new_reward_code():
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return "".join(secrets.choice(alphabet) for _ in range(10))

class Program(models.Model):
    name = models.CharField(max_length=80, default="Lugawan sa Simbahan")
    checkins_enabled = models.BooleanField(default=True)
    def __str__(self):
        return self.name

    @classmethod
    def current(cls):
        return cls.objects.get_or_create(pk=1)[0]

class Reward(models.Model):
    food = models.CharField("Free food or item", max_length=100)
    visits_required = models.PositiveIntegerField(
        "Visit milestone in each 10-visit cycle",
        validators=[MinValueValidator(1), MaxValueValidator(CYCLE_LENGTH)],
        help_text="Award this item once when the customer reaches this visit in each card (1–10).",
    )
    description = models.CharField(max_length=180, blank=True)
    active = models.BooleanField(default=True)
    class Meta:
        ordering = ["visits_required", "pk"]
        constraints = [models.CheckConstraint(condition=models.Q(visits_required__gte=1), name="reward_positive_visits")]
    def __str__(self):
        return f"{self.food} at visit {self.visits_required} of each card"

class Visit(models.Model):
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="loyalty_visits")
    visit_date = models.DateField()
    created_at = models.DateTimeField(auto_now_add=True)
    class Meta:
        ordering = ["-created_at"]
        constraints = [models.UniqueConstraint(fields=["customer", "visit_date"], name="one_visit_per_customer_per_day")]
    def __str__(self):
        return f"{self.customer} • {self.visit_date}"

class Claim(models.Model):
    customer = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, related_name="loyalty_claims")
    reward = models.ForeignKey(Reward, on_delete=models.PROTECT, related_name="claims")
    earned_visit = models.ForeignKey(Visit, on_delete=models.PROTECT, related_name="earned_rewards")
    food = models.CharField(max_length=100)
    milestone = models.PositiveIntegerField()
    period = models.PositiveIntegerField()
    code = models.CharField(max_length=10, unique=True, default=new_reward_code, editable=False)
    earned_at = models.DateTimeField(auto_now_add=True)
    redeemed_at = models.DateTimeField(null=True, blank=True)
    redeemed_by = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.PROTECT, null=True, blank=True, related_name="processed_claims")
    class Meta:
        ordering = ["-earned_at"]
        constraints = [models.UniqueConstraint(fields=["reward", "earned_visit"], name="one_reward_per_milestone_visit")]
    @property
    def redeemed(self):
        return self.redeemed_at is not None
    def __str__(self):
        return f"{self.food} — {self.code}"
