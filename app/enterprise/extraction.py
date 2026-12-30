"""Bounded plain-text extraction. Never resolve archive paths, links, or formulas."""

import asyncio
import csv
import io
import re
from pathlib import Path
from tempfile import TemporaryDirectory
from xml.etree.ElementTree import ParseError
from zipfile import ZIP_DEFLATED, ZIP_STORED, BadZipFile, ZipFile

from defusedxml.ElementTree import fromstring

from app.rag.extract import LIMIT, extract


def grid(rows):
    try:
        headers = next(rows)
    except StopIteration:
        raise ValueError from None
    if (
        not 1 <= len(headers) <= 32
        or not all(headers)
        or len(set(headers)) != len(headers)
    ):
        raise ValueError
    lines = []
    for n, row in enumerate(rows):
        if n >= 500 or len(row) != len(headers):
            raise ValueError
        lines.append(
            "; ".join(
                f"{key}: {value}" for key, value in zip(headers, row, strict=True)
            )
        )
    if not lines:
        raise ValueError
    return "\n\n".join(lines)


def office(data, suffix):
    with ZipFile(io.BytesIO(data)) as archive:
        entries = archive.infolist()
        if (
            len(entries) > 300
            or len(set(archive.namelist())) != len(entries)
            or sum(item.file_size for item in entries) > 8000000
        ):
            raise ValueError
        if any(
            item.flag_bits & 1
            or item.compress_type not in {ZIP_STORED, ZIP_DEFLATED}
            or item.filename.lower().endswith((".bin", ".exe"))
            for item in entries
        ):
            raise ValueError

        def xml(name):
            if archive.getinfo(name).file_size > 1500000:
                raise ValueError
            return fromstring(archive.read(name), forbid_dtd=True)

        if suffix == ".docx":
            doc = xml("word/document.xml")
            return [
                "\n\n".join(
                    "".join(t.text or "" for t in p.iterfind(".//{*}t"))
                    for p in doc.iterfind(".//{*}p")
                )
            ]
        names = sorted(
            name
            for name in archive.namelist()
            if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", name)
        )
        if not 1 <= len(names) <= 12:
            raise ValueError
        shared = []
        if "xl/sharedStrings.xml" in archive.namelist():
            shared = ["".join(si.itertext()) for si in xml("xl/sharedStrings.xml")]

        def rows(sheet):
            for n, row in enumerate(sheet.iterfind(".//{*}row"), 1):
                cells = []
                for i, cell in enumerate(row.iterfind("{*}c")):
                    if (
                        i >= 26
                        or cell.get("r") != f"{chr(65 + i)}{n}"
                        or cell.find("{*}f") is not None
                    ):
                        raise ValueError
                    value = cell.findtext("{*}v")
                    kind = cell.get("t", "n")
                    if kind == "inlineStr":
                        value = "".join(t.text or "" for t in cell.iterfind(".//{*}t"))
                    elif kind == "s" and value and value.isdecimal():
                        value = shared[int(value)]
                    elif kind not in {"str", "n"}:
                        raise ValueError
                    if value is None:
                        raise ValueError
                    cells.append(value)
                yield cells

        return [grid(rows(xml(name))) for name in names]


def read_upload(file):
    suffix = Path(file.filename or "").suffix.lower()
    data = file.file.read(LIMIT + 1)
    if not 0 < len(data) <= LIMIT:
        raise ValueError
    try:
        if suffix == ".csv":
            if len(data) > 100000:
                raise ValueError
            return "csv", [
                grid(csv.reader(io.StringIO(data.decode("utf-8-sig")), strict=True))
            ]
        if suffix in {".docx", ".xlsx"}:
            return suffix[1:], office(data, suffix)
        if suffix not in {".txt", ".md", ".png", ".jpg", ".jpeg", ".pdf"}:
            raise ValueError
        with TemporaryDirectory() as folder:
            path = Path(folder) / ("upload" + suffix)
            path.write_bytes(data)
            return asyncio.run(extract(path, None))
    except (
        ParseError,
        KeyError,
        IndexError,
        BadZipFile,
        csv.Error,
        RuntimeError,
        NotImplementedError,
    ) as exc:
        raise ValueError from exc
