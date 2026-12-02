# PDF to Markdown (Docling)

A shareable copy of Danny's macOS Desktop PDF converter. Drag one or more PDFs onto **PDF → MD (Docling).app**, or double-click the app to choose files. Each Markdown file is saved beside its source PDF.

## Install on another Mac

1. Accept the invitation to this private GitHub repository and sign in.
2. Open **Releases** and download **Docling-Converter-macOS.zip**. Extract the ZIP.
3. If Homebrew is not installed, install it using the instructions at [brew.sh](https://brew.sh).
4. Double-click **Install.command** in the extracted folder. It installs the dependencies and puts the app in your user's **Applications** folder. Allow several minutes and several GB of free disk space.
5. Drag PDFs onto the installed app. macOS may ask you to allow it to control Terminal.

If macOS blocks the downloaded installer or application, use **System Settings > Privacy & Security > Open Anyway** after checking that you downloaded this repository's release. The app is locally signed, not Apple notarised. To run the installer from Terminal if double-clicking fails:

```sh
/bin/bash "/path/to/extracted/Docling-Converter/Install.command"
```

Internet access is needed for installation and the first conversion, when Docling downloads its model files. Conversion uses local tools. No cloud conversion account or API key is required.

## Output and limitations

- Output: `example.pdf` becomes `example.md` in the same folder. Existing Markdown output is protected: move or rename it before converting again.
- English OCR is configured. Text PDFs, scans and batch drops are supported.
- The app tries OCRmyPDF and Docling, then plain text or raster OCR fallbacks. Fallback output can lose tables and layout. Inspect the Markdown against the PDF; extraction is not guaranteed to capture every detail.
- The optional polish step joins wrapped text and normalises headings, ligatures and some numeric ranges. It can change wording or formatting. Its source is included in `src/docling_polish.py`.
- Apple Silicon was used for verification. Intel Macs use older PyTorch pins, but have not been tested on an Intel machine.

## What is included

- The Desktop application's icon and the converter/polish scripts it launches.
- A portable launcher, installer and source code. The shared copy has its own environment at `~/Library/Application Support/PDF MD Docling/venv` and finds its scripts inside the application.
- Small fixes for the current Docling API, temporary-file safety, OCR options, filename quoting and honest batch failure reporting. Danny's original installed app and scripts are unchanged.

PDFs, converted documents, local environments, cached models and credentials are not included.

## Build or run from source

On macOS, rebuild the included application with:

```sh
/bin/bash scripts/build-app.sh
```

After installation, run the converter directly with:

```sh
"$HOME/Library/Application Support/PDF MD Docling/venv/bin/python" src/pdf2md_docling.py "/path/to/document.pdf"
```

Dependencies are installed through Homebrew and pip. Docling is pinned to 2.76.0, matching the active environment used by the source converter. See the [Docling installation guide](https://docling-project.github.io/docling/getting_started/installation/) for its platform and PyTorch requirements. Third-party dependencies retain their own licences.
