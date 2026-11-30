from pathlib import Path
from PySide6.QtCore import Qt, QThread, Signal
from PySide6.QtWidgets import (
    QMainWindow, QWidget, QFrame, QLabel, QPushButton, QVBoxLayout, QHBoxLayout,
    QStackedWidget, QFileDialog, QMessageBox, QTableWidget, QTableWidgetItem,
    QProgressBar, QDoubleSpinBox, QComboBox, QFormLayout, QHeaderView, QCheckBox
)
from config import OUTPUT_DIR
from core.pdf_parser import extract_pdf_pages, pdf_needs_ocr
from core.ifrs_classifier import find_candidates
from core.unit_normalizer import detect_unit
from exporters.excel_exporter import export_workbook
from valuation.nrv import calculate_nrv
from valuation.enterprise_value import calculate_ev
from valuation.pe_ratio import calculate_pe
from .theme import DARK_STYLE

class PdfWorker(QThread):
    finished_data = Signal(object, object, object)
    failed = Signal(str)
    def __init__(self, path):
        super().__init__()
        self.path = path
    def run(self):
        try:
            pages = extract_pdf_pages(self.path, ocr=True)
            candidates = find_candidates(pages, self.path)
            ocr_pages = pdf_needs_ocr(pages)
            self.finished_data.emit(pages, candidates, ocr_pages)
        except Exception as exc:
            self.failed.emit(str(exc))

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__()
        self.setWindowTitle("IFRS Analyzer")
        self.resize(1420, 900)
        self.setMinimumSize(1120, 720)
        self.setStyleSheet(DARK_STYLE)
        self.pages_data = []
        self.candidates = []
        self.current_pdf = None
        self._build_ui()

    def _build_ui(self):
        root = QWidget()
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        sidebar = QFrame()
        sidebar.setObjectName("Sidebar")
        sidebar.setFixedWidth(245)
        side = QVBoxLayout(sidebar)
        side.setContentsMargins(18, 24, 18, 20)
        side.setSpacing(10)
        brand = QLabel("IFRS Analyzer")
        brand.setObjectName("Brand")
        side.addWidget(brand)
        sub = QLabel("FINANCIAL RESEARCH WORKSPACE")
        sub.setObjectName("Muted")
        sub.setStyleSheet("font-size: 8pt; letter-spacing: 1px;")
        side.addWidget(sub)
        side.addSpacing(25)

        self.stack = QStackedWidget()
        nav_items = [("Overview", 0), ("Documents", 1), ("Extracted data", 2), ("Valuation", 3), ("Settings", 4)]
        self.nav_buttons = []
        for title, index in nav_items:
            btn = QPushButton(title)
            btn.setObjectName("Nav")
            btn.setCheckable(True)
            btn.clicked.connect(lambda checked=False, i=index: self.navigate(i))
            side.addWidget(btn)
            self.nav_buttons.append(btn)
        side.addStretch()
        version = QLabel("Desktop edition  •  v0.3")
        version.setObjectName("Muted")
        side.addWidget(version)

        self.stack.addWidget(self._overview_page())
        self.stack.addWidget(self._documents_page())
        self.stack.addWidget(self._data_page())
        self.stack.addWidget(self._valuation_page())
        self.stack.addWidget(self._settings_page())

        layout.addWidget(sidebar)
        content = QWidget()
        content_layout = QVBoxLayout(content)
        content_layout.setContentsMargins(30, 26, 30, 24)
        content_layout.addWidget(self.stack)
        layout.addWidget(content, 1)
        self.setCentralWidget(root)
        self.navigate(0)

    def panel(self, title, description=None):
        frame = QFrame()
        frame.setObjectName("Panel")
        lay = QVBoxLayout(frame)
        lay.setContentsMargins(18, 16, 18, 16)
        heading = QLabel(title)
        heading.setStyleSheet("font-size: 13pt; font-weight: 650;")
        lay.addWidget(heading)
        if description:
            d = QLabel(description)
            d.setObjectName("Muted")
            d.setWordWrap(True)
            lay.addWidget(d)
        return frame, lay

    def page_heading(self, title, subtitle):
        box = QWidget()
        lay = QVBoxLayout(box)
        lay.setContentsMargins(0, 0, 0, 14)
        title_lbl = QLabel(title)
        title_lbl.setObjectName("PageTitle")
        desc = QLabel(subtitle)
        desc.setObjectName("Muted")
        lay.addWidget(title_lbl)
        lay.addWidget(desc)
        return box

    def _overview_page(self):
        page = QWidget()
        lay = QVBoxLayout(page)
        lay.addWidget(self.page_heading("Overview", "Analyze IFRS reports and prepare valuation workbooks."))
        top = QHBoxLayout()
        p1, l1 = self.panel("01  Import report", "Load a PDF financial statement from your computer.")
        b = QPushButton("＋  Select PDF report")
        b.setObjectName("Primary")
        b.clicked.connect(self.choose_pdf)
        l1.addSpacing(10); l1.addWidget(b)
        self.overview_file = QLabel("No report selected")
        self.overview_file.setObjectName("Muted")
        l1.addWidget(self.overview_file)
        p2, l2 = self.panel("02  Processing status", "Extraction is local. Your PDF stays on this computer.")
        self.status_label = QLabel("Waiting for a document")
        self.status_label.setWordWrap(True)
        l2.addSpacing(10); l2.addWidget(self.status_label)
        top.addWidget(p1, 1); top.addWidget(p2, 1)
        lay.addLayout(top)
        self.progress = QProgressBar()
        self.progress.setRange(0, 1)
        self.progress.setValue(0)
        lay.addWidget(self.progress)
        p3, l3 = self.panel("Workflow", "The first desktop build extracts candidate rows. Human review is required before valuation.")
        for line in ["1. Import PDF report", "2. Review extracted financial facts and their source pages",
                     "3. Confirm currency, scale and reporting period", "4. Enter or import market capitalization",
                     "5. Export the valuation workbook"]:
            lbl = QLabel(line); lbl.setObjectName("Muted"); l3.addWidget(lbl)
        lay.addWidget(p3)
        lay.addStretch()
        return page

    def _documents_page(self):
        page = QWidget(); lay = QVBoxLayout(page)
        lay.addWidget(self.page_heading("Documents", "Manage the source report being analyzed."))
        panel, pl = self.panel("Source PDF", "Select a report. Text extraction runs locally.")
        row = QHBoxLayout()
        choose = QPushButton("Select PDF")
        choose.setObjectName("Primary")
        choose.clicked.connect(self.choose_pdf)
        row.addWidget(choose)
        self.doc_name = QLabel("No PDF loaded"); self.doc_name.setObjectName("Muted")
        row.addWidget(self.doc_name, 1)
        pl.addLayout(row)
        self.doc_info = QLabel("PDF metadata and page-level extraction diagnostics will appear here.")
        self.doc_info.setObjectName("Muted"); self.doc_info.setWordWrap(True)
        pl.addWidget(self.doc_info)
        lay.addWidget(panel); lay.addStretch()
        return page

    def _data_page(self):
        page = QWidget(); lay = QVBoxLayout(page)
        lay.addWidget(self.page_heading("Extracted data", "Candidate financial statement lines with PDF page references."))
        self.data_table = QTableWidget(0, 8)
        self.data_table.setHorizontalHeaderLabels(["Metric", "Extracted line", "Value", "Period", "Currency", "Unit", "PDF page", "Status"])
        self.data_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.Stretch)
        self.data_table.horizontalHeader().setSectionResizeMode(0, QHeaderView.ResizeToContents)
        self.data_table.horizontalHeader().setSectionResizeMode(2, QHeaderView.ResizeToContents)
        self.data_table.horizontalHeader().setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.data_table.horizontalHeader().setSectionResizeMode(4, QHeaderView.ResizeToContents)
        self.data_table.horizontalHeader().setSectionResizeMode(5, QHeaderView.ResizeToContents)
        self.data_table.horizontalHeader().setSectionResizeMode(6, QHeaderView.ResizeToContents)
        self.data_table.horizontalHeader().setSectionResizeMode(7, QHeaderView.ResizeToContents)
        lay.addWidget(self.data_table)
        return page

    def _valuation_page(self):
        page = QWidget(); lay = QVBoxLayout(page)
        lay.addWidget(self.page_heading("Valuation", "Enter market inputs and calculate core valuation metrics."))
        panel, pl = self.panel("Market valuation", "All monetary inputs must be entered in the same currency and base unit.")
        form = QFormLayout()
        self.currency = QComboBox(); self.currency.addItems(["RUB", "USD", "EUR", "CNY", "KZT", "Other"])
        self.market_cap = self._optional_spin()
        self.debt = self._optional_spin()
        self.cash = self._optional_spin()
        self.nci = self._optional_spin()
        self.preferred_equity = self._optional_spin()
        self.lease_liabilities = self._optional_spin()
        self.include_leases = QCheckBox("Include IFRS 16 lease liabilities in EV")
        self.net_income = QDoubleSpinBox(); self.net_income.setRange(-1e18, 1e18); self.net_income.setDecimals(2); self.net_income.setGroupSeparatorShown(True); self.net_income.setSpecialValueText("Not provided"); self.net_income.setValue(-1e18)
        form.addRow("Reporting / valuation currency", self.currency)
        form.addRow("Market capitalization", self.market_cap)
        form.addRow("Financial debt", self.debt)
        form.addRow("Cash and cash equivalents", self.cash)
        form.addRow("Non-controlling interests (enter 0 only if nil)", self.nci)
        form.addRow("Preferred equity (enter 0 only if nil)", self.preferred_equity)
        form.addRow("Lease liabilities (separate IFRS 16 balance)", self.lease_liabilities)
        form.addRow(self.include_leases)
        form.addRow("Net income attributable to parent", self.net_income)
        pl.addLayout(form)
        calc = QPushButton("Calculate EV and P/E"); calc.setObjectName("Primary"); calc.clicked.connect(self.calculate_valuation)
        pl.addWidget(calc)
        self.ev_result = QLabel("EV: —"); self.pe_result = QLabel("P/E: —")
        self.ev_result.setStyleSheet("font-size: 15pt; font-weight: 700;")
        self.pe_result.setStyleSheet("font-size: 15pt; font-weight: 700;")
        pl.addWidget(self.ev_result); pl.addWidget(self.pe_result)
        export_btn = QPushButton("Export valuation to Excel"); export_btn.setObjectName("Primary"); export_btn.clicked.connect(self.export_excel)
        pl.addWidget(export_btn)
        lay.addWidget(panel)

        nrv_panel, nl = self.panel("NRV — IAS 2", "Net realizable value = estimated selling price − costs to complete − costs to sell.")
        nrv_form = QFormLayout()
        self.selling_price = self._optional_spin()
        self.completion_cost = self._optional_spin()
        self.selling_cost = self._optional_spin()
        nrv_form.addRow("Estimated selling price", self.selling_price)
        nrv_form.addRow("Costs to complete", self.completion_cost)
        nrv_form.addRow("Costs to sell", self.selling_cost)
        nl.addLayout(nrv_form)
        nrv_btn = QPushButton("Calculate NRV"); nrv_btn.clicked.connect(self.calculate_nrv_value)
        nl.addWidget(nrv_btn)
        self.nrv_result = QLabel("NRV: —"); self.nrv_result.setStyleSheet("font-size: 15pt; font-weight: 700;")
        nl.addWidget(self.nrv_result)
        lay.addWidget(nrv_panel); lay.addStretch()
        return page

    def _settings_page(self):
        page = QWidget(); lay = QVBoxLayout(page)
        lay.addWidget(self.page_heading("Settings", "Local application preferences."))
        panel, pl = self.panel("Processing", "The initial desktop build runs without a cloud service.")
        pl.addWidget(QLabel("OCR: optional local Tesseract OCR for scanned pages; install Tesseract and rus/eng language packs."))
        pl.addWidget(QLabel("LLM extraction: planned; local model support can be added"))
        pl.addWidget(QLabel("Market data: manual input in this build; MOEX integration planned"))
        pl.addWidget(QLabel(f"Excel output folder: {OUTPUT_DIR}"))
        lay.addWidget(panel); lay.addStretch()
        return page

    def navigate(self, index):
        self.stack.setCurrentIndex(index)
        for i, btn in enumerate(self.nav_buttons):
            btn.setChecked(i == index)

    def choose_pdf(self):
        path, _ = QFileDialog.getOpenFileName(self, "Select IFRS PDF report", "", "PDF files (*.pdf)")
        if not path:
            return
        self.current_pdf = path
        self.overview_file.setText(Path(path).name)
        self.doc_name.setText(path)
        self.status_label.setText("Extracting text and identifying financial statement line candidates…")
        self.progress.setRange(0, 0)
        self.worker = PdfWorker(path)
        self.worker.finished_data.connect(self.on_pdf_processed)
        self.worker.failed.connect(self.on_pdf_failed)
        self.worker.start()

    def on_pdf_processed(self, pages, candidates, ocr_pages):
        self.pages_data, self.candidates = pages, candidates
        self.progress.setRange(0, 1); self.progress.setValue(1)
        self.status_label.setText(f"Completed: {len(pages)} pages, {len(candidates)} labelled numeric facts extracted. Review required before valuation.")
        note = f"Pages: {len(pages)}. Candidate rows: {len(candidates)}."
        if ocr_pages:
            note += " Pages still requiring OCR/manual review: " + ", ".join(map(str, ocr_pages)) + "."
        else:
            note += " No pages remain below the text-density threshold after extraction/OCR."
        self.doc_info.setText(note)
        self.data_table.setRowCount(len(candidates))
        for r, item in enumerate(candidates):
            values = [item.get("metric"), item.get("label_raw"), item.get("value"), item.get("period"),
                      item.get("currency"), item.get("unit"), str(item.get("page")), item.get("status")]
            for c, value in enumerate(values):
                self.data_table.setItem(r, c, QTableWidgetItem(str(value or "")))
        self.navigate(2)

    def on_pdf_failed(self, message):
        self.progress.setRange(0, 1); self.progress.setValue(0)
        self.status_label.setText("PDF processing failed.")
        QMessageBox.critical(self, "PDF processing error", message)

    @staticmethod
    def _optional_spin():
        spin = QDoubleSpinBox()
        spin.setRange(-1, 1e18)
        spin.setDecimals(2)
        spin.setGroupSeparatorShown(True)
        spin.setSpecialValueText("Not provided")
        spin.setValue(-1)
        return spin

    @staticmethod
    def _optional_value(spin):
        return None if spin.value() == spin.minimum() else spin.value()

    def calculate_valuation(self):
        try:
            ev = calculate_ev(self._optional_value(self.market_cap), self._optional_value(self.debt),
                self._optional_value(self.cash), nci=self._optional_value(self.nci),
                preferred_equity=self._optional_value(self.preferred_equity),
                lease_liabilities=self._optional_value(self.lease_liabilities),
                include_leases=self.include_leases.isChecked())
            self.ev_result.setText(f"EV: {ev:,.2f} {self.currency.currentText()}")
        except ValueError as exc:
            self.ev_result.setText(f"EV: не рассчитан — {exc}")
        pe = calculate_pe(self._optional_value(self.market_cap), self._optional_value(self.net_income))
        self.pe_result.setText(f"P/E: {pe:,.2f}x" if pe is not None else "P/E: не рассчитывается (прибыль ≤ 0 или нет данных)")

    def calculate_nrv_value(self):
        try:
            value = calculate_nrv(self._optional_value(self.selling_price),
                self._optional_value(self.completion_cost), self._optional_value(self.selling_cost))
            self.nrv_result.setText(f"NRV: {value:,.2f} {self.currency.currentText()}")
        except ValueError as exc:
            self.nrv_result.setText(f"NRV: не рассчитан — {exc}")

    def closeEvent(self, event):
        if hasattr(self, "worker") and self.worker.isRunning():
            self.worker.wait(2000)
        event.accept()

    def export_excel(self):
        if not self.candidates:
            QMessageBox.information(self, "No data", "Load a PDF and extract candidate rows first.")
            return
        path, _ = QFileDialog.getSaveFileName(self, "Save Excel workbook", str(OUTPUT_DIR / "IFRS_valuation.xlsx"), "Excel (*.xlsx)")
        if not path:
            return
        if not path.lower().endswith(".xlsx"):
            path += ".xlsx"
        input_values = {
            "Market capitalization": self._optional_value(self.market_cap),
            "Financial debt": self._optional_value(self.debt),
            "Cash and cash equivalents": self._optional_value(self.cash),
            "Non-controlling interests": self._optional_value(self.nci),
            "Preferred equity": self._optional_value(self.preferred_equity),
            "Lease liabilities": self._optional_value(self.lease_liabilities),
            "Include lease liabilities in EV? (1=yes, 0=no)": 1 if self.include_leases.isChecked() else 0,
            "Net income attributable to parent": self._optional_value(self.net_income),
            "Estimated selling price": self._optional_value(self.selling_price),
            "Costs to complete": self._optional_value(self.completion_cost),
            "Costs to sell": self._optional_value(self.selling_cost),
            "Currency": self.currency.currentText(),
        }
        export_workbook(path, self.candidates, pages=self.pages_data, input_values=input_values)
        QMessageBox.information(self, "Export complete", f"Excel workbook saved:\n{path}")
