"""Smoke-test the image-only PDF fallback using a synthetic repository JPEG."""

from io import BytesIO
from pathlib import Path

from pypdf import PdfWriter
from pypdf.generic import (
    DecodedStreamObject,
    DictionaryObject,
    NameObject,
    NumberObject,
)

from app.rag.extract import image_size, pdf_pages


def scan(data):
    width, height = image_size(data)
    writer = PdfWriter()
    page = writer.add_blank_page(width=width, height=height)
    picture = DecodedStreamObject()
    picture.set_data(data)
    for key, value in {
        "Type": "XObject",
        "Subtype": "Image",
        "ColorSpace": "DeviceRGB",
        "Filter": "DCTDecode",
    }.items():
        picture[NameObject("/" + key)] = NameObject("/" + value)
    for key, n in {"Width": width, "Height": height, "BitsPerComponent": 8}.items():
        picture[NameObject("/" + key)] = NumberObject(n)
    page[NameObject("/Resources")] = DictionaryObject(
        {
            NameObject("/XObject"): DictionaryObject(
                {NameObject("/Im"): writer._add_object(picture)}
            )
        }
    )
    stream = DecodedStreamObject()
    stream.set_data(f"q {width} 0 0 {height} 0 0 cm /Im Do Q".encode())
    page.replace_contents(stream)
    buf = BytesIO()
    writer.write(buf)
    return buf.getvalue()


if __name__ == "__main__":
    pages = pdf_pages(scan(Path("samples/rag/delivery.jpg").read_bytes()))
    if len(pages) != 1 or "Gate 7" not in pages[0]:
        raise SystemExit("Scan recognition failed")
    print("Image-only PDF: synthetic field verified")
