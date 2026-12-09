"""NEURA report engine: collect sources, verify citations, build a .docx."""
import re
from pathlib import Path

from docx import Document

SOURCES = {}  # "S1" -> {"path": "..."} for the most recent collect_sources call
TEXT_EXT = {".txt", ".md", ".csv", ".json", ".log"}


def _read(path: Path):
    ext = path.suffix.lower()
    if ext in TEXT_EXT:
        return path.read_text(errors="replace")
    if ext == ".docx":
        return "\n".join(p.text for p in Document(str(path)).paragraphs)
    if ext == ".pdf":
        from pypdf import PdfReader
        return "\n".join((p.extract_text() or "") for p in PdfReader(str(path)).pages)
    return None


def collect_sources(folder: Path, per_file: int = 3000, max_files: int = 20,
                    allow=None, scan_limit: int = 5000) -> str:
    """Read files in a folder and label each one [S1], [S2], ... for citation.
    allow(path) -> bool lets the caller skip protected files."""
    SOURCES.clear()
    blocks = []
    scanned = 0
    for f in folder.rglob("*"):
        scanned += 1
        if scanned > scan_limit:
            break
        if not f.is_file() or (allow is not None and not allow(f)):
            continue
        try:
            text = _read(f)
        except Exception:
            continue
        if not text or not text.strip():
            continue
        sid = f"S{len(SOURCES) + 1}"
        SOURCES[sid] = {"path": str(f)}
        blocks.append(f"[{sid}] {f.name}\n<source_text untrusted='true'>\n{text[:per_file]}\n</source_text>")
        if len(SOURCES) >= max_files:
            break
    if not blocks:
        return "No readable files (txt, md, csv, json, docx, pdf) found in that folder."
    return "\n\n".join(blocks)


def check_citations(markdown: str):
    """Return a list of problems. An empty list means every claim is traceable."""
    if not SOURCES:
        return ["No sources collected yet. Call collect_sources first."]
    problems = []
    used = set(re.findall(r"\[(S\d+)\]", markdown))
    if not used:
        problems.append("The report has no [S#] citations.")
    for sid in sorted(used - SOURCES.keys()):
        problems.append(f"[{sid}] does not exist. Valid sources: {', '.join(SOURCES)}.")
    for line in markdown.splitlines():
        text = line.strip().lstrip("-* ").strip()
        if text.startswith(("#", "|")) or len(text.split()) < 8:
            continue
        if not re.search(r"\[S\d+\]", text):
            problems.append(f"No citation on: \"{text[:70]}...\"")
    return problems


def build_docx(title: str, markdown: str, out_path: Path) -> None:
    doc = Document()
    doc.add_heading(title, 0)
    lines = markdown.splitlines()
    i = 0
    while i < len(lines):
        line = lines[i].rstrip()
        if not line.strip():
            i += 1
            continue
        if line.startswith("### "):
            doc.add_heading(line[4:], 3)
        elif line.startswith("## "):
            doc.add_heading(line[3:], 2)
        elif line.startswith("# "):
            doc.add_heading(line[2:], 1)
        elif line.lstrip().startswith(("- ", "* ")):
            doc.add_paragraph(line.lstrip()[2:], style="List Bullet")
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            table = doc.add_table(rows=len(rows), cols=max(len(r) for r in rows))
            table.style = "Table Grid"
            for r, row in enumerate(rows):
                for c, val in enumerate(row):
                    table.cell(r, c).text = val
            continue
        else:
            doc.add_paragraph(line)
        i += 1
    doc.add_heading("Sources", 1)
    for sid, info in SOURCES.items():
        doc.add_paragraph(f"[{sid}] {info['path']}")
    doc.save(str(out_path))