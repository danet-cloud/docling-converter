#!/usr/bin/env python3
import sys
import os
import pathlib
import subprocess
import shutil
import tempfile
import json
from contextlib import redirect_stderr


# Prefer running inside a bundled virtualenv (keeps docling and heavy deps isolated)
def _preferred_python() -> pathlib.Path | None:
    tools_dir = pathlib.Path(__file__).expanduser().resolve().parent
    for name in (".venv", ".venv-docling"):
        cand = tools_dir / name / "bin" / "python"
        if cand.exists():
            return cand
    return None


def _reexec_if_needed():
    preferred = _preferred_python()
    if not preferred:
        return
    current = pathlib.Path(sys.executable).resolve()
    if current == preferred.resolve():
        return
    if os.environ.get("PDF2MD_BOOTSTRAPPED") == "1":
        return
    env = os.environ.copy()
    env["PDF2MD_BOOTSTRAPPED"] = "1"
    os.execvpe(str(preferred), [str(preferred), __file__, *sys.argv[1:]], env)


_reexec_if_needed()

# PDF -> (OCR via ocrmypdf) -> Docling Markdown next to source
# Fallbacks: retry Docling with/without OCR options handled by pipeline; then pdftotext -layout on OCR'd PDF
# Last resort: raster OCR (pdftoppm -> tesseract) to extract text from each page
# If docling_polish.py exists in ~/Documents/DocTools, run it on the output


def notify(msg: str):
    try:
        subprocess.run(['osascript', '-e', f'display notification {json.dumps(msg, ensure_ascii=False)} with title "Docling"'], check=False,
                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    except Exception:
        pass


def run_pdftotext_to_string(pdf_path: pathlib.Path) -> str:
    try:
        return subprocess.check_output(['pdftotext', '-layout', str(pdf_path), '-'], text=True,
                                       encoding='utf-8', errors='replace', stderr=subprocess.DEVNULL)
    except Exception:
        return ''


def run_pdftotext_fallback(pdf_path: pathlib.Path, out_md: pathlib.Path) -> str:
    text = run_pdftotext_to_string(pdf_path)
    if text.strip():
        out_md.write_text(text, encoding='utf-8')
    return text


def get_pdf_pages(pdf_path: pathlib.Path) -> int:
    try:
        out = subprocess.check_output(['pdfinfo', str(pdf_path)], text=True, stderr=subprocess.DEVNULL)
        for line in out.splitlines():
            if line.lower().startswith('pages:'):
                parts = line.split(':', 1)
                if len(parts) == 2:
                    return int(parts[1].strip())
    except Exception:
        pass
    return 0


def ocr_pdf(input_pdf: pathlib.Path, work_dir: pathlib.Path) -> pathlib.Path:
    ocr_out = work_dir / 'ocr.pdf'

    def _ocr(args) -> bool:
        subprocess.run(args, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        # Check that OCR produced some text; this does not establish completeness.
        txt = run_pdftotext_to_string(ocr_out)
        return bool(txt.strip())

    # First pass: respect existing text layers
    try:
        notify("OCR pass 1…")
        ok = _ocr([
            'ocrmypdf', '--skip-text', '--language', 'eng', '--output-type', 'pdf', '--optimize', '0',
            '--rotate-pages', '--deskew', str(input_pdf), str(ocr_out)
        ])
        if not ok:
            notify("OCR pass 2 (force)…")
            # Second pass: force OCR (handles image-only or malformed text layers)
            ok = _ocr([
                'ocrmypdf', '--force-ocr', '--language', 'eng', '--output-type', 'pdf', '--optimize', '0',
                '--rotate-pages', '--deskew', str(input_pdf), str(ocr_out)
            ])
        if not ok:
            # If still no meaningful text, fall back to original input
            try:
                if ocr_out.exists():
                    ocr_out.unlink()
            except Exception:
                pass
        return ocr_out if ok else input_pdf
    except Exception:
        print('Pre-OCR failed; trying Docling on the original PDF.', file=sys.stderr)
        try:
            if ocr_out.exists():
                ocr_out.unlink()
        except Exception:
            pass
        return input_pdf


def raster_ocr_to_text(pdf_path: pathlib.Path, pages: int, lang: str = 'eng') -> str:
    # Render each page to PNG and OCR with tesseract; join into one text
    text_chunks = []
    with tempfile.TemporaryDirectory(prefix='raster_ocr_') as tmpdir:
        prefix = pathlib.Path(tmpdir) / 'page'
        try:
            # 300 DPI for decent accuracy
            subprocess.run(['pdftoppm', '-r', '300', '-png', str(pdf_path), str(prefix)], check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        except Exception:
            return ''
        images = sorted(pathlib.Path(tmpdir).glob('page-*.png'), key=lambda p: int(p.stem.rsplit('-', 1)[1]))
        total = len(images) or pages
        for idx, img in enumerate(images, 1):
            try:
                ocr = subprocess.check_output(['tesseract', str(img), 'stdout', '-l', lang, '--psm', '6'], text=True, stderr=subprocess.DEVNULL)
            except Exception:
                ocr = ''
            text_chunks.append(ocr.strip())
            # Notify every 10 pages
            if idx % 10 == 0 or idx == total:
                notify(f"Raster OCR {idx}/{total}…")
    return '\n\n'.join([t for t in text_chunks if t])


def too_short_for_pages(text: str, pages: int) -> bool:
    # Heuristic: if many pages but very few lines/characters, deem it too short
    if pages <= 2:
        return False
    lines = [ln for ln in text.splitlines() if ln.strip()]
    # Expect at least ~5 non-empty lines per page; and >= 50 chars per page on average
    return (len(lines) < pages * 5) or (len(text.strip()) < pages * 50)


def convert(work_dir: pathlib.Path):
    if len(sys.argv) < 2:
        print("Usage: pdf2md_docling.py /path/to/file.pdf", file=sys.stderr)
        sys.exit(1)

    pdf_path = pathlib.Path(sys.argv[1]).expanduser().resolve()
    if not pdf_path.exists() or pdf_path.suffix.lower() != ".pdf":
        print(f"Input is not a PDF: {pdf_path}", file=sys.stderr)
        sys.exit(2)

    out_md = pdf_path.with_suffix(".md")
    if out_md.exists():
        raise FileExistsError(f'Output already exists: {out_md}. Rename or move it before converting again.')
    notify(f"Starting: {pdf_path.name}")

    # Pre-OCR to ensure an accessible text layer for scanned/image-only PDFs
    ocr_input = ocr_pdf(pdf_path, work_dir)
    pages = get_pdf_pages(ocr_input)

    try:
        from docling.document_converter import DocumentConverter, PdfFormatOption
        from docling.datamodel.base_models import InputFormat
        try:
            from docling.datamodel.pipeline_options import PdfPipelineOptions  # newer API
            have_opts = True
        except Exception:
            PdfPipelineOptions = None
            have_opts = False
    except Exception as e:
        print(f"Docling import error: {e}", file=sys.stderr)
        # Last-resort fallback straight away on OCR'd input
        notify("Docling unavailable; using text fallback…")
        text = run_pdftotext_fallback(ocr_input, out_md)
        if not text.strip() or too_short_for_pages(text, pages):
            notify("Raster OCR…")
            rocr = raster_ocr_to_text(ocr_input, pages)
            if rocr.strip():
                out_md.write_text(rocr, encoding='utf-8')
                print(f"✓ Wrote {out_md} (raster OCR fallback)")
        else:
            print(f"✓ Wrote {out_md} (pdftotext fallback)")
        notify("Done")
        if not out_md.exists() or not out_md.read_text(encoding='utf-8').strip():
            raise RuntimeError('No text could be extracted from this PDF')
        return

    def make_converter(enable_ocr: bool | None):
        if have_opts and PdfPipelineOptions is not None:
            try:
                opts = PdfPipelineOptions()
                if enable_ocr is not None and hasattr(opts, 'do_ocr'):
                    try:
                        opts.do_ocr = enable_ocr
                    except Exception:
                        pass
                if enable_ocr and hasattr(opts, 'ocr_languages'):
                    try:
                        opts.ocr_languages = ["eng"]
                    except Exception:
                        pass
                try:
                    if hasattr(opts, 'cleaner_config') and hasattr(opts.cleaner_config, 'enable'):
                        opts.cleaner_config.enable = True
                except Exception:
                    pass
                return DocumentConverter(format_options={InputFormat.PDF: PdfFormatOption(pipeline_options=opts)})
            except Exception:
                return DocumentConverter()
        return DocumentConverter()

    # Try Docling on the OCR'd input; then fallback to pdftotext/raster OCR if both OCR on/off attempts fail or are truncated
    tried_messages = []
    docling_md = None
    for attempt in (True, False):  # True => request OCR in pipeline, False => disable
        try:
            notify(f"Docling convert ({'OCR on' if attempt else 'OCR off'})…")
            converter = make_converter(enable_ocr=attempt)
            # Suppress Docling's verbose error output
            with open(os.devnull, 'w') as quiet_stderr, redirect_stderr(quiet_stderr):
                result = converter.convert(str(ocr_input))
            doc = getattr(result, "document", None) or result
            if hasattr(doc, "export_to_markdown"):
                md = doc.export_to_markdown()
            elif hasattr(doc, "to_markdown"):
                md = doc.to_markdown()
            else:
                raise RuntimeError("Docling result has no markdown export method")
            if not md.strip():
                raise RuntimeError('Docling returned no text')
            docling_md = md
            break
        except Exception as e:
            tried_messages.append(f"Docling conversion failed (PDF may have malformed structure)")

    if docling_md is None:
        # Docling failed, use text fallback silently
        notify("Text fallback…")
        text = run_pdftotext_fallback(ocr_input, out_md)
        if not text.strip() or too_short_for_pages(text, pages):
            notify("Raster OCR…")
            rocr = raster_ocr_to_text(ocr_input, pages)
            if rocr.strip():
                out_md.write_text(rocr, encoding='utf-8')
                print(f"✓ Wrote {out_md} (raster OCR fallback)")
            else:
                print("Raster OCR fallback produced little text; source may be low-resolution or degraded.", file=sys.stderr)
        else:
            print(f"✓ Wrote {out_md} (pdftotext fallback)")
    else:
        # Compare Docling output length vs OCR text to catch truncated multi-page outputs
        ocr_text = run_pdftotext_to_string(ocr_input)
        docling_len = len(docling_md.strip())
        ocr_len = len(ocr_text.strip())
        if (ocr_len >= 500 and docling_len < 0.3 * ocr_len) or too_short_for_pages(docling_md, pages):
            if not too_short_for_pages(ocr_text, pages):
                notify("Using OCR text…")
                out_md.write_text(ocr_text, encoding='utf-8')
                print(f"✓ Wrote {out_md} (OCR text fallback due to truncation)")
            else:
                notify("Raster OCR…")
                rocr = raster_ocr_to_text(ocr_input, pages)
                if rocr.strip():
                    out_md.write_text(rocr, encoding='utf-8')
                    print(f"✓ Wrote {out_md} (raster OCR fallback)")
                else:
                    out_md.write_text(docling_md, encoding='utf-8')
                    print(f"✓ Wrote {out_md} (Docling output; raster OCR too short)")
        else:
            out_md.write_text(docling_md, encoding='utf-8')
            print(f"✓ Wrote {out_md}")

    # Clean up temp OCR file if created
    try:
        if ocr_input != pdf_path and ocr_input.exists():
            ocr_input.unlink()
    except Exception:
        pass

    # Optional polish step if available
    try:
        tools_dir = pathlib.Path(__file__).resolve().parent
        polish_script = tools_dir / "docling_polish.py"
        if polish_script.exists():
            notify("Polishing…")
            subprocess.run([sys.executable, str(polish_script), str(out_md)], check=True)
            print("✓ Polish complete")
    except subprocess.CalledProcessError as e:
        print(f"Polish step failed: {e}", file=sys.stderr)
    except Exception as e:
        print(f"Polish step skipped: {e}", file=sys.stderr)

    if not out_md.exists() or not out_md.read_text(encoding='utf-8').strip():
        raise RuntimeError('No text could be extracted from this PDF')
    notify("Done")


def main():
    try:
        with tempfile.TemporaryDirectory(prefix='pdf-md-docling-') as work_dir:
            convert(pathlib.Path(work_dir))
    except Exception as exc:
        print(f'Conversion failed: {exc}', file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
