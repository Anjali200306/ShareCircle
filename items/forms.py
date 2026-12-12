
from django import forms
from django.utils import timezone

from communities.models import Community, Membership
from .models import (
    Category,
    Item,
    ItemCommunity,
    BorrowRequest,
)


class ItemForm(forms.ModelForm):

    communities = forms.ModelMultipleChoiceField(
        queryset=Community.objects.none(),
        required=True,
        widget=forms.SelectMultiple(
            attrs={
                "class": "form-select",
                "size": 5,
            }
        ),
        help_text=(
            "Select at least one community where you are "
            "an approved member."
        )
    )

    class Meta:
        model = Item

        fields = [
            "name",
            "description",
            "category",
            "other_category",
            "condition",
            "image",
            "max_lending_days",
            "communities",
        ]

        widgets = {
            "name": forms.TextInput(
                attrs={"class": "form-control"}
            ),
            "description": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                }
            ),
            "category": forms.Select(
                attrs={
                    "class": "form-select",
                    "id": "id_category",
                }
            ),
            "other_category": forms.TextInput(
                attrs={
                    "class": "form-control",
                    "id": "id_other_category",
                    "placeholder": "Enter your item category",
                }
            ),
            "condition": forms.Select(
                attrs={"class": "form-select"}
            ),
            "image": forms.ClearableFileInput(
                attrs={
                    "class": "form-control",
                    "accept": "image/*",
                }
            ),
            "max_lending_days": forms.NumberInput(
                attrs={
                    "class": "form-control",
                    "min": 1,
                }
            ),
        }

    def __init__(self, *args, user=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.fields["category"].queryset = Category.objects.filter(
            is_active=True
        ).order_by("name")

        self.fields["other_category"].required = False
        self.fields["other_category"].help_text = (
            "Required only when you select Other."
        )

        if user and user.is_authenticated:
            self.fields["communities"].queryset = (
                Community.objects.filter(
                    memberships__user=user,
                    memberships__status=Membership.Status.APPROVED,
                    is_active=True,
                ).distinct().order_by("name")
            )

    def clean(self):
        cleaned_data = super().clean()

        category = cleaned_data.get("category")
        other_category = (
            cleaned_data.get("other_category") or ""
        ).strip()

        if category and category.name.strip().casefold() == "other":

            if not other_category:
                self.add_error(
                    "other_category",
                    "Please specify your item category."
                )

            elif len(other_category) > 100:
                self.add_error(
                    "other_category",
                    "The custom category cannot exceed 100 characters."
                )

            cleaned_data["other_category"] = other_category

        else:
            cleaned_data["other_category"] = ""

        return cleaned_data


class BorrowRequestForm(forms.ModelForm):

    class Meta:
        model = BorrowRequest

        fields = [
            "community",
            "start_date",
            "end_date",
            "purpose",
        ]

        widgets = {
            "community": forms.Select(
                attrs={"class": "form-select"}
            ),
            "start_date": forms.DateInput(
                attrs={
                    "class": "form-control",
                    "type": "date",
                }
            ),
            "end_date": forms.DateInput(
                attrs={
                    "class": "form-control",
                    "type": "date",
                }
            ),
            "purpose": forms.Textarea(
                attrs={
                    "class": "form-control",
                    "rows": 4,
                    "placeholder": "Explain why you need this item.",
                }
            ),
        }

    def __init__(self, *args, user=None, item=None, **kwargs):
        super().__init__(*args, **kwargs)

        self.user = user
        self.item = item

        if user and item:
            community_ids = ItemCommunity.objects.filter(
                item=item,
                status=ItemCommunity.ListingStatus.ACTIVE,
                community__is_active=True,
                community__memberships__user=user,
                community__memberships__status=Membership.Status.APPROVED,
            ).values_list(
                "community_id",
                flat=True
            )

            self.fields["community"].queryset = (
                Community.objects.filter(
                    id__in=community_ids
                ).order_by("name")
            )
        else:
            self.fields["community"].queryset = Community.objects.none()

    def clean(self):
        cleaned_data = super().clean()

        start_date = cleaned_data.get("start_date")
        end_date = cleaned_data.get("end_date")

        if not self.item or not self.user:
            return cleaned_data

        if self.item.owner_id == self.user.id:
            raise forms.ValidationError(
                "You cannot borrow your own item."
            )

        existing_request = BorrowRequest.objects.filter(
            borrower=self.user,
            item=self.item,
            status__in=[
                BorrowRequest.Status.PENDING,
                BorrowRequest.Status.APPROVED,
            ],
        ).exists()

        if existing_request:
            raise forms.ValidationError(
                "You already have a pending or approved "
                "request for this item."
            )

        if start_date and start_date < timezone.localdate():
            self.add_error(
                "start_date",
                "The start date cannot be in the past."
            )

        if start_date and end_date:

            if end_date < start_date:
                self.add_error(
                    "end_date",
                    "The return date cannot be before the start date."
                )

            elif (
                (end_date - start_date).days + 1
                > self.item.max_lending_days
            ):
                self.add_error(
                    "end_date",
                    f"This item can be borrowed for a maximum of "
                    f"{self.item.max_lending_days} days."
                )

        return cleaned_data
