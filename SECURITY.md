# Sicherheitsrichtlinie / Security Policy

## Unterstützte Versionen / Supported Versions

| Version | Unterstützt / Supported |
|---|---|
| >= 1.0.x | :white_check_mark: |
| < 1.0.0 | :x: |

## Deutsch

### Sicherheitsphilosophie & Local-First Invarianten

DokuZen verarbeitet Dokumente auf dem eigenen Rechner:
- **Zero-Egress**: DokuZen hat keine Upload-Funktion und keine Telemetrie. Dokumente, Scans und Metadaten werden lokal verarbeitet.
- **Benutzerrechte & Non-Elevation**: DokuZen läuft vollständig im Standard-Benutzermodus (User-Space) und erfordert zu keinem Zeitpunkt Administrator- oder Root-Rechte.
- **Sichere Dokumentenverarbeitung**: PDF-, Word- und Bildverarbeitungsoperationen (über `PyMuPDF`/`fitz`, `pikepdf`, `python-docx` und `Pillow`) nutzen defensive Fehlerbehandlung und garantierte Dateideskriptor-Freigaben (Deterministic Cleanup).
- **Schwärzung**: Gefundener und markierter Text wird aus der PDF entfernt, die Datei wird ohne übrig gebliebene Objekte, Titel und Autor neu geschrieben. Die Erkennung kann etwas übersehen; bitte jede geschwärzte Datei vor der Weitergabe selbst prüfen. In Version 1.0.1 und älter blieb geschwärzter Text in der Datei auslesbar: solche Dateien bitte aus dem Original neu schwärzen.

### Sicherheitslücke melden

Wenn Sie in DokuZen eine Sicherheitslücke oder ein potenzielles Sicherheitsrisiko finden:

1. Bitte keine Einzelheiten öffentlich beschreiben.
2. Eröffnen Sie ein kurzes [Issue](https://github.com/doc-bricks/DokuZen/issues/new) mit dem Titel „Sicherheit: bitte um Kontakt“, ohne Details zur Lücke. Wir nennen Ihnen dann einen vertraulichen Weg.
3. Halten Sie Beschreibung, Schritte zum Nachstellen und die betroffene Version bereit.

### Relevante Sicherheitsbereiche

- Lokales Öffnen, Speichern und Konvertieren von Dokumenten (Pfadsicherheit / Traversal-Schutz)
- PDF-Verschlüsselungs-, Entsperr- und Signaturroutinen (`pikepdf` Session-Key Guards)
- OCR- und Textextraktions-Pipelines (`pytesseract` Subprozess-Grenzen)
- Persistenz- und Konfigurationsdateien (`dokuzen_state.json`, `settings.json`)

### Reaktionszeit

Meldungen werden so bald wie möglich geprüft. DokuZen ist ein kostenloses Projekt ohne zugesagte Reaktionszeiten.

---

## English

### Security Philosophy & Local-First Invariants

DokuZen processes documents on your own computer:
- **Zero-Egress**: DokuZen has no upload function and no telemetry. Documents, scans and metadata are processed locally.
- **User-Mode Execution & Non-Elevation**: DokuZen operates entirely in standard user space without requiring administrative or elevated privileges.
- **Defensive Document Parsing**: PDF, Word, and image processing operations (via `PyMuPDF`/`fitz`, `pikepdf`, `python-docx`, and `Pillow`) employ defensive error guards and deterministic file handle closure.
- **Redaction**: Text that was found and marked is removed from the PDF, and the file is rewritten without leftover objects, title or author. Detection can miss things; please check every redacted file yourself before sharing it. In version 1.0.1 and earlier, redacted text remained readable inside the file: please redact such files again from the original.

### Reporting a Vulnerability

If you discover a security vulnerability or potential risk in DokuZen:

1. Please do not describe any details in public.
2. Open a short [issue](https://github.com/doc-bricks/DokuZen/issues/new) titled "Security: please contact me", without details of the vulnerability. We will then give you a confidential way to reach us.
3. Have a description, the steps to reproduce and the affected version ready.

### Key Security Boundaries

- Local document ingestion, saving, and format transitions (path sanitization / directory traversal prevention)
- PDF encryption, decryption, and signature handling (`pikepdf` session-key isolation)
- OCR and layout extraction pipelines (`pytesseract` subprocess boundaries)
- State persistence and configuration management (`dokuzen_state.json`, `settings.json`)

### Response Time

Reports are reviewed as soon as possible. DokuZen is a free project without guaranteed response times.

