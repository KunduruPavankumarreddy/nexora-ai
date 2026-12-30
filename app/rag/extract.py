"""CLI-only import of operator-selected files. No URLs or path input from the API."""
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
import sys
import unicodedata

from app.config.settings import settings
from app.core.policy import RestrictedTool
from app.core.safety import enforce

LIMIT = 4*1024*1024
SENSITIVE = re.compile(
    r"-----BEGIN [A-Z ]*PRIVATE KEY-----|(?:password|api[_ -]?key|secret|access[_ -]?token)\s*[:=]\s*\S+"
    r"|\bBearer\s+\S+|\bsk-[\w-]{16,}", re.I)


def screen(text):
    value = unicodedata.normalize("NFKC", text)
    if any(unicodedata.category(c) in {"Cf","Cs","Cc"} and c not in "\t\r\n\f" for c in value):
        raise RestrictedTool("Unsupported control character")
    enforce(value)
    flat = " ".join(value.split())
    enforce(flat)
    if SENSITIVE.search(flat):
        raise RestrictedTool("Sensitive content")
    for secret in [settings.API_KEY.get_secret_value(), settings.GROQ_API_KEY,
                   settings.GEMINI_API_KEY, settings.TAVILY_API_KEY]:
        if secret and len(secret)>=8 and secret in value:
            raise RestrictedTool("Protected value")


def child(command, data):
    env = {k:os.environ[k] for k in ("PATH","SystemRoot","TEMP","TMP","LANG","WINDIR") if k in os.environ}
    env["OMP_THREAD_LIMIT"]="1"
    try:
        return subprocess.run(command, input=data, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                              timeout=18, env=env, check=True).stdout
    except (OSError, subprocess.SubprocessError):
        raise ValueError("Parser failed or timed out") from None


def image_size(data):
    if data.startswith(b"\x89PNG\r\n\x1a\n") and data[12:16] == b"IHDR":
        return int.from_bytes(data[16:20]), int.from_bytes(data[20:24])
    if data.startswith(b"\xff\xd8"):
        pos=2
        while pos+9 < len(data) and data[pos] == 255:
            code=data[pos+1]
            size=int.from_bytes(data[pos+2:pos+4])
            if size < 2 or pos+2+size > len(data):
                break
            if code in (192,193,194):
                return int.from_bytes(data[pos+7:pos+9]),int.from_bytes(data[pos+5:pos+7])
            pos+=size+2
    raise ValueError("Expected PNG or JPEG")


def pdf_pages(data):
    if not data.startswith(b"%PDF-") or len(data)>LIMIT:
        raise ValueError("Expected a PDF up to 4 MiB")
    pages=json.loads(child([sys.executable,"-I",str(Path(__file__).with_name("pdf_worker.py"))],data))
    if not all(x.strip() for x in pages):
        raise ValueError("Empty or scanned PDF page. Export it as a PNG for OCR.")
    return pages


async def extract(path, provider, vision=False):
    if path.is_symlink() or not path.is_file() or path.stat().st_size > LIMIT:
        raise ValueError("Choose a regular file up to 4 MiB")
    with path.open("rb") as f:
        data=f.read(LIMIT+1)
    if not 0 < len(data) <= LIMIT:
        raise ValueError("Invalid file size")
    ext=path.suffix.lower()
    if vision and ext not in {".png",".jpg",".jpeg"}:
        raise ValueError("Vision requires PNG or JPEG")
    if ext in {".txt",".md"}:
        return "text",[data.decode("utf-8-sig")]
    if ext == ".pdf" and data.startswith(b"%PDF-"):
        return "pdf",pdf_pages(data)
    if ext not in {".png",".jpg",".jpeg"}:
        raise ValueError("Supported files: TXT, MD, text PDF, PNG, JPEG")
    w,h=image_size(data)
    if not (0<w<=8192 and 0<h<=8192 and w*h<=12000000):
        raise ValueError("Image exceeds size limit")
    if vision:
        return "reviewed-vision",[await provider.describe(data)]
    exe=shutil.which("tesseract")
    if not exe and sys.platform=="win32":
        installed=Path(os.environ.get("ProgramFiles","C:/Program Files"))/"Tesseract-OCR/tesseract.exe"
        exe=str(installed) if installed.exists() else None
    if not exe:
        raise ValueError("Install Tesseract OCR or use --vision with local Gemma 3")
    return "ocr",[child([exe,"stdin","stdout","-l","eng","--psm","6"],data).decode("utf8")]


def passages(pages):
    if sum(map(len,pages)) > 60000:
        raise ValueError("Extracted text exceeds 60,000 characters")
    screen("\n".join(pages))
    result=[]
    for page,text in enumerate(pages,1):
        # Keep whole evidence units. Do not silently truncate or join different pages.
        for block in re.split(r"\n\s*\n",text):
            block=" ".join(block.split())
            if not block:
                continue
            units=[block] if len(block)<=380 else re.split(r"(?<=[.!?])\s+",block)
            for unit in units:
                if len(unit)>420:
                    raise ValueError("Split long statements into shorter sentences")
                screen(unit)
                result.append((page,unit))
    if not 1<=len(result)<=180:
        raise ValueError("Expected 1 to 180 passages")
    return result
