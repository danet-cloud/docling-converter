#!/bin/bash
set -euo pipefail
export PATH="/opt/homebrew/bin:/usr/local/bin:/usr/bin:/bin:/usr/sbin:/sbin"
repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
trap 'printf "\nInstallation failed. Read the error above, then try again.\n" >&2' ERR
if [[ "$(uname -s)" != Darwin ]]; then
    printf 'This installer is for macOS.\n' >&2
    exit 1
fi
if ! command -v brew >/dev/null 2>&1; then
    printf 'Install Homebrew from https://brew.sh, then run Install.command again.\n' >&2
    exit 1
fi
printf 'Installing Python and the PDF/OCR tools. This can take several minutes.\n'
brew install python@3.11 poppler tesseract ocrmypdf
python_bin="$(brew --prefix python@3.11)/bin/python3.11"
support_dir="$HOME/Library/Application Support/PDF MD Docling"
mkdir -p "$support_dir"
"$python_bin" -m venv "$support_dir/venv"
"$support_dir/venv/bin/python" -m pip install --upgrade pip
requirements_file="$repo_dir/requirements.txt"
if [[ "$(uname -m)" == x86_64 ]]; then
    requirements_file="$repo_dir/requirements-intel.txt"
fi
"$support_dir/venv/bin/python" -m pip install -r "$requirements_file"
"$support_dir/venv/bin/python" -c 'from docling.document_converter import DocumentConverter; print("Docling is ready.")'
app_name='PDF → MD (Docling).app'
source_app="$repo_dir/$app_name"
if [[ ! -d "$source_app" ]]; then
    printf 'The application is missing. Download and extract the complete release ZIP.\n' >&2
    exit 1
fi
mkdir -p "$HOME/Applications"
target_app="$HOME/Applications/$app_name"
if [[ -e "$target_app" ]]; then
    mv "$target_app" "$target_app.backup-$(date +%Y%m%d-%H%M%S)-$$"
fi
ditto "$source_app" "$target_app"
printf '\nInstalled: %s\n' "$target_app"
printf 'Drag PDFs onto that application, or double-click it to choose PDFs.\n'
printf 'The first conversion downloads Docling model files and can take several minutes.\n'
open -R "$target_app"
