#!/bin/bash
set -euo pipefail
repo_dir="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
app_dir="$repo_dir/PDF → MD (Docling).app"
build_dir="$(mktemp -d)"
trap 'rm -rf "$build_dir"' EXIT
osacompile -o "$build_dir/Converter.app" "$repo_dir/src/launcher.applescript"
resources="$build_dir/Converter.app/Contents/Resources"
cp "$repo_dir/src/run-converter.sh" "$repo_dir/src/pdf2md_docling.py" "$repo_dir/src/docling_polish.py" "$resources/"
cp "$repo_dir/assets/droplet.icns" "$resources/droplet.icns"
python3 - "$build_dir/Converter.app/Contents/Info.plist" <<'PY'
import plistlib
import sys
from pathlib import Path
plist = Path(sys.argv[1])
data = plistlib.loads(plist.read_bytes())
for key in list(data):
    if key.startswith('NS') and key.endswith('UsageDescription'):
        del data[key]
data.update({
    'CFBundleName': 'PDF → MD (Docling)',
    'CFBundleIdentifier': 'net.danet.pdf-md-docling',
    'CFBundleIconFile': 'droplet.icns',
    'CFBundleShortVersionString': '1.0.0',
    'CFBundleVersion': '1',
    'NSAppleEventsUsageDescription': 'Open Terminal to run the local PDF converter.',
    'CFBundleDocumentTypes': [{
        'CFBundleTypeName': 'PDF document',
        'CFBundleTypeRole': 'Viewer',
        'LSItemContentTypes': ['com.adobe.pdf'],
    }],
})
plist.write_bytes(plistlib.dumps(data))
PY
xattr -cr "$build_dir/Converter.app"
codesign --force --sign - "$build_dir/Converter.app"
if [[ -e "$app_dir" ]]; then
    rm -rf "$app_dir"
fi
ditto "$build_dir/Converter.app" "$app_dir"
printf 'Built %s\n' "$app_dir"
