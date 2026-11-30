# IFRS Analyzer Desktop

Windows desktop application for local IFRS report analysis and valuation support. Python 3.11+, PySide6.

## Run on Windows

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

## Current functionality

- Local PDF text extraction and table-like row reconstruction with PyMuPDF.
- Optional local OCR for image-only pages using Tesseract + pytesseract + Pillow (Russian/English language packs must be installed separately).
- Candidate IFRS metric classification with source page, source label and unit metadata.
- Canonical financial fact model using Decimal and explicit review/approval status.
- SQLite project/document/fact persistence API in `core/project_store.py`.
- IAS 2 NRV and inventory write-down calculations with required inputs.
- EV calculation with explicit NCI/preferred-equity inputs and a separate, opt-in lease-liability adjustment.
- P/E is unavailable for missing or non-positive attributable earnings.
- Excel workbook with separate Inputs, formula-driven Valuation, Extracted Data, Units & Normalization and Checks sheets.
- Automated tests: `python -m pytest`.

## Important accounting and data controls

- Missing values are not zero. A zero must be explicitly confirmed by the analyst.
- NRV requires estimated selling price, costs to complete and costs to sell.
- EV requires market capitalization, financial debt, cash, NCI and preferred equity to be explicitly provided. Lease liabilities are separate and included only when the analyst opts in.
- P/E is not calculated when attributable earnings are zero, negative or missing.
- Facts must retain source file, PDF page, period, currency, unit scale and raw source text. Review candidate extractions before using them.
- No FX conversion, TTM construction or market data is inferred automatically.
- OCR requires a local Tesseract executable and the relevant language packs. OCR output must be checked against the PDF.

## Known limitations

This remains a deterministic first-pass extractor, not a fully general IFRS parser. Complex multi-column statements, note tables, rotated pages and scanned tables may require manual review. Camelot is included as a dependency for future table extraction integration; it is not yet wired into every extraction path. The current GUI still needs integration with project management, editable fact review and complete valuation-input provenance. A Windows executable build and validation against the EuroTrans 1H2026 control PDF have not yet been verified.

## Build Windows executable

Install dependencies and run `build_windows.bat`. PyInstaller writes the distributable into `dist/IFRSAnalyzer/` (one-folder build, including Qt runtime files).

## Test

```bash
python -m pytest -q
```
