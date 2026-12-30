"""Child process. Launched with isolated imports and a stripped environment."""

import io
import json
import subprocess
import sys
import time


def scan_page(data, number, deadline):
    def run(command, payload):
        return subprocess.run(
            command,
            input=payload,
            timeout=max(0.01, deadline - time.monotonic()),
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            check=True,
        ).stdout

    page = str(number)
    png = run(
        [
            "pdftoppm",
            "-f",
            page,
            "-l",
            page,
            "-singlefile",
            "-scale-to",
            "1800",
            "-png",
            "-",
        ],
        data,
    )
    return run(["tesseract", "stdin", "stdout", "-l", "eng", "--psm", "6"], png).decode(
        "utf8"
    )


def main():
    if sys.platform.startswith("linux"):
        import resource

        resource.setrlimit(resource.RLIMIT_AS, (512 * 1024**2,) * 2)
        resource.setrlimit(resource.RLIMIT_CPU, (10, 10))
    from pypdf import PdfReader

    deadline = time.monotonic() + 15
    data = sys.stdin.buffer.read(4 * 1024**2)
    pdf = PdfReader(io.BytesIO(data), strict=True)
    if pdf.is_encrypted or not 1 <= len(pdf.pages) <= 30:
        raise ValueError("Invalid PDF")
    pages = []
    scans = 0
    for number, page in enumerate(pdf.pages, 1):
        text = page.extract_text()
        if not text.strip():
            scans += 1
            if scans > 3:
                raise ValueError("Too many scanned pages")
            text = scan_page(data, number, deadline)
        pages.append(text)
        if sum(map(len, pages)) > 60000:
            raise ValueError("PDF too long")
    print(json.dumps(pages))


if __name__ == "__main__":
    main()
