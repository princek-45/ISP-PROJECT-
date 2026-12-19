"""Read every file in a case folder, whatever its format, into {document name: [text of each page]}.

Standard library plus pypdf. Formats: pdf, docx, xlsx, html, and plain text (txt md csv tsv json xml log).
Photos and scanned PDFs go through OCR (ocr.ps1, Windows' built-in engine: offline, Windows only).
A file it cannot read (no OCR, unknown format, corrupt) is returned in `unreadable` with the reason.
It is never guessed at, so a critical field that lives only in such a file stays UNKNOWN. OCR text can
contain mistakes: a Fact is high confidence only if its quote is word for word in the OCR text, so a
misread amount or date fails that check and is flagged, never corrected by guesswork.
shortcut: docx pages split only on explicit page breaks, xlsx is one page per sheet, other text is one page. Upgrade when a quote must cite a printed page of a Word file.
"""
import json
import re
import subprocess
import sys
import zipfile
from html.parser import HTMLParser
from pathlib import Path
from xml.etree import ElementTree as ET

from pypdf import PdfReader

TEXT = {".txt", ".md", ".csv", ".tsv", ".json", ".xml", ".log"}
IMAGES = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".gif", ".webp"}
SKIP = {"fact_sheet.json", "answer_key.json"}  # our own output, and the test cases' answers (never evidence)
OCR_SCRIPT = Path(__file__).resolve().parent / "ocr.ps1"
W = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
S = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"


class _Strip(HTMLParser):
    def __init__(self):
        super().__init__()
        self.parts, self.skip = [], 0

    def handle_starttag(self, tag, attrs):
        self.skip += tag in ("script", "style")
        if tag in ("br", "p", "div", "tr", "li", "h1", "h2", "h3", "h4", "table"):
            self.parts.append("\n")

    def handle_endtag(self, tag):
        self.skip -= tag in ("script", "style")

    def handle_data(self, data):
        if not self.skip:
            self.parts.append(data)


def _html(path):
    p = _Strip()
    p.feed(path.read_text(encoding="utf-8", errors="replace"))
    return [re.sub(r"\n\s*\n+", "\n", "".join(p.parts)).strip()]


def _docx(path):
    with zipfile.ZipFile(path) as z:
        root = ET.fromstring(z.read("word/document.xml"))
    pages, lines = [], []
    for para in root.iter(W + "p"):
        text = []
        for el in para.iter():
            if el.tag == W + "t":
                text.append(el.text or "")
            elif el.tag == W + "tab":
                text.append("\t")
            elif el.tag == W + "br" and el.get(W + "type") == "page":
                lines.append("".join(text))
                pages.append("\n".join(lines))
                text, lines = [], []
        lines.append("".join(text))
    pages.append("\n".join(lines))
    return pages


def _xlsx(path):
    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        shared = []
        if "xl/sharedStrings.xml" in names:
            shared = ["".join(t.text or "" for t in si.iter(S + "t"))
                      for si in ET.fromstring(z.read("xl/sharedStrings.xml")).iter(S + "si")]
        sheets = sorted((n for n in names if re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)),
                        key=lambda n: int(re.findall(r"\d+", n)[0]))
        pages = []
        for n in sheets:
            rows = []
            for row in ET.fromstring(z.read(n)).iter(S + "row"):
                cells = []
                for c in row.iter(S + "c"):
                    v = c.find(S + "v")
                    if c.get("t") == "s" and v is not None:
                        cells.append(shared[int(v.text)])
                    elif c.get("t") == "inlineStr":
                        cells.append("".join(t.text or "" for t in c.iter(S + "t")))
                    elif v is not None:
                        cells.append(v.text or "")
                rows.append("\t".join(cells))
            pages.append("\n".join(rows))
    return pages


def _ocr(path):
    if sys.platform != "win32":
        raise ValueError("OCR here uses Windows' built-in engine and this is not Windows")
    done = subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", "-File", str(OCR_SCRIPT), "-Path", str(path)],
                          capture_output=True, text=True, encoding="utf-8", timeout=600)
    if done.returncode:
        raise ValueError("OCR failed: " + (done.stderr.strip().splitlines() or ["unknown error"])[0][:200])
    pages = json.loads(done.stdout)
    if not any(p.strip() for p in pages):
        raise ValueError("OCR found no text")
    return pages


def _pdf(path):
    """(pages, was_ocr): the text layer if there is one, else OCR of the rendered pages."""
    pages = [pg.extract_text() or "" for pg in PdfReader(path).pages]
    return (pages, False) if any(p.strip() for p in pages) else (_ocr(path), True)


def read_any(folder):
    """(pages, unreadable, ocr): pages = {file name: [page texts]}, unreadable = {file name: reason},
    ocr = the names of files whose text came from OCR."""
    pages, unreadable, ocr = {}, {}, set()
    for p in sorted(Path(folder).iterdir()):
        ext = p.suffix.lower()
        if not p.is_file() or p.name in SKIP or p.name.startswith(("~$", ".")):
            continue
        try:
            if ext == ".pdf":
                pages[p.name], was_ocr = _pdf(p)
                if was_ocr:
                    ocr.add(p.name)
            elif ext == ".docx":
                pages[p.name] = _docx(p)
            elif ext == ".xlsx":
                pages[p.name] = _xlsx(p)
            elif ext in (".html", ".htm"):
                pages[p.name] = _html(p)
            elif ext in TEXT:
                pages[p.name] = [p.read_text(encoding="utf-8", errors="replace")]
            elif ext in IMAGES:
                pages[p.name] = _ocr(p)
                ocr.add(p.name)
            else:
                unreadable[p.name] = f"format {ext or '(none)'} is not supported"
        except Exception as e:  # a corrupt or locked file must not stop the other files
            unreadable[p.name] = f"could not be read: {e}"
    return pages, unreadable, ocr
