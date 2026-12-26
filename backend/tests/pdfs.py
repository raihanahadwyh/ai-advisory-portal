"""Builds small PDFs, so tests do not need the copyrighted documents."""

import io

import pypdfium2 as pdfium
import pypdfium2.raw as raw
from PIL import Image, ImageDraw, ImageFont


def _text_page(pdf, lines):
    page = pdf.new_page(595, 842)
    font = raw.FPDFText_LoadStandardFont(pdf, b"Helvetica")
    for number, line in enumerate(lines):
        obj = raw.FPDFPageObj_CreateTextObj(pdf, font, 12.0)
        encoded = (line + "\0").encode("utf-16-le")
        buffer = (raw.c_ushort * (len(encoded) // 2)).from_buffer_copy(encoded)
        raw.FPDFText_SetText(obj, buffer)
        raw.FPDFPageObj_Transform(obj, 1, 0, 0, 1, 50, 780 - number * 20)
        raw.FPDFPage_InsertObject(page, obj)
    page.gen_content()


def _image_page(pdf, line):
    image = Image.new("RGB", (1240, 1754), "white")
    ImageDraw.Draw(image).text((100, 200), line, fill="black", font=ImageFont.load_default(60))
    buffer = io.BytesIO()
    image.save(buffer, "JPEG", quality=90)
    buffer.seek(0)
    picture = pdfium.PdfImage.new(pdf)
    picture.load_jpeg(buffer, inline=True)
    picture.set_matrix(pdfium.PdfMatrix().scale(595, 842))
    page = pdf.new_page(595, 842)
    page.insert_obj(picture)
    page.gen_content()


def make_pdf(*pages) -> bytes:
    """Each page is a list of text lines, ("image", text) or None for a blank page."""
    pdf = pdfium.PdfDocument.new()
    for page in pages:
        if page is None:
            pdf.new_page(595, 842)
        elif isinstance(page, tuple):
            _image_page(pdf, page[1])
        else:
            _text_page(pdf, page)
    buffer = io.BytesIO()
    pdf.save(buffer)
    return buffer.getvalue()


BODY = "Agencies must assess the risk of every AI system before it is used by the public. " * 2
