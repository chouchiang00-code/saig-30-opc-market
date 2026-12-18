"""Offline PNG decoding used only by the browser verification script."""
import io
import sys
import zxingcpp
from PIL import Image

image=Image.open(io.BytesIO(sys.stdin.buffer.read()))
result=zxingcpp.read_barcode(image)
if not result or result.format != zxingcpp.BarcodeFormat.QRCode:
    raise SystemExit("未能解出二维码")
print(result.text)

