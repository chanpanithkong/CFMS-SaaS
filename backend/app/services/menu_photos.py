"""Pictures of menu items.

Every upload is drawn again as one small WebP of the same shape. The till loads it fast, and nothing else that was in the
file, such as the place a phone adds, is kept. The pictures are public like a printed menu, under a name nobody can guess;
receipts and documents stay private attachments (SEC-24).
"""
from io import BytesIO
import re
import uuid
import warnings

from PIL import Image, ImageOps

from app.core.exceptions import AppError
from app.services.storage_service import MAX_UPLOAD_BYTES, delete_object, read_object_bytes, store_object

SIZE = (640, 480)
CODE_SIZE = (1000, 1500)
# A small file can hold a huge picture that would fill the memory of the server
MAX_PIXELS = 60_000_000
FOLDER = "menu_photos"
_NAME = re.compile(r"[0-9a-f]{32}")


def _draw(raw: bytes, whole: bool) -> bytes:
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", Image.DecompressionBombWarning)
            picture = Image.open(BytesIO(raw), formats=("JPEG", "PNG", "WEBP"))
        if picture.width * picture.height > MAX_PIXELS:
            raise AppError(413, "PHOTO_TOO_LARGE", "The picture has too many pixels. Use a smaller one.")
        picture = ImageOps.exif_transpose(picture).convert("RGBA")
        sheet = Image.new("RGBA", picture.size, "white")
        sheet.alpha_composite(picture)
        out = BytesIO()
        plain = sheet.convert("RGB")
        if whole:
            plain.thumbnail(CODE_SIZE, Image.Resampling.LANCZOS)
            plain.save(out, "WEBP", lossless=True)
        else:
            ImageOps.fit(plain, SIZE, Image.Resampling.LANCZOS).save(out, "WEBP", quality=80)
        return out.getvalue()
    except AppError:
        raise
    except Exception as exc:
        # Pillow raises many kinds of errors for broken files
        raise AppError(422, "INVALID_PHOTO", "This file is not a JPG, PNG or WebP picture.") from exc


def save_photo(tenant_id: uuid.UUID, raw: bytes, whole: bool = False) -> str:
    """`whole` keeps every part of the picture and stays sharp, for a code that phones scan."""
    if len(raw) > MAX_UPLOAD_BYTES:
        raise AppError(413, "PHOTO_TOO_LARGE", "The picture is larger than 15 MB.")
    key, _ = store_object(tenant_id, FOLDER, "photo.webp", "image/webp", _draw(raw, whole))
    return key.removeprefix(f"{tenant_id}/{FOLDER}/").removesuffix(".webp")


def _key(tenant_id: uuid.UUID, name: str) -> str:
    if not _NAME.fullmatch(name):
        raise AppError(404, "NOT_FOUND", "Picture not found.")
    return f"{tenant_id}/{FOLDER}/{name}.webp"


def read_photo(tenant_id: uuid.UUID, name: str, older: bool = False) -> bytes:
    """`older`: this company uses the picture, and it may have been saved before the paths named the company."""
    key = _key(tenant_id, name)
    try:
        return read_object_bytes(key)
    except AppError:
        if not older:
            raise
        return read_object_bytes(key.removeprefix(f"{tenant_id}/"))


def delete_photo(tenant_id: uuid.UUID, name: str) -> None:
    delete_object(_key(tenant_id, name))
