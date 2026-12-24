"""Checks on uploaded files. The type always comes from the contents, because the
name and type that a browser sends can be anything."""

import io

from fastapi import UploadFile
from PIL import Image, ImageOps

from app.core.errors import InvalidFieldError

MAX_FILE_BYTES = 5 * 1024 * 1024
# The whole request: the file, plus the other form fields around it.
MAX_UPLOAD_BODY = MAX_FILE_BYTES + 64 * 1024

_PHOTO_SIZE = 640
# A small file can unpack into a huge picture. These limits fit a phone's camera and
# the free server's 512 MB of memory.
_MAX_PIXELS = 60_000_000
_MAX_DECODED_PIXELS = 16_000_000


def _read(upload: UploadFile) -> bytes:
    data = upload.file.read(MAX_FILE_BYTES + 1)
    if len(data) > MAX_FILE_BYTES:
        raise InvalidFieldError("file", "The file must be 5 MB or smaller")
    return data


def _open_image(data: bytes) -> Image.Image | None:
    """Return a decoded JPEG or PNG, or None if it is not one. Large JPEGs are
    decoded at a reduced size, which is enough to show that they are real."""
    try:
        image = Image.open(io.BytesIO(data), formats=["JPEG", "PNG"])
        too_large = image.width * image.height > _MAX_PIXELS
        image.draft("RGB", (_PHOTO_SIZE * 2, _PHOTO_SIZE * 2))
        if too_large or image.width * image.height > _MAX_DECODED_PIXELS:
            raise InvalidFieldError("file", "This picture has too many pixels. Use a smaller one")
        image.load()
    except (OSError, SyntaxError, ValueError, Image.DecompressionBombError):
        return None
    return image


def read_document(upload: UploadFile) -> tuple[bytes, str]:
    """Return an ID document unchanged, with its real content type."""
    data = _read(upload)
    if data.startswith(b"%PDF-"):
        return data, "application/pdf"
    image = _open_image(data)
    if image is None:
        raise InvalidFieldError("file", "Choose a JPEG or PNG photo, or a PDF")
    # Some phones save a kind of JPEG that Pillow calls MPO.
    return data, "image/png" if image.format == "PNG" else "image/jpeg"


def read_photo(upload: UploadFile) -> tuple[bytes, str]:
    """Return a profile photo as a small square JPEG.

    Saving it again also drops hidden data, such as the place a phone took it.
    """
    image = _open_image(_read(upload))
    if image is None:
        raise InvalidFieldError("file", "Choose a JPEG or PNG photo")
    image = ImageOps.exif_transpose(image).convert("RGBA")
    background = Image.new("RGBA", image.size, "white")
    image = Image.alpha_composite(background, image).convert("RGB")
    image = ImageOps.fit(image, (_PHOTO_SIZE, _PHOTO_SIZE))
    output = io.BytesIO()
    image.save(output, "JPEG", quality=85)
    return output.getvalue(), "image/jpeg"
