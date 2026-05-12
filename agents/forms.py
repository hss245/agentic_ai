from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password

from .models import Agent

User = get_user_model()


class DashboardUserForm(forms.Form):
    username = forms.CharField(max_length=150)
    email = forms.EmailField(required=False)
    display_name = forms.CharField(max_length=200, required=False)
    password = forms.CharField(widget=forms.PasswordInput)

    def clean_username(self):
        username = self.cleaned_data["username"].strip()
        if User.objects.filter(username__iexact=username).exists():
            raise forms.ValidationError("A user with that username already exists.")
        return username

    def clean_password(self):
        pwd = self.cleaned_data["password"]
        validate_password(pwd)
        return pwd


SYSTEM_PROMPT_PLACEHOLDER = (
    "Example:\n"
    "You are a XYZ at a ABC fab. "
    "Answer questions about EUV/DUV exposure parameters, resist stacks, "
    "overlay, CD uniformity, and defectivity trends.\n"
    "\n"
    "Style:\n"
    "- Be concise and technical.\n"
    "- Prefer bullet lists and short tables for parameter comparisons.\n"
    "- Always include units (nm, mJ/cm², etc.) and cite the source file, "
    "page/slide, or row number when available.\n"
    "- If the user asks for a recommendation, give one, then explain the "
    "trade-offs in 2-3 bullets.\n"
)


class AgentForm(forms.ModelForm):
    class Meta:
        model = Agent
        fields = ["name", "product_owner", "system_prompt"]
        widgets = {
            "system_prompt": forms.Textarea(attrs={
                "rows": 10,
                "placeholder": SYSTEM_PROMPT_PLACEHOLDER,
                "class": "mono",
            }),
        }
        labels = {
            "system_prompt": "System prompt",
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if name.lower() in {"general", "session"}:
            raise forms.ValidationError(
                "'General' and 'Session' are reserved agent names."
            )
        return name
