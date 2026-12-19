"""Validate the browser's canvas JPEGs without decoding full-size pixel buffers."""
import base64
import hashlib
import re

PHOTO_HASH = r"[0-9a-f]{64}"
PREFIX = "data:image/jpeg;base64,"
MAX_ENCODED = 384 * 1024 // 3 * 4
NEXT_MARKER = re.compile(rb"\xff[^\x00\xd0-\xd7]")  # skip escaped bytes and restart markers


def valid_jpeg(data):
    if not data.startswith(b"\xff\xd8") or not data.endswith(b"\xff\xd9"):
        return False
    i = 2
    frame = scan = False
    while i < len(data) - 2:
        if data[i] != 0xff or i + 4 > len(data):
            return False
        marker = data[i+1]
        size = int.from_bytes(data[i+2:i+4], "big")
        end = i + 2 + size
        if size < 2 or end > len(data) - 2:
            return False
        if marker in (0xc0, 0xc2):  # baseline / progressive
            if frame or size < 11 or data[i+4] != 8 or size != 8 + 3 * data[i+9]:
                return False
            height = int.from_bytes(data[i+5:i+7], "big")
            width = int.from_bytes(data[i+7:i+9], "big")
            if not (1 <= width <= 1280 and 1 <= height <= 1280):
                return False
            frame = True
        elif marker == 0xda:
            if not frame or size < 8 or size != 6 + 2 * data[i+4]:
                return False
            match = NEXT_MARKER.search(data, end)
            if not match or match.start() == end:
                return False
            end = match.start()
            scan = True
        elif marker not in (0xdb, 0xc4, 0xdd, 0xe0, 0xe2, 0xee):
            return False
        i = end
    return scan


def photo_id(value, uploads):
    """Collect new JPEGs separately so shop JSON and chat replies only carry IDs."""
    if isinstance(value, str) and re.fullmatch(PHOTO_HASH, value):
        return value
    if uploads is None or not isinstance(value, str) or not value.startswith(PREFIX):
        raise ValueError("商品图片格式不支持，请重新选择。")
    if len(value) > len(PREFIX) + MAX_ENCODED:
        raise ValueError("处理后的商品图片不能超过 384 KB。")
    try:
        data = base64.b64decode(value[len(PREFIX):], validate=True)
    except ValueError:
        raise ValueError("商品图片数据有误，请重新选择。") from None
    if not valid_jpeg(data):
        raise ValueError("请使用有效的商品图片，处理后长边不能超过 1280 像素。")
    digest = hashlib.sha256(data).hexdigest()
    uploads[digest] = data
    return digest
