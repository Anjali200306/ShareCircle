from io import BytesIO

from django.core.files.base import ContentFile
from PIL import Image, ImageOps


ALLOWED_FORMATS = {
    "JPEG": ("JPEG", "jpg"),
    "PNG": ("PNG", "png"),
    "WEBP": ("WEBP", "webp"),
}


def process_item_image(uploaded_image):
    """
    Reprocess an uploaded image.

    - Corrects image orientation.
    - Removes EXIF metadata by creating a fresh image.
    - Re-encodes the image in its original supported format.
    """

    uploaded_image.seek(0)

    with Image.open(uploaded_image) as original:
        image_format = original.format

        if image_format not in ALLOWED_FORMATS:
            raise ValueError("Unsupported image format.")

        output_format, extension = ALLOWED_FORMATS[image_format]

        image = ImageOps.exif_transpose(original)
        image.load()

        output = BytesIO()

        if output_format == "JPEG":
            image = image.convert("RGB")
            image.save(output, format="JPEG", quality=85, optimize=True)

        elif output_format == "PNG":
            image.save(output, format="PNG", optimize=True)

        elif output_format == "WEBP":
            image.save(output, format="WEBP", quality=85, method=6)

    output.seek(0)

    filename = f"item_image.{extension}"

    return ContentFile(output.read(), name=filename)