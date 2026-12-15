from base64 import b64decode
from hashlib import sha1
from io import BytesIO

from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from PIL import Image

IMAGE_FORMATS = ["JPEG", "PNG", "WEBP"]
MAX_IMAGE_SIZE = 1024 * 1024


def get_extension(content: bytes) -> str:
    """Формат фото."""
    try:
        with Image.open(BytesIO(content), formats=IMAGE_FORMATS) as image:
            image.verify()
            return image.format.lower()
    except (OSError, SyntaxError, Image.DecompressionBombError):
        raise ValueError("Фото має бути JPEG, PNG або WEBP")


def save_image(text: str) -> str:
    """Зберегти фото з Base64."""
    try:
        content = b64decode(text)
    except ValueError:
        raise ValueError("Фото має бути у Base64")
    if len(content) > MAX_IMAGE_SIZE:
        raise ValueError("Фото більше 1 МБ")

    extension = get_extension(content)
    name = f"products/{sha1(content).hexdigest()}.{extension}"
    if default_storage.exists(name):
        return name
    return default_storage.save(name, ContentFile(content))
