"""MOEX ISS UI extension."""
import re
from PySide6.QtWidgets import QDockWidget, QWidget, QVBoxLayout, QHBoxLayout, QLabel, QLineEdit, QPushButton, QComboBox, QMessageBox
from PySide6.QtCore import Qt
from moex_iss import search_securities, fetch_history

def detect_issuer(pages):
    text = "\n".join((p.get("text") or "") for p in (pages or [])[:4])
    patterns = [
        r"(?im)^.{0,30}(?:Публичное акционерное общество|ПАО)\s+[^\n]{3,140}",
        r"(?im)^.{0,30}(?:Акционерное общество|АО)\s+[^\n]{3,140}",
        r"(?im)^.{0,30}(?:Public Joint Stock Company|PJSC|Joint Stock Company|JSC)\s+[^\n]{3,140}",
    ]
    for pattern in patterns:
        match = re.search(pattern, text)
        if match:
            return re.sub(r"\s+", " ", match.group(0)).strip(" .,:;")[:140]
    for line in text.splitlines():
        line = re.sub(r"\s+", " ", line).strip(" .,:;")
        if len(line) >= 5 and not re.search(r"(?i)(финансовая отч[её]тность|financial statements|содержание|contents|мсфо|ifrs)", line):
            return line[:140]
    return ""

def install(window_class):
    original_init = window_class.__init__
    original_pdf_done = window_class.pdf_done
    def init(self, *args, **kwargs):
        original_init(self, *args, **kwargs)
        dock = QDockWidget("MOEX ISS — поиск эмитента и рыночные данные", self)
        dock.setAllowedAreas(Qt.DockWidgetArea.BottomDockWidgetArea | Qt.DockWidgetArea.TopDockWidgetArea)
        root = QWidget()
        layout = QVBoxLayout(root)
        layout.addWidget(QLabel("Эмитент из отчёта — проверьте название перед поиском:"))
        row = QHBoxLayout()
        self.moex_issuer = QLineEdit()
        self.moex_issuer.setPlaceholderText("Название эмитента / ИНН")
        self.moex_search_button = QPushButton("Найти акции и облигации")
        self.moex_search_button.clicked.connect(lambda: search_for_issuer(self))
        row.addWidget(self.moex_issuer, 1)
        row.addWidget(self.moex_search_button)
        layout.addLayout(row)
        row = QHBoxLayout()
        self.moex_candidates = QComboBox()
        self.moex_candidates.setMinimumWidth(420)
        self.moex_fetch_button = QPushButton("Загрузить историю выбранной бумаги")
        self.moex_fetch_button.clicked.connect(lambda: load_selected_history(self))
        self.moex_debt_button = QPushButton("Добавить выпуск в публичный долг")
        self.moex_debt_button.clicked.connect(lambda: add_selected_debt(self))
        row.addWidget(self.moex_candidates, 1)
        row.addWidget(self.moex_fetch_button)
        row.addWidget(self.moex_debt_button)
        layout.addLayout(row)
        self.moex_status = QLabel("Публичный MOEX ISS. Проверяйте совпадение эмитента, ISIN и регистрационный номер.")
        self.moex_status.setWordWrap(True)
        layout.addWidget(self.moex_status)
        dock.setWidget(root)
        self.addDockWidget(Qt.DockWidgetArea.BottomDockWidgetArea, dock)
    window_class.__init__ = init
    def pdf_done(self, pages, facts, ocr):
        original_pdf_done(self, pages, facts, ocr)
        issuer = detect_issuer(pages)
        if issuer:
            self.moex_issuer.setText(issuer)
            search_for_issuer(self, quiet=True)
        else:
            self.moex_status.setText("Эмитент не распознан автоматически. Введите название или ИНН.")
    window_class.pdf_done = pdf_done

def search_for_issuer(window, quiet=False):
    query = window.moex_issuer.text().strip()
    if len(query) < 3:
        if not quiet:
            QMessageBox.information(window, "MOEX ISS", "Введите не менее 3 символов.")
        return
    window.moex_search_button.setEnabled(False)
    try:
        rows = search_securities(query)
        window.moex_candidates.clear()
        for item in rows:
            label = "{} · {} · {} · {}".format(item["type_label"], item["secid"], item["shortname"], item.get("isin") or "ISIN нет")
            window.moex_candidates.addItem(label, item)
        window.moex_status.setText("MOEX ISS: найдено инструментов — {}. Подтвердите эмитента и ISIN.".format(len(rows)))
        if not rows and not quiet:
            QMessageBox.information(window, "MOEX ISS", "Инструменты не найдены. Попробуйте краткое название или ИНН.")
    except Exception as exc:
        window.moex_status.setText(str(exc))
        if not quiet:
            QMessageBox.warning(window, "MOEX ISS", str(exc))
    finally:
        window.moex_search_button.setEnabled(True)

def load_selected_history(window):
    item = window.moex_candidates.currentData()
    if not item:
        QMessageBox.information(window, "MOEX ISS", "Сначала найдите и выберите инструмент.")
        return
    try:
        history = fetch_history(item["secid"], item["market"], item.get("board"))
        window.stock_rows = history
        window.ticker.setText(item["secid"])
        window.fill(window.stock_table, history, window.stock_cols)
        window.draw_stock_chart()
        window.stock_status.setText("Получено дневных наблюдений из MOEX ISS: {}.".format(len(history)))
        window.navigate(5)
    except Exception as exc:
        QMessageBox.warning(window, "MOEX ISS", str(exc))

def add_selected_debt(window):
    item = window.moex_candidates.currentData()
    if not item:
        QMessageBox.information(window, "MOEX ISS", "Сначала найдите инструмент.")
        return
    if item["market"] != "bonds":
        QMessageBox.information(window, "MOEX ISS", "Выбранный инструмент не является облигацией.")
        return
    window.debt_rows.append({
        "Тип": "Облигации", "Название": item.get("name") or item["shortname"],
        "ISIN / ID": item.get("isin") or item["secid"], "Дата погашения": item.get("matdate"),
        "Номинал": None, "Номинал одной бумаги": item.get("facevalue"), "Валюта": item.get("faceunit"),
        "Остаток долга": None, "Купон, %": None,
        "Источник": "MOEX ISS · подтверждено пользователем"
    })
    window.fill(window.debt_table, window.debt_rows, window.debt_cols)
    window.refresh_maturity()
    window.moex_status.setText("Выпуск добавлен. Номинал одной бумаги сохранён отдельно; совокупный остаток долга и купон не заполнены без подтверждённых данных.")
