"""
Unit tests for the DoclingConverter.

These tests require a running docling-serve instance.
Set the PAPERLESS_DOCLING_SERVE_URL environment variable to point to your instance.
Default: http://docling-serve:5001

To run the tests:
    uv run pytest

To run with a custom docling-serve URL:
    PAPERLESS_DOCLING_SERVE_URL=http://localhost:5001 uv run pytest
"""

import os
import pytest
from pathlib import Path
from unittest.mock import MagicMock, patch

from pgx_docling import PdfConversionMode
from pgx_docling_serve.serve import DoclingRemoteConverter, ParseError
from docling.datamodel.pipeline_options import ProcessingPipeline
from docling_core.types.doc.document import DoclingDocument


@pytest.fixture
def sample_pdf():
    """Get the path to the sample PDF file."""
    pdf_path = Path(__file__).parent / "sample_lorem_ipsum.pdf"

    if not pdf_path.exists():
        pytest.skip(f"Sample PDF not found at {pdf_path}")

    return pdf_path


@pytest.fixture(autouse=True)
def _restore_env(monkeypatch):
    """Undo env var changes made by a test (monkeypatch restores them)."""
    for name in (
        "PAPERLESS_DOCLING_PDF_CONVERSION_MODE",
        "PAPERLESS_DOCLING_OCR_LANGUAGE",
        "PAPERLESS_DOCLING_VLM_PRESET",
    ):
        if name in os.environ:
            monkeypatch.setenv(name, os.environ[name])
        else:
            monkeypatch.delenv(name, raising=False)


@pytest.fixture
def converter():
    """Create a DoclingRemoteConverter instance."""
    return DoclingRemoteConverter()


class TestDoclingConverter:
    """Unit tests for DoclingConverter — no server required."""

    def test_converter_initialization(self, converter):
        """Test that the converter initializes correctly."""
        assert converter is not None
        assert converter.base_url is not None
        assert converter.timeout > 0
        assert isinstance(converter.pdf_conversion_mode, PdfConversionMode)

    def test_environment_variables(self):
        """Test that environment variables are read correctly."""
        converter = DoclingRemoteConverter()
        assert converter.base_url == os.environ.get(
            "PAPERLESS_DOCLING_SERVE_URL",
            "http://docling-serve:5001"
        ).rstrip("/")
        assert converter.timeout == float(os.environ.get(
            "PAPERLESS_DOCLING_SERVE_TIMEOUT",
            "300.0"
        ))

    def test_conversion_mode_initialization(self, converter):
        """Test that conversion mode is initialized correctly."""
        assert isinstance(converter.pdf_conversion_mode, PdfConversionMode)
        assert converter.pdf_conversion_mode in [
            PdfConversionMode.EASYOCR,
            PdfConversionMode.TESSERACT,
            PdfConversionMode.GRANITE_DOCLING,
            PdfConversionMode.GRANITE_DOCLING_V2,
        ]
        print(f"\nConverter initialized with mode: {converter.pdf_conversion_mode.value}")

    def test_granite_docling_v2_mode_from_env(self, monkeypatch):
        """granite_docling_v2 is a valid conversion mode."""
        monkeypatch.setenv("PAPERLESS_DOCLING_PDF_CONVERSION_MODE", "granite_docling_v2")
        converter = DoclingRemoteConverter()
        assert converter.pdf_conversion_mode == PdfConversionMode.GRANITE_DOCLING_V2

    def test_convert_dispatches_granite_docling_v2(self, monkeypatch, sample_pdf):
        """convert() routes granite_docling_v2 to convert_granite_docling_v2()."""
        monkeypatch.setenv("PAPERLESS_DOCLING_PDF_CONVERSION_MODE", "granite_docling_v2")
        converter = DoclingRemoteConverter()
        mock_doc = MagicMock(spec=DoclingDocument)
        with patch.object(converter, "convert_granite_docling_v2", return_value=mock_doc) as m:
            assert converter.convert(sample_pdf) is mock_doc
        m.assert_called_once_with(sample_pdf)

    def test_granite_docling_v2_uses_default_preset(self, converter, sample_pdf):
        """granite_docling_v2 requests the VLM pipeline with the 500m v2 preset."""
        with patch.object(converter, "_convert") as mock_internal:
            converter.convert_granite_docling_v2(sample_pdf)
        options = mock_internal.call_args[0][1]
        assert options.pipeline == ProcessingPipeline.VLM
        assert options.vlm_pipeline_preset == "granite_docling_v2_500m"

    def test_granite_docling_v2_preset_from_env(self, monkeypatch, converter, sample_pdf):
        """PAPERLESS_DOCLING_VLM_PRESET selects another v2 model."""
        monkeypatch.setenv("PAPERLESS_DOCLING_VLM_PRESET", "granite_docling_v2_2b")
        with patch.object(converter, "_convert") as mock_internal:
            converter.convert_granite_docling_v2(sample_pdf)
        assert mock_internal.call_args[0][1].vlm_pipeline_preset == "granite_docling_v2_2b"

    def test_granite_docling_v1_uses_v1_preset(self, converter, sample_pdf):
        """granite_docling keeps the original Granite Docling model."""
        with patch.object(converter, "_convert") as mock_internal:
            converter.convert_granite_docling(sample_pdf)
        options = mock_internal.call_args[0][1]
        assert options.pipeline == ProcessingPipeline.VLM
        assert options.vlm_pipeline_preset == "granite_docling"

    def test_unreachable_server_raises_parse_error(self, monkeypatch, sample_pdf):
        """A server that cannot be reached surfaces as ParseError."""
        monkeypatch.setenv("PAPERLESS_DOCLING_SERVE_URL", "http://127.0.0.1:9")
        monkeypatch.setenv("PAPERLESS_DOCLING_SERVE_TIMEOUT", "5")
        converter = DoclingRemoteConverter()
        with pytest.raises(ParseError):
            converter.convert_easyocr(sample_pdf)


class TestDoclingConverterIntegration:
    """Integration tests that require a running docling-serve instance."""

    @pytest.mark.integration
    def test_full_conversion_workflow(self, converter, sample_pdf):
        """Test the complete conversion workflow using the default (easyocr) mode."""
        result = converter.convert(sample_pdf)

        assert isinstance(result, DoclingDocument)
        assert result.name is not None
        assert hasattr(result, 'body')
        assert hasattr(result, 'pages')

        print(f"\nFull workflow test completed successfully")
        print(f"Document: {result.name}")
        print(f"Original file: {sample_pdf.name}")
        print(f"Pages: {len(result.pages) if result.pages else 0}")

    @pytest.mark.integration
    def test_tesseract_conversion(self, monkeypatch, sample_pdf):
        """Test conversion using the Tesseract OCR preset."""
        monkeypatch.setenv("PAPERLESS_DOCLING_PDF_CONVERSION_MODE", "tesseract")
        # Tesseract uses 3-letter ISO 639-2 language codes (e.g. "eng")
        monkeypatch.setenv("PAPERLESS_DOCLING_OCR_LANGUAGE", "eng")

        converter = DoclingRemoteConverter()
        assert converter.pdf_conversion_mode == PdfConversionMode.TESSERACT

        result = converter.convert(sample_pdf)

        assert isinstance(result, DoclingDocument)
        assert result.name is not None

        print(f"\nTesseract conversion test completed successfully")
        print(f"Document: {result.name}")
        print(f"Pages: {len(result.pages) if result.pages else 0}")

    @pytest.mark.integration
    def test_granite_docling_conversion(self, monkeypatch, sample_pdf):
        """Test conversion using the Granite Docling VLM pipeline."""
        monkeypatch.setenv("PAPERLESS_DOCLING_PDF_CONVERSION_MODE", "granite_docling")

        converter = DoclingRemoteConverter()
        assert converter.pdf_conversion_mode == PdfConversionMode.GRANITE_DOCLING

        result = converter.convert(sample_pdf)

        assert isinstance(result, DoclingDocument)
        assert result.name is not None
        assert hasattr(result, 'body')
        assert hasattr(result, 'pages')

        print(f"\nGranite Docling VLM conversion test completed successfully")
        print(f"Document: {result.name}")
        print(f"Pages: {len(result.pages) if result.pages else 0}")
        print(f"Pipeline used: VLM (Vision-Language Model)")

    @pytest.mark.integration
    def test_granite_docling_v2_conversion(self, monkeypatch, sample_pdf):
        """Test conversion using the Granite Docling v2 VLM pipeline."""
        monkeypatch.setenv("PAPERLESS_DOCLING_PDF_CONVERSION_MODE", "granite_docling_v2")

        converter = DoclingRemoteConverter()
        assert converter.pdf_conversion_mode == PdfConversionMode.GRANITE_DOCLING_V2

        result = converter.convert(sample_pdf)

        assert isinstance(result, DoclingDocument)
        assert len(result.export_to_markdown()) > 0


if __name__ == "__main__":
    pytest.main([__file__, "-v", "-s"])
