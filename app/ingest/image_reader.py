"""Chuẩn hoá ảnh trước khi mã hoá base64 (SRS §10.3).

Nén và thu nhỏ để không đốt token vô ích — ảnh chụp màn hình 4K không giúp mô hình đọc
nhãn tốt hơn ảnh 1600 px, nhưng tốn gấp nhiều lần.
"""

from __future__ import annotations

import base64
from io import BytesIO

from PIL import Image, UnidentifiedImageError

from app.ingest.errors import IngestError
from app.providers.base import ImageBlock

MAX_EDGE = 1600
JPEG_QUALITY = 85


def read_image(content: bytes, filename: str = "") -> ImageBlock:
    try:
        image = Image.open(BytesIO(content))
        image.load()
    except (UnidentifiedImageError, OSError) as exc:
        raise IngestError(
            "Không đọc được ảnh. Chỉ hỗ trợ .png và .jpg.", filename=filename
        ) from exc

    if image.mode not in ("RGB", "L"):
        image = image.convert("RGB")

    if max(image.size) > MAX_EDGE:
        ratio = MAX_EDGE / max(image.size)
        image = image.resize((int(image.width * ratio), int(image.height * ratio)), Image.LANCZOS)

    buffer = BytesIO()
    image.save(buffer, format="JPEG", quality=JPEG_QUALITY, optimize=True)
    return ImageBlock(
        data_b64=base64.b64encode(buffer.getvalue()).decode(),
        mime="image/jpeg",
        name=filename,
    )
