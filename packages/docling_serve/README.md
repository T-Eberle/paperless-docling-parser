# pgx-docling-parser-serve

Remote converter for pgx-docling-parser using docling-serve API.

This package provides a remote document converter that uses the docling-serve API for document processing.

## Installation

Install this package directly from PyPI:

```bash
pip install pgx-docling-parser-serve
```

This will automatically install `pgx-docling-parser-core` as a dependency.

## Configuration

Configure the converter using environment variables:

- `PAPERLESS_DOCLING_SERVE_URL`: URL of the docling-serve instance (default: `http://docling-serve:5001`)
- `PAPERLESS_DOCLING_SERVE_TIMEOUT`: Maximum time for one conversion job in seconds (default: `300.0`)
- `PAPERLESS_DOCLING_PDF_CONVERSION_MODE`: Conversion mode - `easyocr`, `tesseract`, `granite_docling` or `granite_docling_v2` (default: `easyocr`)
- `PAPERLESS_DOCLING_VLM_PRESET`: VLM preset used by `granite_docling_v2` - `granite_docling_v2_500m` or `granite_docling_v2_2b` (default: `granite_docling_v2_500m`)

## How It Works

The converter uses docling's `DoclingServiceClient`, which submits an async conversion job to docling-serve, polls its status and fetches the result as a `DoclingDocument`. A job that takes longer than `PAPERLESS_DOCLING_SERVE_TIMEOUT` seconds fails.