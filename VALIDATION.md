# Validation

Checked on an Apple Silicon Mac on 2 December 2026 with Python 3.11.14 and Docling 2.76.0.

- Ran the bundled application runner on a synthetic text PDF, including spaces and an apostrophe in its filename. Expected text appeared in the Markdown.
- Ran the same runner on a synthetic scanned PDF. Expected OCR text appeared in the Markdown.
- Confirmed six existing companion files (`.txt`, `.ocrcheck.txt`, `.ocr.pdf`) were preserved.
- Confirmed an existing Markdown output is refused and missing input produces a failed batch summary and nonzero exit status.
- Checked shell syntax, Python syntax, bundled/source script equality, the compiled AppleScript, application metadata and local signature.
- An independent review checked the installer, portable paths, quoting, failure reporting and short-scan fallback with focused probes.
- Reviewed the upload inventory: application, icon, generic source, installer and documentation only.

The full installer was not run on a fresh Mac. Terminal automation permissions, downloaded-app approval and Intel operation remain recipient-machine checks. The application is locally signed, not Apple notarised. Conversion is a useful extraction aid, not a guarantee of complete or exact transcription.
