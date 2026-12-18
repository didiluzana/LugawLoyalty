import re
from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, UserCreationForm
from django.core.exceptions import ValidationError

User = get_user_model()

def normalize_phone(value):
    phone = re.sub(r"[\s()+-]", "", value.strip())
    if re.fullmatch(r"09\d{9}", phone):
        return phone
    if re.fullmatch(r"639\d{9}", phone):
        return "0" + phone[2:]
    raise ValidationError("Enter a Philippine mobile number, such as 09171234567.")

class RegisterForm(UserCreationForm):
    name = forms.CharField(max_length=100, label="Full name", widget=forms.TextInput(attrs={"autocomplete": "name", "placeholder": "Your name"}))
    phone = forms.CharField(max_length=24, label="Mobile number", widget=forms.TextInput(attrs={"type":"tel", "autocomplete":"tel", "placeholder":"09XX XXX XXXX"}))
    class Meta:
        model = User
        fields = ("name", "phone", "password1", "password2")

    def clean_phone(self):
        phone = normalize_phone(self.cleaned_data["phone"])
        if User.objects.filter(username=phone).exists():
            raise ValidationError("This mobile number is already registered. Please sign in.")
        return phone

    def _post_clean(self):
        self.instance.username = self.cleaned_data.get("phone", "")
        self.instance.first_name = self.cleaned_data.get("name", "")
        super()._post_clean()

    def save(self, commit=True):
        user = super().save(commit=False)
        user.username = self.cleaned_data["phone"]
        user.first_name = self.cleaned_data["name"]
        if commit:
            user.save()
        return user

class LoginForm(AuthenticationForm):
    username = forms.CharField(label="Mobile number or staff username", widget=forms.TextInput(attrs={"autocomplete":"username", "placeholder":"09XX XXX XXXX"}))

    def clean_username(self):
        raw = self.cleaned_data["username"]
        try:
            return normalize_phone(raw)
        except ValidationError:
            return raw.strip()
