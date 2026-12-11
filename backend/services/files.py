import io
import secrets
import warnings

from PIL import Image, ImageOps, UnidentifiedImageError

from ..config import DATA, MAX_DOCUMENT, MAX_IMAGE
from ..security.auth import fail

def upload_image(file, folder="donations"):
    data = file.file.read(MAX_IMAGE + 1)
    if len(data) > MAX_IMAGE:
        fail(413, "Images must be 5 MB or smaller.")
    try:
        with warnings.catch_warnings():
            warnings.simplefilter("error", Image.DecompressionBombWarning)
            with Image.open(io.BytesIO(data), formats=["JPEG", "PNG", "WEBP"]) as image:
                if image.width * image.height > 25_000_000:
                    fail(422, "Image dimensions exceed the 25 megapixel limit.")
                clean = ImageOps.exif_transpose(image).convert("RGB")
                clean.thumbnail((1600, 1600))
                encoded = io.BytesIO()
                clean.save(encoded, "JPEG", quality=85, optimize=True)
    except (UnidentifiedImageError, OSError, ValueError, Image.DecompressionBombError, Image.DecompressionBombWarning):
        fail(422, "Upload a valid JPEG, PNG or WebP image.")
    name = secrets.token_hex(24) + ".jpg"
    (DATA / folder / name).write_bytes(encoded.getvalue())
    return name, "image/jpeg"

def upload_document(file):
    if file.content_type in {"image/jpeg", "image/png", "image/webp"}:
        return upload_image(file, "verification")
    data = file.file.read(MAX_DOCUMENT + 1)
    if len(data) > MAX_DOCUMENT:
        fail(413, "Documents must be 8 MB or smaller.")
    if not data.startswith(b"%PDF-") or b"%%EOF" not in data[-2048:]:
        fail(422, "Upload a valid PDF or supported image.")
    name = secrets.token_hex(24) + ".pdf"
    (DATA / "verification" / name).write_bytes(data)
    return name, "application/pdf"
