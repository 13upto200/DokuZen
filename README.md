<img src="assets/banner.png" width="100%" alt="DokuZen Banner">

# DokuZen

**English** · [Deutsch](README_de.md) · [Español](README_es.md)

[![CI](https://github.com/doc-bricks/DokuZen/actions/workflows/source-platform-smoke.yml/badge.svg)](https://github.com/doc-bricks/DokuZen/actions/workflows/source-platform-smoke.yml)
[![Python Versions](https://img.shields.io/badge/python-3.10%20%7C%203.11%20%7C%203.12%20%7C%203.13-blue.svg)](https://www.python.org/)
[![Platforms](https://img.shields.io/badge/platform-Windows%20%7C%20macOS%20%7C%20Linux-lightgrey.svg)](https://github.com/doc-bricks/DokuZen)
[![Privacy](https://img.shields.io/badge/privacy-Local--First-success.svg)](SECURITY.md)
[![Security](https://img.shields.io/badge/security-Bilingual%20Policy%20%7C%20Non--Elevation-informational.svg)](SECURITY.md)
[![Version](https://img.shields.io/badge/version-1.0.2-blue.svg)](pyproject.toml)
[![License AGPL-3.0](https://img.shields.io/badge/license-AGPL--3.0--or--later-blue.svg)](LICENSE)
[![Attribution NOTICE](https://img.shields.io/badge/attribution-NOTICE-blue.svg)](NOTICE)
[![Ecosystem doc-bricks](https://img.shields.io/badge/ecosystem-doc--bricks-orange.svg)](https://github.com/doc-bricks)
[![Umbrella open-bricks](https://img.shields.io/badge/umbrella-open--bricks-blueviolet.svg)](https://github.com/open-bricks)
[![LLM Ready llms.txt](https://img.shields.io/badge/LLM--Ready-llms.txt-blue.svg)](llms.txt)
[![Level 1 SBOM Plain Text](https://img.shields.io/badge/SBOM-Level%201%20Text-blue.svg)](THIRD_PARTY_LICENSES.txt)

> [!IMPORTANT]
> **Files redacted with a version before 1.0.2 need to be redacted again.**
> In those files the redacted text can still be present inside the saved PDF, in objects
> the viewer no longer shows. Redact the original document again with 1.0.2 or later and
> replace any copies you have already shared. Opening the old redacted file again is not
> enough: the leftover text is not detected there.

> [!NOTE]
> **AI / LLM Integration Index:** Machine-readable repository context, API boundaries, and architecture contracts are indexed in [`llms.txt`](llms.txt).

**DokuZen** is a cross-platform, local-first desktop document management and processing suite built with Python and PySide6, combining **22 specialized text, PDF, OCR, and file utilities** into a single unified workspace.

---

## 🧭 Quick Navigation

- 📸 [Visual Showcase Gallery](#visual-showcase)
- 🏛️ [System Architecture](#architecture)
- 🔄 [Document & PDF Processing Lifecycle](#lifecycle)
- ✨ [Core Features & 22 Utilities](#core-features)
- 🎯 [Who It Is For](#target-personas)
- ⚖️ [Properties at a Glance](#comparative-matrix)
- 🚀 [Installation & Quick Start](#installation)
- 🖥️ [GUI-CLI Direct Entry Points](#cli-entry-points)
- 🌐 [Ecosystem & Sibling Tools](#ecosystem)
- 🔒 [Privacy & Security Invariants](#privacy-security)
- 🧪 [Testing & Verification](#verification-testing)
- ⌨️ [Keyboard Shortcuts](#keyboard-shortcuts)
- 🪟 [Windows Store & MSIX Packaging](#windows-store)
- 🐧 [Portable Linux Bundle](#linux-bundle)
- 📦 [Offline Workspace Export & Mobile PWA](#workspace-export)
- 📜 [Audit Trail & Discoverability Log](#audit-transparency)
- ⚖️ [Statutory & Liability Notice (§ 521 BGB)](#statutory-notice)
- 📄 [License & Third-Party Dependencies](#license-third-party)

---

<a id="visual-showcase"></a>
## 📸 Visual Showcase Gallery

| Feature Overview | Detail View |
|:---:|:---:|
| ![Main Interface](screenshots/main.png)<br/><sub>**DokuZen Main Interface** — 3-Panel workspace with library taxonomy, document list, and high-fidelity preview.</sub> | ![Library Taxonomy](screenshots/store/01_bibliothek.png)<br/><sub>**Document Library** — Thematic categorisation, tag filtering, and unread tracking across document collections.</sub> |
| ![PDF Preview](screenshots/store/02_pdf_vorschau.png)<br/><sub>**High-Speed PDF Preview** — Multi-page navigation, continuous zoom, and native PyMuPDF offscreen rendering.</sub> | ![Tesseract OCR Dialog](screenshots/store/03_ocr_dialog.png)<br/><sub>**OCR & Layout Extraction** — Scanned image to searchable PDF conversion with language auto-detection.</sub> |
| ![PII Redaction Dialog](screenshots/store/04_schwaerzung.png)<br/><sub>**Redaction** — Finds sensitive text by pattern and block list and removes it from the PDF. Please check every result.</sub> | ![Multi-Format Converter](screenshots/store/05_konvertierung.png)<br/><sub>**Format Converter** — Bidirectional DOCX ↔ PDF ↔ Markdown ↔ TXT with RGBA transparency preservation.</sub> |
| ![Batch Processing](screenshots/store/06_batch_verarbeitung.png)<br/><sub>**Batch Operations & Merger** — Multi-file merge, split, stamp, and signature overlay pipeline.</sub> | *(All screenshots rendered in native 1080p high resolution)* |

---

<a id="architecture"></a>
## 🏛️ System Architecture

```mermaid
flowchart TD
    subgraph UI ["Layer 1: PySide6 Desktop User Interface"]
        LP["Library Panel<br/>(Thematic Taxonomy & State)"]
        DP["Document List Panel<br/>(Metadata, Search & Sorting)"]
        PP["Preview Panel<br/>(PyMuPDF / WebView / Syntax Engine)"]
        DLG["Specialized Modal Dialogs<br/>(OCR, Redaction, Merge, Converter, Settings)"]
    end

    subgraph AppRouter ["Layer 2: Application Router & State Manager"]
        ROUTER["Event & Task Dispatcher<br/>(Thread Guards, Async Workers, Hotkeys)"]
        SETTINGS["Configuration Manager<br/>(settings.json, Non-Privileged State)"]
    end

    subgraph Core ["Layer 3: Core Processing Engines"]
        LIB["Library Manager<br/>(Persistence, Tag Index & Review State)"]
        PDF["PDF Workshop<br/>(Merge, Split, Crop, Rotate, Overlay)"]
        OCR["OCR Engine<br/>(Tesseract Subprocess & Text Layer Generation)"]
        CVT["Format Converter<br/>(DOCX ↔ PDF ↔ MD ↔ TXT, RGBA Alpha)"]
        SEC["Security & Unlock<br/>(Pikepdf Session-Key Isolation)"]
        RED["Redaction Engine<br/>(Destructive Black-Fill Sanitization)"]
    end

    subgraph Storage ["Layer 4: Local Storage & Data Isolation Boundary"]
        STATE["dokuzen_state.json<br/>(Local-First User State)"]
        WSEXPORT["dokuzen-workspace-v1.json<br/>(Redacted Portable Workspace Export)"]
        FS["Local File System Boundary<br/>(Local Processing / Atomic Writes)"]
    end

    subgraph Distribution ["Layer 5: Packaging & Distribution Artifacts"]
        MSIX["MSIX Packaging Bridge<br/>(Windows Store Manifest & Preflight)"]
        LINUX["Linux Bundle Engine<br/>(PyInstaller onedir + AppStream XML)"]
    end

    LP --> ROUTER
    DP --> ROUTER
    PP --> ROUTER
    DLG --> ROUTER
    ROUTER --> LIB
    ROUTER --> PDF
    ROUTER --> OCR
    ROUTER --> CVT
    ROUTER --> SEC
    ROUTER --> RED
    ROUTER --> SETTINGS
    LIB --> STATE
    LIB --> WSEXPORT
    PDF --> FS
    CVT --> FS
    MSIX -.-> UI
    LINUX -.-> UI
```

---

<a id="lifecycle"></a>
## 🔄 Document & PDF Processing Lifecycle

```mermaid
sequenceDiagram
    autonumber
    actor User as Desktop User
    participant GUI as PySide6 Main Window
    participant Router as Format & Task Router
    participant Engine as Core Engine (PDF/OCR/Converter)
    participant FS as Local File System Boundary

    User->>GUI: Ingest Document (Drag & Drop / Ctrl+I / CLI Flag)
    GUI->>Router: Detect MIME Type & Header Signature
    alt PDF Stream / Document
        Router->>Engine: Parse via PyMuPDF / pikepdf with Thread Guard
        Engine-->>GUI: Render Offscreen Page Pixmaps & Extract Text Layers
        GUI-->>User: Display High-Fidelity Preview & Page Navigation
    else Image / OCR Scan
        Router->>Engine: Dispatch to Tesseract OCR Subprocess
        Engine-->>GUI: Bounding-Box Layout & Textual Layer Generated
    else Format Conversion
        Router->>Engine: Convert (DOCX / Markdown / TXT / Alpha Image)
        Engine-->>GUI: Transformed Output Ready for Inspection
    end

    opt Redaction / Signature / Split & Merge
        User->>GUI: Apply PII Redaction Pattern / Signature Stamp
        GUI->>Engine: Destructive Vector & Pixel Overlay
    end

    User->>GUI: Trigger Save / Export
    GUI->>FS: Atomic Write to Local Disk
    FS-->>User: File Saved Locally
```

---

<a id="core-features"></a>
## ✨ Core Features & 22 Utilities

### 📚 Document Library
- **Thematic Organisation**: Categorize documents by topics and tags with persistent category selection across restarts.
- **Read / Unread State**: Track review progress across large document collections.
- **Fast Search & Filtering**: Instant filter by name, content, and metadata with `Ctrl+F` global shortcut.
- **Drag & Drop Import**: Direct file ingestion into active categories with automatic type recognition.

### 📄 PDF Workshop
- **Merge & Split**: Combine multiple PDF streams or split at specific page boundaries and ranges.
- **Tesseract OCR Integration**: Generate searchable PDFs and extract textual layers with bounding-box precision.
- **Redaction**: Finds e-mail addresses, phone numbers, IBANs and dates by pattern, plus your own block list, and removes the marked text from the PDF. [Check every result yourself](#redaction-check).
- **Signature & Stamp Overlay**: Place transparent PNG signatures in the page view with the mouse or arrow keys, and stamps through the annotations.
- **Password Removal**: Decrypt password-protected files via `pikepdf` with session key guards.
- **Page Transformations**: Non-destructive and destructive rotation, margin cropping, and reordering pages by mouse or keyboard with a preview of the new order.

### 🔄 Multi-Format Converter
- **Word ↔ PDF ↔ Markdown ↔ Plain Text**: Seamless bidirectional document format transitions.
- **Image Conversion**: PNG, JPG, ICO, WebP with full RGBA transparency preservation on conversion to PDF.
- **Encoding Repair**: Automatic Mojibake and UTF-8/Latin-1 encoding restoration.

### 🛠️ Developer & Productivity Tools
- **Python to EXE Compiler**: PyInstaller bundling UI with icon embedding and dependency detection.
- **License Generator**: Standardized open-source license creation.
- **Code Splitter**: Clean split of multi-class Python source files into modular units.
- **Web Companion & Workspace Export**: Export redacted `dokuzen-workspace-v1.json` workspaces for mobile PWA viewers.

### 🔒 Background Services & Packaging
- **Privacy Guard**: Visual privacy monitor alerting on sensitive data exposure.
- **Sync Engine**: Local-first synchronization helper.
- **Media Brain**: Integrated asset extraction and indexing.
- **Windows Store Bridge**: MSIX Packaging Manifest & automated preflight readiness checks.

---

<a id="target-personas"></a>
## 🎯 Who It Is For

DokuZen is for people who want to handle documents on their own computer:

### `[PERSONA-01]` People Handling Confidential Documents
- **Situation:** You do not want to upload contracts, letters or records to an online PDF service.
- **What DokuZen offers:** Processing on your own computer without administrator rights, and redaction as a tool. Checking the result and meeting legal requirements such as the GDPR remains your responsibility.

### `[PERSONA-02]` Office Work
- **Situation:** You handle many invoices, forms and letters.
- **What DokuZen offers:** 22 tools in one window, PDF preview, keyboard shortcuts (`Ctrl+I`, `Ctrl+F`, `Ctrl+P`), batch merging and signature overlays.

### `[PERSONA-03]` Researchers and Archivists
- **Situation:** You collect papers and scans and want to find them again.
- **What DokuZen offers:** Text recognition with Tesseract, topics with read status, repair of broken characters, and export to Markdown and plain text. OCR makes mistakes, so please compare important passages with the scan.

### `[PERSONA-04]` Automation and Integration
- **Situation:** You want to process documents with scripts on your own machine.
- **What DokuZen offers:** Command line entry points (`--import`, `--ocr`, `--redact`, `--merge`), a headless mode, and an open export format (`dokuzen-workspace-v1.json`).

---

<a id="comparative-matrix"></a>
## ⚖️ Properties at a Glance

| Property | DokuZen 1.0.2 |
|---|---|
| **INV-LOCAL-01: Processing** | On your own computer, no upload function |
| **INV-COST-02: Price and license** | Free, open source (AGPL-3.0-or-later) |
| **INV-PRIV-03: Redaction** | Removes marked text; [check every result](#redaction-check) |
| **INV-TOOL-04: Tools** | 22 utilities in one application |
| **INV-OCR-05: Text recognition** | Tesseract (installed separately) |
| **INV-PERF-06: PDF engine** | PyMuPDF |
| **INV-PLAT-07: Platforms** | Windows, Linux, macOS |
| **INV-FMT-08: Formats** | DOCX, PDF, Markdown, TXT, images |
| **INV-SECR-09: Rights** | Runs without administrator rights |
| **INV-ARCH-10: Export** | Open format `dokuzen-workspace-v1.json` |

---

<a id="installation"></a>
## 🚀 Installation & Quick Start

### Requirements
- Python 3.10, 3.11, 3.12, or 3.13
- PySide6 >= 6.5.0
- Tesseract OCR (optional, for OCR capabilities)
- Dependencies listed in `requirements.txt` / `pyproject.toml`

### Installation

```bash
# Clone the repository
git clone https://github.com/doc-bricks/DokuZen.git
cd DokuZen

# Create virtual environment
python -m venv venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/macOS

# Install dependencies
pip install -r requirements.txt

# Start DokuZen
python main.py
```

*Note: On Windows, you can also launch directly via `start.bat`.*

---

<a id="cli-entry-points"></a>
## 🖥️ GUI-CLI Direct Entry Points & Headless Automation

DokuZen provides direct CLI flags that launch the desktop application and navigate immediately into specific workflows, as well as a headless batch mode (`--headless` or `--batch`) for automated server, script, and agent pipelines without requiring a display or Qt event loop:

### GUI Direct Launch Shortcuts
```bash
# Import documents into library
python main.py --import document.pdf notes.md

# Open document in preview panel
python main.py --open manual.pdf

# Launch OCR Dialog with preloaded file
python main.py --ocr scan.pdf

# Launch Redaction Dialog
python main.py --redact contract.pdf

# Launch PDF Merger Dialog
python main.py --merge part1.pdf part2.pdf
```

### Headless Batch CLI (Automation & Agent Integration)
```bash
# Headless PDF merge (multi-file)
python main.py --headless --merge a.pdf b.pdf -o merged.pdf

# Headless OCR to searchable PDF or text extraction
python main.py --headless --ocr scan.pdf -o output.pdf --lang deu
python main.py --headless --ocr scan.pdf --ocr-format text -o extracted.txt

# Headless Redaction with PII detection and custom blacklist
python main.py --headless --redact contract.pdf -o sanitized.pdf --sensitive-types iban email phone

# Headless PDF Metadata & Page Inspection (JSON output)
python main.py --headless --info doc.pdf --json
```

> [!NOTE]
> **Automation Boundary:** DokuZen supports both interactive desktop workflows and automated headless operations via `--headless`/`--batch`. All operations strictly adhere to local-first and zero-egress invariants (`INV-LOCAL-01`). Remote REST API endpoints remain intentionally unasserted until explicit remote use cases and approved security models are established.

---

<a id="ecosystem"></a>
## 🌐 Ecosystem & Sibling Tools

DokuZen is maintained under the **`doc-bricks`** ecosystem, part of the **`open-bricks`** family of local-first tools:

| Repository | Purpose | Status |
|---|---|---|
| [doc-bricks/DokuZen](https://github.com/doc-bricks/DokuZen) | All-in-One Document & PDF Management Suite | Active / 1.0.2 |
| [doc-bricks/CleanMarkdown](https://github.com/doc-bricks/CleanMarkdown) | Distraction-Free Markdown Editor & PDF Exporter | Active / 1.0.0 |
| [doc-bricks/FormularErstellen](https://github.com/doc-bricks/FormularErstellen) | Interactive PDF & AcroForm Form Designer | Active / 1.5.0 |
| [doc-bricks/UniversalDocsGrabber](https://github.com/doc-bricks/UniversalDocsGrabber) | Automated IMAP Document Ingestion & PWA Hub | Active / 1.1.4 |
| [doc-bricks/PDFtoPDFocr](https://github.com/doc-bricks/PDFtoPDFocr) | OCR Conversion & Searchable PDF Engine | Active / 1.1.3 |
| [doc-bricks/DokuReader](https://github.com/doc-bricks/DokuReader) | Lightweight Multi-Format Document Reader | Active / 1.0.0 |
| [doc-bricks/MediaBrain](https://github.com/doc-bricks/MediaBrain) | Multi-format Media & Metadata Extraction | Active / 0.1.0 |
| [doc-bricks/TextBrain](https://github.com/doc-bricks/TextBrain) | AI-assisted Text Analysis & Extraction | Active / 0.1.0 |
| [file-bricks/WinStorePackager](https://github.com/file-bricks/WinStorePackager) | MSIX Packaging & Windows Store Tooling | Active / 3.1.0 |
| [file-bricks/ProSync](https://github.com/file-bricks/ProSync) | Local Backup & WAL-Protected Sync | Active / 3.2.1 |
| [file-bricks/ExplorerPro](https://github.com/file-bricks/ExplorerPro) | Multi-Tab Local-First File Manager | Active / 1.0.3 |
| [dev-bricks/DevCenter](https://github.com/dev-bricks/DevCenter) | Developer Productivity Hub & Dashboard | Active / 1.0.0 |
| [open-bricks/.github](https://github.com/open-bricks/.github) | Umbrella Organisation & Open Standards | Active |

---

<a id="privacy-security"></a>
## 🔒 Privacy & Security Invariants

How DokuZen handles your documents:

<a id="redaction-check"></a>
> [!WARNING]
> **Check every redacted file yourself before you pass it on.** DokuZen finds e-mail addresses, phone numbers, IBANs and dates by pattern, and names or other terms only if you add them to the block list. It can miss things, for example unusual spellings, text inside images or drawings, scans without a text layer, or handwriting. DokuZen always removes text inside fill patterns, because it cannot be checked. The redacted copy no longer contains bookmarks, links, attachments, scripts, alternative texts, layer names, or title and author, it is not password-protected, and form fields and comments become plain page content. Open the result, search it for the sensitive terms and keep the original. You are responsible for deciding whether a document may be shared.
>
> **Redacted a PDF with version 1.0.1 or earlier?** Redacted text could still be read from leftover objects inside the file, and the title and author stayed in the metadata. Form fields, comments, links, bookmarks and terms of several words could also be left unredacted. Please redact those files again from the original with a newer version and do not pass on the old ones.


- **Local Processing (`INV-LOCAL-01`)**: Document operations, conversions and OCR run on your own computer. DokuZen has no upload function and no telemetry; a test checks the source code for network modules.
- **Unprivileged User Mode (`INV-SECR-09`)**: DokuZen runs without administrative or root privileges (`RunAsInvoker`).
- **Redaction (`INV-PRIV-03`)**: Text that was found and marked is removed from the page, not only covered, and the file is rewritten without leftover objects, title or author. What was not found stays in the file.
- **Temporary Files**: Intermediate files are removed when an operation finishes.

Detailed security and disclosure policies are available in [`SECURITY.md`](SECURITY.md).

---

<a id="verification-testing"></a>
## 🧪 Testing & Verification

DokuZen maintains an automated test suite covering unit operations, GUI dialog smoke tests, PDF encryption lifecycles, and metadata parity:

```bash
# Run the test suite
python -m pytest

# Run offscreen platform smoke tests
python tests/test_source_platform_smoke.py

# Run Windows Store readiness gatekeeper
python tools/check_store_readiness.py

# Validate the portable Linux bundle contract (host-independent)
python tools/build_linux_bundle.py --check

# Run linting gatekeeper
python -m ruff check .
```

---

<a id="keyboard-shortcuts"></a>
## ⌨️ Keyboard Shortcuts

| Shortcut | Action |
|---|---|
| `Ctrl+I` | Import Files into Active Category |
| `Ctrl+N` | Create New Theme / Category |
| `Ctrl+F` | Focus Search Filter |
| `Ctrl+P` | Toggle Preview Panel |
| `Ctrl+,` | Open Preferences Dialog |
| `Ctrl+Shift+E` | Export Redacted Workspace Snapshot (`dokuzen-workspace-v1.json`) |
| `F5` | Refresh Document Index |

---

<a id="windows-store"></a>
## 🪟 Windows Store & MSIX Packaging

DokuZen includes complete Microsoft Windows Store (MSIX) packaging infrastructure:
- **Manifest**: `store_package/DokuZen/AppxManifest.xml` (`Geiger.DokuZen`, `runFullTrust`)
- **Assets**: 1080p store screenshots in `screenshots/store/` and high-DPI icon assets (44x44, 50x50, 150x150, 310x150, 310x310)
- **Validation**: Automated preflight validation script via `tools/check_store_readiness.py`

Packaging provenance is explicit: the active `1.0.1.0` Store package uses the
established executable filename `DokuZen-Pro-1.0.0-win64.exe`. The manifest in
`store_package/DokuZen Pro/` is historical and is not an active package input;
the readiness gate targets `store_package/DokuZen/AppxManifest.xml` directly.

---

<a id="linux-bundle"></a>
## 🐧 Portable Linux Bundle

DokuZen has a reproducible PyInstaller-onedir packaging path for Linux. A dedicated workflow builds `DokuZen-1.0.2-linux-<architecture>.tar.gz` with the application, assets, six-language catalog, configuration, Freedesktop desktop entry, AppStream metadata, license, and bilingual documentation.

```bash
# Metadata/contract check on any host
python tools/build_linux_bundle.py --check

# Actual bundle build on Linux
python tools/build_linux_bundle.py
```

Tesseract remains an optional external dependency; DokuZen starts without it, while OCR features remain unavailable until Tesseract is installed. See [`packaging/linux/README.md`](packaging/linux/README.md) for extraction and startup instructions.

---

<a id="workspace-export"></a>
## 📦 Offline Workspace Export & Mobile PWA

DokuZen provides a built-in export mechanism (`Ctrl+Shift+E` or **File → Export Workspace...**) generating a portable, redacted workspace snapshot adhering to the `dokuzen-workspace-v1` schema:

- **What Is Left Out**: The export does not contain absolute file paths or passwords. Please look at the file before you share it.
- **Categorical State**: Full preservation of document themes, tags, read/unread review status, and document byte sizes.
- **Mobile Companion Ready**: Designed for ingestion into offline PWA companions and static archive viewers without server dependencies.

---

<a id="audit-transparency"></a>
## 📜 Audit Trail & Discoverability Log

DokuZen maintains full operational transparency across releases and ecosystem audits:
- **Third-Party Dependency Inventory**: Complete SPDX license classification and copyleft boundary documentation in [`THIRD_PARTY_LICENSES.txt`](THIRD_PARTY_LICENSES.txt) and [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md).
- **Release History**: Chronological changelog in [`CHANGELOG.md`](CHANGELOG.md).

---

<a id="statutory-notice"></a>
## ⚖️ Statutory & Liability Notice (§ 521 BGB)

> [!IMPORTANT]
> **Limitation of Liability for Gratuitous Software Provision (§ 521 BGB):**
> As this software is provided free of charge as open-source software, the authors and contributors are liable only for intent and gross negligence pursuant to § 521 of the German Civil Code (Bürgerliches Gesetzbuch - BGB). The software is provided "as is", without warranty of any kind, express or implied. Please check all results (redaction, OCR, conversion, merged files) before you use or share them, and keep your originals. DokuZen does not replace legal or data protection advice and does not certify compliance with any law or standard.

---

<a id="license-third-party"></a>
## 📄 License & Third-Party Dependencies

DokuZen is licensed under the **GNU Affero General Public License v3.0 or later ([AGPL-3.0-or-later](LICENSE))**. Attribution, copyright notices, and open-source provenance are declared in [`NOTICE`](NOTICE).

Direct third-party libraries and runtime copyleft boundaries are documented in [`THIRD_PARTY_LICENSES.txt`](THIRD_PARTY_LICENSES.txt) and [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md).
