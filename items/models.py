
from django.conf import settings
from django.core.validators import MinValueValidator
from django.db import models

from .validators import validate_item_image


class Category(models.Model):

    name = models.CharField(
        max_length=100,
        unique=True
    )

    slug = models.SlugField(
        max_length=120,
        unique=True
    )

    description = models.TextField(
        blank=True
    )

    is_active = models.BooleanField(
        default=True
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "Categories"

    def __str__(self):
        return self.name


class Item(models.Model):

    class Condition(models.TextChoices):
        NEW = "NEW", "New"
        LIKE_NEW = "LIKE_NEW", "Like New"
        GOOD = "GOOD", "Good"
        FAIR = "FAIR", "Fair"

    class Status(models.TextChoices):
        DRAFT = "DRAFT", "Draft"
        ACTIVE = "ACTIVE", "Active"
        ARCHIVED = "ARCHIVED", "Archived"

    owner = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="shared_items"
    )

    category = models.ForeignKey(
        Category,
        on_delete=models.PROTECT,
        related_name="items"
    )

    # Used when the user selects the Other category.
    other_category = models.CharField(
        max_length=100,
        blank=True,
        default="",
        help_text="Specify the item category if you selected Other."
    )

    name = models.CharField(
        max_length=150
    )

    description = models.TextField()

    condition = models.CharField(
        max_length=10,
        choices=Condition.choices,
        default=Condition.GOOD
    )

    image = models.ImageField(
        upload_to="items/",
        blank=True,
        null=True,
        validators=[validate_item_image]
    )

    max_lending_days = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(1)]
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.DRAFT
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(max_lending_days__gte=1),
                name="item_max_lending_days_at_least_one"
            )
        ]

    def __str__(self):
        return self.name


class ItemCommunity(models.Model):

    class ListingStatus(models.TextChoices):
        ACTIVE = "ACTIVE", "Active"
        PAUSED = "PAUSED", "Paused"
        REMOVED = "REMOVED", "Removed"

    item = models.ForeignKey(
        Item,
        on_delete=models.CASCADE,
        related_name="community_listings"
    )

    community = models.ForeignKey(
        "communities.Community",
        on_delete=models.PROTECT,
        related_name="item_listings"
    )

    status = models.CharField(
        max_length=10,
        choices=ListingStatus.choices,
        default=ListingStatus.ACTIVE
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["item", "community"],
                name="unique_item_community_listing"
            )
        ]

    def __str__(self):
        return f"{self.item.name} - {self.community.name}"


class BorrowRequest(models.Model):

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pending"
        APPROVED = "APPROVED", "Approved"
        REJECTED = "REJECTED", "Rejected"
        CANCELLED = "CANCELLED", "Cancelled"
        COMPLETED = "COMPLETED", "Completed"

    borrower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.PROTECT,
        related_name="borrow_requests"
    )

    item = models.ForeignKey(
        Item,
        on_delete=models.PROTECT,
        related_name="borrow_requests"
    )

    community = models.ForeignKey(
        "communities.Community",
        on_delete=models.PROTECT,
        related_name="borrow_requests"
    )

    start_date = models.DateField()

    end_date = models.DateField()

    purpose = models.TextField(
        max_length=500,
        help_text="Explain why you need this item."
    )

    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.PENDING
    )

    created_at = models.DateTimeField(auto_now_add=True)

    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(
                    end_date__gte=models.F("start_date")
                ),
                name="borrow_request_valid_date_range"
            )
        ]

    def __str__(self):
        return (
            f"{self.borrower.username} - "
            f"{self.item.name} ({self.status})"
        )


class BorrowingTransaction(models.Model):

    class Status(models.TextChoices):
        HANDOVER_PENDING = "HANDOVER_PENDING", "Handover Pending"
        ACTIVE = "ACTIVE", "Item Borrowed"
        RETURN_REQUESTED = "RETURN_REQUESTED", "Return Requested"
        COMPLETED = "COMPLETED", "Completed"

    borrow_request = models.OneToOneField(
        BorrowRequest,
        on_delete=models.PROTECT,
        related_name="transaction"
    )

    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.HANDOVER_PENDING
    )

    # Handover confirmation
    owner_handover_confirmed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    borrower_handover_confirmed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    owner_handover_condition = models.TextField(
        blank=True,
        max_length=500
    )

    borrower_handover_condition = models.TextField(
        blank=True,
        max_length=500
    )

    # Return process
    return_requested_at = models.DateTimeField(
        null=True,
        blank=True
    )

    borrower_return_condition = models.TextField(
        blank=True,
        max_length=500
    )

    owner_return_confirmed_at = models.DateTimeField(
        null=True,
        blank=True
    )

    owner_return_condition = models.TextField(
        blank=True,
        max_length=500
    )

    created_at = models.DateTimeField(
        auto_now_add=True
    )

    updated_at = models.DateTimeField(
        auto_now=True
    )

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return (
            f"{self.borrow_request.item.name} - "
            f"{self.borrow_request.borrower.username} "
            f"({self.status})"
        )
