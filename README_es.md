<img src="assets/banner.png" width="100%" alt="DokuZen Banner">

# DokuZen

[English](README.md) · [Deutsch](README_de.md) · **Español**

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
> **Los archivos redactados con una versión anterior a la 1.0.2 deben redactarse de nuevo.**
> En esos archivos el texto redactado puede seguir presente dentro del PDF guardado, en objetos
> que el visor ya no muestra. Vuelve a redactar el documento original con la versión 1.0.2 o
> posterior y sustituye las copias que ya hayas compartido. No basta con abrir de nuevo el
> archivo redactado: allí el texto restante no se detecta.

> [!NOTE]
> **Índice de integración para IA / LLM:** El contexto legible por máquina, los límites de API y los contratos de arquitectura del repositorio están indexados en [`llms.txt`](llms.txt).

**DokuZen** es una suite de escritorio multiplataforma y local-first para la gestión y procesamiento de documentos desarrollada con Python y PySide6, que combina **22 utilidades especializadas de texto, PDF, OCR y archivos** en un único espacio de trabajo unificado.

---

## 🧭 Navegación Rápida

- 📸 [Galería Visual y Demostración](#visual-showcase)
- 🏛️ [Arquitectura del Sistema](#architecture)
- 🔄 [Ciclo de Vida y Procesamiento de Documentos](#lifecycle)
- ✨ [Características Principales y 22 Utilidades](#core-features)
- 🎯 [Para quién es DokuZen](#target-personas)
- ⚖️ [Características de un vistazo](#comparative-matrix)
- 🚀 [Instalación y Guía Rápida](#installation)
- 🖥️ [Puntos de Entrada GUI-CLI y Automatización Headless](#cli-entry-points)
- 🌐 [Ecosistema y Herramientas Hermanas](#ecosystem)
- 🔒 [Invariantes de Privacidad y Seguridad](#privacy-security)
- 🧪 [Pruebas y Verificación](#verification-testing)
- ⌨️ [Atajos de Teclado](#keyboard-shortcuts)
- 🪟 [Empaquetado Windows Store y MSIX](#windows-store)
- 🐧 [Paquete Portable Linux](#linux-bundle)
- 📦 [Exportación de Espacio de Trabajo Offline y PWA Móvil](#workspace-export)
- 📜 [Registro de Auditoría y Descubrimiento](#audit-transparency)
- ⚖️ [Aviso Legal y Exención de Responsabilidad (§ 521 BGB)](#statutory-notice)
- 📄 [Licencia y Dependencias de Terceros](#license-third-party)

---

<a id="visual-showcase"></a>
## 📸 Galería Visual y Demostración

| Vista General | Vista en Detalle |
|:---:|:---:|
| ![Interfaz Principal](screenshots/main.png)<br/><sub>**Interfaz Principal de DokuZen** — Espacio de trabajo de 3 paneles con taxonomía de biblioteca, lista de documentos y vista previa de alta fidelidad.</sub> | ![Taxonomía de Biblioteca](screenshots/store/01_bibliothek.png)<br/><sub>**Biblioteca de Documentos** — Categorización temática, filtrado por etiquetas y seguimiento de lectura en colecciones de documentos.</sub> |
| ![Vista Previa PDF](screenshots/store/02_pdf_vorschau.png)<br/><sub>**Vista Previa PDF de Alta Velocidad** — Navegación multipágina, zoom continuo y renderizado fuera de pantalla nativo con PyMuPDF.</sub> | ![Diálogo OCR Tesseract](screenshots/store/03_ocr_dialog.png)<br/><sub>**OCR y Extracción de Diseño** — Conversión de imágenes escaneadas a PDF con búsqueda y detección automática de idioma.</sub> |
| ![Diálogo de Redacción](screenshots/store/04_schwaerzung.png)<br/><sub>**Censura de datos** — Busca datos sensibles mediante patrones y una lista de bloqueo y los elimina del PDF. Compruebe siempre el resultado.</sub> | ![Conversor Multiformato](screenshots/store/05_konvertierung.png)<br/><sub>**Conversor de Formatos** — Bidireccional DOCX ↔ PDF ↔ Markdown ↔ TXT con preservación de transparencia alfa RGBA.</sub> |
| ![Procesamiento por Lotes](screenshots/store/06_batch_verarbeitung.png)<br/><sub>**Operaciones por Lotes y Fusión** — Fusión de múltiples archivos, división, sellos y superposición de firmas.</sub> | *(Capturas de pantalla generadas en resolución nativa de 1080p)* |

---

<a id="architecture"></a>
## 🏛️ Arquitectura del Sistema

```mermaid
flowchart TD
    subgraph UI ["Capa 1: Interfaz de Usuario de Escritorio PySide6"]
        LP["Panel de Biblioteca<br/>(Taxonomía temática y estado)"]
        DP["Panel de Lista de Documentos<br/>(Metadatos, búsqueda y ordenación)"]
        PP["Panel de Vista Previa<br/>(PyMuPDF / WebView / Motor de sintaxis)"]
        DLG["Diálogos Modales Especializados<br/>(OCR, Redacción, Fusión, Conversor, Ajustes)"]
    end

    subgraph AppRouter ["Capa 2: Enrutador de Aplicación y Gestor de Estado"]
        ROUTER["Despachador de Eventos y Tareas<br/>(Guardas de hilos, trabajadores asíncronos, atajos)"]
        SETTINGS["Gestor de Configuración<br/>(settings.json, estado sin privilegios)"]
    end

    subgraph Core ["Capa 3: Motores de Procesamiento Central"]
        LIB["Gestor de Biblioteca<br/>(Persistencia, índice de etiquetas y estado de revisión)"]
        PDF["Taller PDF<br/>(Fusión, división, recorte, rotación, superposición)"]
        OCR["Motor OCR<br/>(Subproceso Tesseract y generación de capa de texto)"]
        CVT["Conversor de Formatos<br/>(DOCX ↔ PDF ↔ MD ↔ TXT, Alfa RGBA)"]
        SEC["Seguridad y Desbloqueo<br/>(Aislamiento de claves de sesión Pikepdf)"]
        RED["Motor de Redacción<br/>(Sanitización destructiva con relleno negro)"]
    end

    subgraph Storage ["Capa 4: Almacenamiento Local y Límite de Aislamiento"]
        STATE["dokuzen_state.json<br/>(Estado de usuario local-first)"]
        WSEXPORT["dokuzen-workspace-v1.json<br/>(Exportación redactada y portátil)"]
        FS["Límite del Sistema de Archivos Local<br/>(Procesamiento local / Escritura atómica)"]
    end

    subgraph Distribution ["Capa 5: Empaquetado y Distribución"]
        MSIX["Puente de Empaquetado MSIX<br/>(Manifiesto de Windows Store y verificación)"]
        LINUX["Motor de Paquete Linux<br/>(PyInstaller onedir + XML AppStream)"]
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
## 🔄 Ciclo de Vida y Procesamiento de Documentos

```mermaid
sequenceDiagram
    autonumber
    actor User as Usuario de Escritorio
    participant GUI as Ventana Principal PySide6
    participant Router as Enrutador de Formatos y Tareas
    participant Engine as Motor Central (PDF/OCR/Conversor)
    participant FS as Límite del Sistema de Archivos Local

    User->>GUI: Ingresar Documento (Arrastrar y Soltar / Ctrl+I / CLI)
    GUI->>Router: Detectar Tipo MIME y Firma de Encabezado
    alt Flujo / Documento PDF
        Router->>Engine: Procesar con PyMuPDF / pikepdf con protección de hilos
        Engine-->>GUI: Renderizar mapas de píxeles y extraer capa de texto
        GUI-->>User: Mostrar vista previa de alta fidelidad y navegación de páginas
    else Imagen / Escaneo OCR
        Router->>Engine: Despachar a subproceso Tesseract OCR
        Engine-->>GUI: Generar capa de texto y diseño con coordenadas
    else Conversión de Formato
        Router->>Engine: Convertir (DOCX / Markdown / TXT / Imagen Alfa)
        Engine-->>GUI: Salida transformada lista para inspección
    end

    opt Redacción / Firma / Fusión y División
        User->>GUI: Aplicar patrón de redacción PII / Firma gráfica
        GUI->>Engine: Superposición destructiva de vectores y píxeles
    end

    User->>GUI: Guardar / Exportar
    GUI->>FS: Escritura atómica en disco local
    FS-->>User: Archivo guardado localmente
```

---

<a id="core-features"></a>
## ✨ Características Principales y 22 Utilidades

### 📚 Biblioteca de Documentos
- **Organización Temática**: Categorice documentos por temas y etiquetas con selección persistente entre reinicios.
- **Estado de Lectura / No Leído**: Controle el progreso de revisión en grandes colecciones documentales.
- **Búsqueda y Filtrado Rápido**: Filtro instantáneo por nombre, contenido y metadatos con el atajo global `Ctrl+F`.
- **Importación por Arrastrar y Soltar**: Ingesta directa de archivos en las categorías activas con reconocimiento automático de formato.

### 📄 Taller PDF
- **Fusión y División**: Combine múltiples flujos de PDF o divídalos en rangos de páginas específicos.
- **Integración con Tesseract OCR**: Genere archivos PDF con capacidad de búsqueda y extraiga capas de texto con precisión.
- **Censura de datos**: Busca correos electrónicos, teléfonos, IBAN y fechas mediante patrones, además de su propia lista de bloqueo, y elimina del PDF el texto marcado. [Compruebe usted mismo cada resultado](#redaction-check).
- **Superposición de Firma y Sellos**: Estampe firmas transparentes en PNG o distintivos de metadatos en las páginas seleccionadas.
- **Eliminación de Contraseña**: Desbloquee archivos protegidos con contraseña mediante `pikepdf` con protección de claves de sesión.
- **Transformación de Páginas**: Rotación no destructiva y destructiva, recorte de márgenes y reordenación de páginas.

### 🔄 Conversor Multiformato
- **Word ↔ PDF ↔ Markdown ↔ Texto Plano**: Transiciones fluidas y bidireccionales entre formatos de documentos.
- **Conversión de Imágenes**: PNG, JPG, ICO, WebP con preservación completa de transparencia alfa RGBA al convertir a PDF.
- **Reparación de Codificación**: Corrección automática de caracteres dañados (Mojibake) y restauración UTF-8 / Latin-1.

### 🛠️ Herramientas de Desarrollo y Productividad
- **Compilador de Python a EXE**: Interfaz de empaquetado PyInstaller con incrustación de iconos y detección de dependencias.
- **Generador de Licencias**: Creación estandarizada de licencias de código abierto.
- **Divisor de Código**: Separación limpia de archivos fuente Python con múltiples clases en unidades modulares.
- **Web Companion y Exportación de Espacio de Trabajo**: Exporte instantáneas de espacios de trabajo redactadas `dokuzen-workspace-v1.json` para visores PWA móviles.

### 🔒 Servicios en Segundo Plano y Empaquetado
- **Monitor de Privacidad**: Supervisión visual que alerta sobre la exposición de datos confidenciales.
- **Motor de Sincronización**: Asistente de sincronización local-first.
- **Media Brain**: Extracción e indexación integrada de recursos multimedia.
- **Puente para Windows Store**: Manifiesto de empaquetado MSIX y comprobaciones automáticas de preparación para publicación.

---

<a id="target-personas"></a>
## 🎯 Para quién es DokuZen

DokuZen es para quienes desean trabajar con documentos en su propio ordenador:

### `[PERSONA-01]` Documentos confidenciales
- **Situación:** No desea subir contratos, cartas o expedientes a un servicio PDF en línea.
- **Qué ofrece DokuZen:** Procesamiento en su propio ordenador sin derechos de administrador y la censura de datos como ayuda. Comprobar el resultado y cumplir requisitos legales como el RGPD sigue siendo su responsabilidad.

### `[PERSONA-02]` Trabajo de oficina
- **Situación:** Gestiona muchas facturas, formularios y cartas.
- **Qué ofrece DokuZen:** 22 herramientas en una ventana, vista previa de PDF, atajos de teclado (`Ctrl+I`, `Ctrl+F`, `Ctrl+P`), fusión por lotes y estampado de firmas.

### `[PERSONA-03]` Investigación y archivos
- **Situación:** Reúne artículos y escaneos y quiere volver a encontrarlos.
- **Qué ofrece DokuZen:** Reconocimiento de texto con Tesseract, temas con estado de lectura, reparación de caracteres dañados y exportación a Markdown y texto plano. El OCR comete errores; compare los pasajes importantes con el escaneo.

### `[PERSONA-04]` Automatización e integración
- **Situación:** Quiere procesar documentos con scripts en su propio equipo.
- **Qué ofrece DokuZen:** Parámetros de línea de comandos (`--import`, `--ocr`, `--redact`, `--merge`), un modo sin interfaz y un formato de exportación abierto (`dokuzen-workspace-v1.json`).

---

<a id="comparative-matrix"></a>
## ⚖️ Características de un vistazo

| Característica | DokuZen 1.0.2 |
|---|---|
| **INV-LOCAL-01: Procesamiento** | En su propio ordenador, sin función de subida |
| **INV-COST-02: Precio y licencia** | Gratuito, código abierto (AGPL-3.0-or-later) |
| **INV-PRIV-03: Censura de datos** | Elimina el texto marcado; [compruebe cada resultado](#redaction-check) |
| **INV-TOOL-04: Herramientas** | 22 utilidades en una aplicación |
| **INV-OCR-05: Reconocimiento de texto** | Tesseract (se instala por separado) |
| **INV-PERF-06: Motor PDF** | PyMuPDF |
| **INV-PLAT-07: Plataformas** | Windows, Linux, macOS |
| **INV-FMT-08: Formatos** | DOCX, PDF, Markdown, TXT, imágenes |
| **INV-SECR-09: Permisos** | Funciona sin derechos de administrador |
| **INV-ARCH-10: Exportación** | Formato abierto `dokuzen-workspace-v1.json` |

---

<a id="installation"></a>
## 🚀 Instalación y Guía Rápida

### Requisitos
- Python 3.10, 3.11, 3.12 o 3.13
- PySide6 >= 6.5.0
- Tesseract OCR (opcional, para funciones de reconocimiento óptico de texto)
- Dependencias indicadas en `requirements.txt` / `pyproject.toml`

### Instalación

```bash
# Clonar el repositorio
git clone https://github.com/doc-bricks/DokuZen.git
cd DokuZen

# Crear el entorno virtual
python -m venv venv
venv\Scripts\activate  # Windows
source venv/bin/activate  # Linux/macOS

# Instalar dependencias
pip install -r requirements.txt

# Iniciar DokuZen
python main.py
```

*Nota: En Windows también puede iniciarse directamente mediante `start.bat`.*

---

<a id="cli-entry-points"></a>
## 🖥️ Puntos de Entrada GUI-CLI y Automatización Headless

DokuZen proporciona parámetros de línea de comandos que inician la aplicación de escritorio y navegan de inmediato al flujo de trabajo deseado, así como un modo por lotes headless (`--headless` o `--batch`) para flujos desatendidos en servidores, scripts y agentes sin requerir servidor gráfico ni bucle de eventos Qt:

### Atajos de Inicio Directo en GUI
```bash
# Importar documentos directamente a la biblioteca
python main.py --import document.pdf notes.md

# Abrir documento de inmediato en el panel de vista previa
python main.py --open manual.pdf

# Iniciar diálogo de OCR con archivo precargado
python main.py --ocr scan.pdf

# Iniciar diálogo de redacción de datos sensibles
python main.py --redact contract.pdf

# Iniciar diálogo de fusión de PDF
python main.py --merge part1.pdf part2.pdf
```

### CLI Headless por Lotes (Automatización e Integración con Agentes)
```bash
# Fusión headless de PDF (múltiples archivos)
python main.py --headless --merge a.pdf b.pdf -o merged.pdf

# OCR headless a PDF con búsqueda o extracción de texto plano
python main.py --headless --ocr scan.pdf -o output.pdf --lang spa
python main.py --headless --ocr scan.pdf --ocr-format text -o extracted.txt

# Redacción headless con detección PII y lista negra personalizada
python main.py --headless --redact contract.pdf -o sanitized.pdf --sensitive-types iban email phone

# Inspección headless de metadatos y páginas de PDF (salida estructurada JSON)
python main.py --headless --info doc.pdf --json
```

> [!NOTE]
> **Límite de Automatización:** DokuZen admite tanto flujos interactivos de escritorio como procesamiento headless mediante `--headless`/`--batch`. Todas las operaciones se adhieren estrictamente a la invariante local-first y zero-egress (`INV-LOCAL-01`). Las APIs REST remotas permanecen intencionadamente no implementadas hasta que se justifiquen casos de uso remotos específicos y modelos de seguridad aprobados.

---

<a id="ecosystem"></a>
## 🌐 Ecosistema y Herramientas Hermanas

DokuZen se mantiene bajo el ecosistema **`doc-bricks`**, integrado en la familia de herramientas locales **`open-bricks`**:

| Repositorio | Propósito | Estado |
|---|---|---|
| [doc-bricks/DokuZen](https://github.com/doc-bricks/DokuZen) | Suite integral para gestión y tratamiento de documentos y PDF | Activo / 1.0.2 |
| [doc-bricks/CleanMarkdown](https://github.com/doc-bricks/CleanMarkdown) | Editor Markdown sin distracciones y exportador de PDF | Activo / 1.0.0 |
| [doc-bricks/FormularErstellen](https://github.com/doc-bricks/FormularErstellen) | Diseñador interactivo de formularios PDF y AcroForm | Activo / 1.5.0 |
| [doc-bricks/UniversalDocsGrabber](https://github.com/doc-bricks/UniversalDocsGrabber) | Descarga automática de documentos IMAP y visor PWA | Activo / 1.1.4 |
| [doc-bricks/PDFtoPDFocr](https://github.com/doc-bricks/PDFtoPDFocr) | Motor de conversión OCR y generación de PDF con búsqueda | Activo / 1.1.3 |
| [doc-bricks/DokuReader](https://github.com/doc-bricks/DokuReader) | Lector ligero multiformato de documentos | Activo / 1.0.0 |
| [doc-bricks/MediaBrain](https://github.com/doc-bricks/MediaBrain) | Extracción e indexación multiformato de recursos multimedia | Activo / 0.1.0 |
| [doc-bricks/TextBrain](https://github.com/doc-bricks/TextBrain) | Análisis y extracción de texto asistido por IA | Activo / 0.1.0 |
| [file-bricks/WinStorePackager](https://github.com/file-bricks/WinStorePackager) | Herramienta de empaquetado MSIX para Windows Store | Activo / 3.1.0 |
| [file-bricks/ProSync](https://github.com/file-bricks/ProSync) | Respaldo local y sincronización protegida con WAL | Activo / 3.2.1 |
| [file-bricks/ExplorerPro](https://github.com/file-bricks/ExplorerPro) | Gestor de archivos local-first con pestañas múltiples | Activo / 1.0.3 |
| [dev-bricks/DevCenter](https://github.com/dev-bricks/DevCenter) | Panel de productividad para desarrolladores | Activo / 1.0.0 |
| [open-bricks/.github](https://github.com/open-bricks/.github) | Organización coordinadora y estándares abiertos | Activo |

---

<a id="privacy-security"></a>
## 🔒 Invariantes de Privacidad y Seguridad

Así trata DokuZen sus documentos:

<a id="redaction-check"></a>
> [!WARNING]
> **Compruebe usted mismo cada archivo censurado antes de compartirlo.** DokuZen detecta correos electrónicos, teléfonos, IBAN y fechas mediante patrones, y nombres u otros términos solo si usted los añade a la lista de bloqueo. Puede pasar algo por alto, por ejemplo grafías poco habituales, texto dentro de imágenes o dibujos, escaneos sin capa de texto o escritura a mano. DokuZen elimina siempre el texto de los patrones de relleno, porque no se puede comprobar. La copia censurada ya no contiene marcadores, enlaces, archivos adjuntos, scripts, textos alternativos, nombres de capas ni título y autor, no está protegida con contraseña, y los campos de formulario y los comentarios pasan a ser contenido normal de la página. Abra el resultado, busque en él los términos sensibles y conserve el original. La decisión y la responsabilidad de compartir un documento son suyas.
>
> **¿Ha censurado archivos PDF con la versión 1.0.1 o anterior?** El texto censurado podía seguir siendo legible en objetos sobrantes del archivo, y el título y el autor permanecían en los metadatos. También podían quedar sin censurar campos de formulario, comentarios, enlaces, marcadores y términos de varias palabras. Vuelva a censurar esos archivos desde el original con una versión más reciente y no comparta los antiguos.


- **Procesamiento local (`INV-LOCAL-01`)**: Las operaciones con documentos, las conversiones y el OCR se ejecutan en su propio ordenador. DokuZen no tiene función de subida ni telemetría; una prueba busca módulos de red en el código fuente.
- **Modo de Usuario sin Privilegios (`INV-SECR-09`)**: DokuZen se ejecuta sin privilegios administrativos ni de root (`RunAsInvoker`).
- **Censura de datos (`INV-PRIV-03`)**: El texto encontrado y marcado se elimina de la página, no solo se cubre, y el archivo se reescribe sin objetos sobrantes, título ni autor. Lo que no se ha encontrado permanece en el archivo.
- **Archivos temporales**: Los archivos intermedios se eliminan al terminar cada operación.

Las directrices detalladas de seguridad se encuentran en [`SECURITY.md`](SECURITY.md).

---

<a id="verification-testing"></a>
## 🧪 Pruebas y Verificación

DokuZen mantiene una completa suite automatizada de pruebas que valida operaciones unitarias, diálogos gráficos, ciclos de cifrado PDF y paridad de metadatos:

```bash
# Ejecutar la suite de pruebas
python -m pytest

# Ejecutar pruebas de plataforma fuera de pantalla (smoke tests)
python tests/test_source_platform_smoke.py

# Ejecutar el validador de preparación para Windows Store
python tools/check_store_readiness.py

# Validar el contrato del paquete portable Linux (independiente del host)
python tools/build_linux_bundle.py --check

# Ejecutar la comprobación de linters
python -m ruff check .
```

---

<a id="keyboard-shortcuts"></a>
## ⌨️ Atajos de Teclado

| Atajo | Acción |
|---|---|
| `Ctrl+I` | Importar archivos en la categoría activa |
| `Ctrl+N` | Crear nuevo tema / categoría |
| `Ctrl+F` | Enfocar el filtro de búsqueda |
| `Ctrl+P` | Alternar panel de vista previa |
| `Ctrl+,` | Abrir diálogo de preferencias |
| `Ctrl+Shift+E` | Exportar instantánea de espacio de trabajo (`dokuzen-workspace-v1.json`) |
| `F5` | Actualizar índice de documentos |

---

<a id="windows-store"></a>
## 🪟 Empaquetado Windows Store y MSIX

DokuZen incluye la infraestructura completa de empaquetado para Microsoft Windows Store (MSIX):
- **Manifiesto**: `store_package/DokuZen/AppxManifest.xml` (`Geiger.DokuZen`, `runFullTrust`)
- **Recursos**: Capturas en resolución 1080p en `screenshots/store/` e iconos de alta resolución (44x44, 50x50, 150x150, 310x150, 310x310)
- **Validación**: Script automatizado de verificación previa mediante `tools/check_store_readiness.py`

La trazabilidad del empaquetado es explícita: el paquete activo `1.0.1.0` utiliza el nombre de ejecutable consolidado `DokuZen-Pro-1.0.0-win64.exe`. El manifiesto histórico en `store_package/DokuZen Pro/` no forma parte de la entrada activa; las comprobaciones se dirigen directamente a `store_package/DokuZen/AppxManifest.xml`.

---

<a id="linux-bundle"></a>
## 🐧 Paquete Portable Linux

DokuZen cuenta con una vía de empaquetado reproducible basada en PyInstaller (onedir) para Linux. Un flujo dedicado construye `DokuZen-1.0.2-linux-<arquitectura>.tar.gz` que incluye la aplicación, recursos gráficos, catálogo en seis idiomas, configuración, entrada de escritorio Freedesktop, metadatos AppStream, licencia y documentación bilingüe.

```bash
# Verificación de metadatos y contrato en cualquier host
python tools/build_linux_bundle.py --check

# Construcción efectiva del paquete en Linux
python tools/build_linux_bundle.py
```

Tesseract sigue siendo una dependencia externa opcional; DokuZen se inicia sin él, manteniéndose inactivas las funciones OCR hasta que se instale. Consulte [`packaging/linux/README.md`](packaging/linux/README.md) para las instrucciones de extracción y arranque.

---

<a id="workspace-export"></a>
## 📦 Exportación de Espacio de Trabajo Offline y PWA Móvil

DokuZen incorpora una función de exportación (`Ctrl+Shift+E` o **Archivo → Exportar Espacio de Trabajo...**) que genera una instantánea redactada y portable compatible con el esquema `dokuzen-workspace-v1`:

- **Qué se omite**: La exportación no contiene rutas absolutas ni contraseñas. Revise el archivo antes de compartirlo.
- **Estado Categórico Completo**: Preservación íntegra de temas de documentos, etiquetas, estados de lectura y tamaños de archivo en bytes.
- **Listo para Acompañante Móvil**: Diseñado para su carga en visores web progresivos (PWA) offline y archivos estáticos sin necesidad de servidores.

---

<a id="audit-transparency"></a>
## 📜 Registro de Auditoría y Descubrimiento

DokuZen mantiene total transparencia operativa en todas sus publicaciones y auditorías del ecosistema:
- **Inventario de Dependencias de Terceros**: Clasificación completa de licencias SPDX y delimitación de copyleft en [`THIRD_PARTY_LICENSES.txt`](THIRD_PARTY_LICENSES.txt) y [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md).
- **Historial de Versiones**: Registro cronológico de cambios en [`CHANGELOG.md`](CHANGELOG.md).

---

<a id="statutory-notice"></a>
## ⚖️ Aviso Legal y Exención de Responsabilidad (§ 521 BGB)

> [!IMPORTANT]
> **Limitación de responsabilidad por cesión gratuita de software (§ 521 BGB):**
> Dado que este software se proporciona de forma gratuita como software de código abierto, los autores y colaboradores solo responden por dolo o negligencia grave de conformidad con el artículo 521 del Código Civil alemán (Bürgerliches Gesetzbuch - BGB). El software se suministra "tal cual", sin garantía de ningún tipo, expresa o implícita. Compruebe todos los resultados (censura, OCR, conversión, archivos combinados) antes de utilizarlos o compartirlos y conserve los originales. DokuZen no sustituye el asesoramiento jurídico o de protección de datos ni certifica el cumplimiento de ninguna ley o norma.

---

<a id="license-third-party"></a>
## 📄 Licencia y Dependencias de Terceros

DokuZen se distribuye bajo la licencia **GNU Affero General Public License v3.0 o posterior ([AGPL-3.0-or-later](LICENSE))**. Las menciones de autoría, avisos de copyright y procedencia de código abierto están declaradas en [`NOTICE`](NOTICE).

Las librerías de terceros y los límites de copyleft en tiempo de ejecución están documentados en [`THIRD_PARTY_LICENSES.txt`](THIRD_PARTY_LICENSES.txt) y [`THIRD_PARTY_LICENSES.md`](THIRD_PARTY_LICENSES.md).
