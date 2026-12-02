#!/usr/bin/env python3
import sys
import re
import html
from pathlib import Path

"""
Optimized Docling Markdown polish (in-place):
- Normalize line endings to \n
- Ligature placeholder fixes (e.g., /uniFB01 -> fi) and ≥/≤ symbols
- Replace numeric " e " ranges with " to " (e.g., 2.16 e 8.58 -> 2.16 to 8.58)
- Remove soft hyphen (U+00AD), zero-width space (U+200B); normalize NBSP to space
- Convert form-feed (\f) to blank lines to preserve page breaks without artifacts
- Fix hyphenation across line breaks: "end-\nword" -> "endword"
- Normalize within-line hyphen-space joins: "word- word" -> "word-word"
- Normalize PDF placeholder narrow NBSP tokens '/uni202F' to regular spaces
- Unescape common HTML entities (&amp;, &lt;, &gt;, &quot;, &apos;, numeric refs)
- Conservatively rewrap paragraph hard wraps (preserve code fences, tables, and lists)
- Promote short ALL-CAPS lines to headings (sentence-cased)
- Tidy excessive heading levels (#### -> ###)
- Strip trailing whitespace; collapse excessive blank lines
- Ensure final newline

Usage: python docling_polish.py /path/to/file.md
Writes changes back to the same file.
"""

CODE_FENCE_RE = re.compile(r"^\s*```")
TABLE_LINE_RE = re.compile(r"^\s*\|.*\|\s*$")
LIST_LINE_RE = re.compile(r"^\s*([*-]\s|\d+[\).]\s)")


def read_text(path: Path) -> str:
    txt = path.read_text(encoding="utf-8", errors="replace")
    return txt.replace("\r\n", "\n").replace("\r", "\n")


def write_text(path: Path, txt: str) -> None:
    if not txt.endswith("\n"):
        txt += "\n"
    path.write_text(txt, encoding="utf-8")


def apply_replacements(txt: str) -> str:
    # 1) Ligature placeholders and comparison symbols sometimes leak from PDF
    replacements = {
        "/uniFB00": "ff", "/uniFB01": "fi", "/uniFB02": "fl",
        "/uniFB03": "ffi", "/uniFB04": "ffl",
        "/C21": "≥", "/C20": "≤",
    }
    for k, v in replacements.items():
        txt = txt.replace(k, v)

    # Handle PDF placeholder for narrow NBSP: '/uni202F' -> space
    txt = re.sub(r"/uni202F\s*", " ", txt)

    # 2) Numeric ranges with letter e between them -> " to "
    # Example: 2.16 e 8.58 -> 2.16 to 8.58
    txt = re.sub(r"(?<=\d)\s*e\s*(?=\d)", " to ", txt)

    # 3) Unicode normalization for spaces and soft hyphens
    txt = txt.replace("\u00AD", "")   # soft hyphen
    txt = txt.replace("\u200B", "")   # zero-width space
    txt = txt.replace("\u00A0", " ")  # NBSP -> space

    # 4) Convert form-feed to blank lines (preserve page breaks without artifacts)
    txt = txt.replace("\f", "\n\n")

    # 5) Unescape common HTML entities
    txt = html.unescape(txt)

    return txt


def fix_hyphenation(txt: str) -> str:
    # Join word-\nword -> wordword
    return re.sub(r"(\w)-\n(\w)", r"\1\2", txt)


def fix_hyphen_space_within_line(txt: str) -> str:
    # Normalize word- word -> word-word (avoid inside code fences via later rewrap guards)
    return re.sub(r"(\w)-\s+(\w)", r"\1-\2", txt)


def conservative_rewrap(txt: str) -> str:
    """
    Conservatively join hard-wrapped lines inside paragraphs while avoiding:
    - code fences
    - tables
    - list items
    Produces single blank line between paragraphs.
    """
    lines = txt.split("\n")
    out = []
    buf = []
    in_code = False

    def flush_buf():
        if buf:
            out.append(" ".join(s.strip() for s in buf if s is not None).strip())
            buf.clear()

    for ln in lines:
        if CODE_FENCE_RE.match(ln.strip()):
            flush_buf()
            in_code = not in_code
            out.append(ln)
            continue
        if in_code:
            out.append(ln)
            continue
        if not ln.strip():
            flush_buf()
            out.append("")
            continue
        if TABLE_LINE_RE.match(ln) or LIST_LINE_RE.match(ln) or ln.lstrip().startswith((">", "#")):
            flush_buf()
            out.append(ln)
            continue
        buf.append(ln)

    flush_buf()
    # Collapse 3+ blank lines to 2
    joined = "\n".join(out)
    joined = re.sub(r"\n{3,}", "\n\n", joined)
    return joined


def promote_headings(txt: str) -> str:
    def sentence_case(s: str) -> str:
        s = s.strip()
        return (s[:1].upper() + s[1:].lower()) if s else s

    blocks = txt.split("\n\n")
    promoted = []
    for b in blocks:
        one = b.strip()
        if (one and len(one) <= 80 and "\n" not in one and
            not one.startswith(("#", "|", "```")) and
            re.fullmatch(r"[A-Za-z0-9 ,:/()'’\-]+", one or "") and
            sum(c.isupper() for c in one) >= 0.5 * max(1, sum(c.isalpha() for c in one))):
            promoted.append("# " + sentence_case(one))
        else:
            promoted.append(b)
    txt = "\n\n".join(promoted)

    # Tidy excessive heading levels (#### -> ###)
    txt = re.sub(r"^\s*#{4,}\s*", "### ", txt, flags=re.M)
    return txt


def strip_and_collapse(txt: str) -> str:
    # Strip trailing whitespace on lines
    txt = "\n".join(ln.rstrip() for ln in txt.split("\n"))
    # Collapse 3+ blank lines to 2
    txt = re.sub(r"\n{3,}", "\n\n", txt)
    return txt


def polish_in_place(md_path: Path) -> None:
    txt = read_text(md_path)
    txt = apply_replacements(txt)
    txt = fix_hyphenation(txt)
    txt = fix_hyphen_space_within_line(txt)
    txt = strip_and_collapse(txt)
    txt = conservative_rewrap(txt)
    txt = promote_headings(txt)
    txt = strip_and_collapse(txt)
    write_text(md_path, txt)


def main():
    if len(sys.argv) != 2:
        print("Usage: docling_polish.py /path/to/file.md", file=sys.stderr)
        sys.exit(1)
    md_path = Path(sys.argv[1]).expanduser().resolve()
    if not md_path.exists() or md_path.suffix.lower() != ".md":
        print(f"Not a markdown file: {md_path}", file=sys.stderr)
        sys.exit(2)
    try:
        polish_in_place(md_path)
        print(f"✓ Polished {md_path}")
    except Exception as e:
        print(f"Polish failed: {e}", file=sys.stderr)
        sys.exit(3)


if __name__ == "__main__":
    main()
