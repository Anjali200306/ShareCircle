
import re

from django import forms

from .models import Community


class CommunityCreateForm(forms.ModelForm):

    class Meta:
        model = Community

        fields = [
            "name",
            "description",
            "location"
        ]

        widgets = {
            "name": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter community name",
                "maxlength": "150"
            }),

            "description": forms.Textarea(attrs={
                "class": "form-control",
                "placeholder": "Describe your community",
                "rows": 4
            }),

            "location": forms.TextInput(attrs={
                "class": "form-control",
                "placeholder": "Enter city, area or society name",
                "maxlength": "255"
            })
        }

    def clean_name(self):
        name = self.cleaned_data["name"].strip()

        if not name:
            raise forms.ValidationError(
                "Community name cannot be empty."
            )

        return name

    def clean_description(self):
        description = self.cleaned_data.get("description", "")
        return description.strip()

    def clean_location(self):
        location = self.cleaned_data["location"].strip()

        if not location:
            raise forms.ValidationError(
                "Community location cannot be empty."
            )

        return location


class JoinCommunityForm(forms.Form):

    invitation_code = forms.CharField(
        max_length=10,
        min_length=10,
        required=True,
        label="Invitation Code",
        widget=forms.TextInput(attrs={
            "class": "form-control",
            "placeholder": "Enter your 10-character invitation code",
            "autocomplete": "off",
            "maxlength": "10"
        })
    )

    def clean_invitation_code(self):
        code = self.cleaned_data["invitation_code"].strip().upper()

        if not re.fullmatch(r"[A-Z0-9]{10}", code):
            raise forms.ValidationError(
                "Invitation code must contain exactly 10 letters "
                "or numbers."
            )

        return code
