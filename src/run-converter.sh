#!/bin/bash
set -uo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
resource_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
python_bin="${PDFMD_PYTHON:-$HOME/Library/Application Support/PDF MD Docling/venv/bin/python}"
if [[ ! -x "$python_bin" ]]; then
    printf 'Please run Install.command from the downloaded converter folder first.\n'
    exit 1
fi
if [[ $# -eq 0 ]]; then
    printf 'Drag PDF files onto the application icon.\n'
    exit 1
fi
failed=0
for input_pdf in "$@"; do
    printf '\nConverting: %s\n' "$input_pdf"
    if ! "$python_bin" "$resource_dir/pdf2md_docling.py" "$input_pdf"; then
        failed=$((failed + 1))
    fi
done
if [[ $failed -gt 0 ]]; then
    printf '\n%s of %s conversions failed. See the messages above.\n' "$failed" "$#"
    exit 1
fi
printf '\nAll %s conversions complete. You can close this window.\n' "$#"
