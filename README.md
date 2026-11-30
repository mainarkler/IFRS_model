# IFRS Analyzer Desktop — v0.3

Windows desktop starter built with Python and PySide6.

## Run on Windows

```bat
python -m venv .venv
.venv\Scripts\activate
python -m pip install --upgrade pip
pip install -r requirements.txt
python main.py
```

## What changed in v0.3

- PDF text is reconstructed into table-like rows using word/line coordinates from PyMuPDF.
- Labelled numeric facts are shown with period, currency, source scale, multiplier, normalized value, page and review status.
- The extractor avoids treating arbitrary prose numbers and note numbers as financial values.
- Currency detection no longer mistakes the issuer name `ЕвроТранс` for EUR.
- A document-level unit statement can be carried to continuation pages when those pages omit the unit header.
- Excel export now writes actual extracted values and source metadata instead of a list of unrelated numeric tokens.
- Image-only pages are explicitly flagged. OCR is still not integrated; these pages require OCR/manual review.

## Important limitations

- This is a deterministic first-pass table extractor, not a fully general IFRS parser. Always review extracted facts against the source PDF.
- Scanned/image-only pages are not OCR-processed. For the supplied EuroTrans report, PDF pages 4 and 5 are flagged; page 5 contains the balance sheet as an image.
- Debt components and some balance-sheet facts on image-only pages are not automatically populated into valuation inputs.
- Period labels for complex note tables may need manual confirmation.
- Market capitalization remains a manual input. Currency conversion, TTM, MOEX integration and a full NRV estimate are not implemented.
- Do not interpret missing values as zero. Incomplete valuation inputs must be supplied and checked manually.

## Core design

PDF extraction and classification produce auditable candidate facts. Valuation formulas remain deterministic Python functions. Each extracted fact retains the raw label/source text, PDF page, period, currency, unit scale, multiplier and review status.
