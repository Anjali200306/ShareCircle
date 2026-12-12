from django.core.exceptions import ValidationError
from PIL import Image


MAX_IMAGE_SIZE = 5 * 1024 * 1024  # 5 MB

ALLOWED_IMAGE_FORMATS = ["JPEG", "PNG", "WEBP"]


def validate_item_image(image):
    """
    Validate uploaded item images.

    Allowed formats: JPEG, PNG, WebP
    Maximum size: 5 MB
    """

    if not image:
        return

    # Check file size
    if image.size > MAX_IMAGE_SIZE:
        raise ValidationError(
            "Image size cannot exceed 5 MB."
        )

    try:
        uploaded_image = Image.open(image)
        uploaded_image.verify()

        if uploaded_image.format not in ALLOWED_IMAGE_FORMATS:
            raise ValidationError(
                "Only JPEG, PNG and WebP images are allowed."
            )

    except ValidationError:
        raise

    except Exception:
        raise ValidationError(
            "Please upload a valid image file."
        )

    finally:
        image.seek(0)