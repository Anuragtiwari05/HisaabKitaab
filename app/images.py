# images.py
# Job of this file: check an uploaded (or downloaded) photo and turn it into a
# small WebP picture that is safe to store in the database.
#   1. Only JPEG, PNG and WebP are accepted, at most 5 MB before resizing.
#   2. The file must really be an image (we open it with Pillow, we do not just
#      trust the name or the type the browser said).
#   3. It is turned upright (phone photos), flattened onto white if it has
#      transparency, shrunk to fit inside 600 x 600 pixels and saved as WebP.
# No database and no web code here, so it is easy to test.

import io
from dataclasses import dataclass

from PIL import Image, ImageOps, UnidentifiedImageError

# The biggest file we accept (before it is resized)
MAX_UPLOAD_BYTES = 5 * 1024 * 1024

# The photo is shrunk to fit inside this square (the shape is kept)
MAX_SIDE = 600

# WebP quality 80 gives roughly 20 to 100 KB for a 600 pixel photo
WEBP_QUALITY = 80

# What we accept: the type the browser says, and the format Pillow really finds
ALLOWED_CONTENT_TYPES = ("image/jpeg", "image/png", "image/webp")
ALLOWED_FORMATS = ("JPEG", "PNG", "WEBP")

# A photo with more pixels than this is refused (protects the server's memory)
MAX_PIXELS = 60_000_000
Image.MAX_IMAGE_PIXELS = MAX_PIXELS


class ImageRejected(Exception):
    """
    The photo cannot be used. `code` says why and `status` is the HTTP status
    the website gets: too_large (413), bad_type (415) or corrupt (422).
    """

    def __init__(self, code: str, status: int) -> None:
        """Remembers the reason code and the HTTP status."""
        super().__init__(code)
        self.code = code
        self.status = status


@dataclass
class ProcessedImage:
    """A finished photo: the WebP bytes and the final size in pixels."""

    data: bytes
    width: int
    height: int
    content_type: str = "image/webp"


def validate_upload(content_type: str | None, size: int) -> None:
    """
    Checks what we know BEFORE reading the picture: the type the browser
    claims and the size in bytes. Raises ImageRejected if it is not acceptable.
    """
    if (content_type or "").split(";")[0].strip().lower() not in ALLOWED_CONTENT_TYPES:
        raise ImageRejected("bad_type", 415)
    if size > MAX_UPLOAD_BYTES:
        raise ImageRejected("too_large", 413)
    if size == 0:
        raise ImageRejected("corrupt", 422)


def process_image(data: bytes) -> ProcessedImage:
    """
    Turns the bytes of a JPEG, PNG or WebP into a WebP that fits inside 600 x 600.
    Raises ImageRejected when the bytes are too big, not a real image, or not
    one of the three allowed formats.
    """
    if len(data) > MAX_UPLOAD_BYTES:
        raise ImageRejected("too_large", 413)
    try:
        picture = Image.open(io.BytesIO(data))
        if picture.format not in ALLOWED_FORMATS:
            raise ImageRejected("bad_type", 415)
        picture.load()  # decodes the whole picture now, so a damaged file fails here
    except ImageRejected:
        raise
    except Image.DecompressionBombError:
        raise ImageRejected("too_large", 413)
    except (UnidentifiedImageError, OSError, ValueError, SyntaxError):
        raise ImageRejected("corrupt", 422)

    # Phones store the turning of a photo in a tag: apply it so the photo is upright
    picture = ImageOps.exif_transpose(picture)

    # WebP can keep transparency, but a product tile looks best on white
    if picture.mode in ("RGBA", "LA") or (picture.mode == "P" and "transparency" in picture.info):
        rgba = picture.convert("RGBA")
        flat = Image.new("RGB", rgba.size, (255, 255, 255))
        flat.paste(rgba, mask=rgba.getchannel("A"))
        picture = flat
    else:
        picture = picture.convert("RGB")

    # thumbnail only ever makes a picture smaller and keeps its shape
    picture.thumbnail((MAX_SIDE, MAX_SIDE), Image.Resampling.LANCZOS)

    output = io.BytesIO()
    picture.save(output, format="WEBP", quality=WEBP_QUALITY, method=6)
    return ProcessedImage(data=output.getvalue(), width=picture.width, height=picture.height)
