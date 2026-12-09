from pathlib import Path
from datetime import datetime
import math
from PySide6.QtCore import QThread, Signal
from matplotlib.backends.backend_qtagg import FigureCanvasQTAgg as FigureCanvas
from matplotlib.figure import Figure
from PySide6.QtWidgets import (QMainWindow,QWidget,QFrame,QLabel,QPushButton,QVBoxLayout,QHBoxLayout,QStackedWidget,QFileDialog,QMessageBox,QTableWidget,QTableWidgetItem,QProgressBar,QLineEdit,QComboBox,QFormLayout,QHeaderView,QCheckBox)
from config import OUTPUT_DIR
from core.pdf_parser import extract_pdf_pages,pdf_needs_ocr
from core.ifrs_classifier import find_candidates
from exporters.data_exporter import export_all_xlsx,export_section_csv,read_tabular_file
from valuation.nrv import calculate_nrv
from valuation.enterprise_value import calculate_ev
from valuation.pe_ratio import calculate_pe
from market_data import fetch_yahoo_history
from .theme import DARK_STYLE

class PdfWorker(QThread):
    done=Signal(object,object,object); failed=Signal(str)
    def __init__(self,path): super().__init__(); self.path=path
    def run(self):
        try:
            pages=extract_pdf_pages(self.path,ocr=True)
            self.done.emit(pages,find_candidates(pages,self.path),pdf_needs_ocr(pages))
        except Exception as e: self.failed.emit(str(e))

class MainWindow(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle("IFRS Analyzer — финансовая аналитика"); self.resize(1450,920); self.setMinimumSize(1150,720); self.setStyleSheet(DARK_STYLE)
        self.pages_data=[]; self.candidates=[]; self.debt_rows=[]; self.stock_rows=[]; self.valuation_rows=[]; self.worker=None
        self._build()
    def panel(self,title,desc=""):
        f=QFrame(); f.setObjectName("Panel"); l=QVBoxLayout(f); h=QLabel(title); h.setStyleSheet("font-size:13pt;font-weight:650"); l.addWidget(h)
        if desc: d=QLabel(desc); d.setWordWrap(True); d.setObjectName("Muted"); l.addWidget(d)
        return f,l
    def heading(self,title,desc):
        w=QWidget(); l=QVBoxLayout(w); l.setContentsMargins(0,0,0,12); a=QLabel(title); a.setObjectName("PageTitle"); b=QLabel(desc); b.setObjectName("Muted"); b.setWordWrap(True); l.addWidget(a); l.addWidget(b); return w
    def _build(self):
        root=QWidget(); row=QHBoxLayout(root); row.setContentsMargins(0,0,0,0)
        side=QFrame(); side.setObjectName("Sidebar"); side.setFixedWidth(245); sl=QVBoxLayout(side); brand=QLabel("IFRS Analyzer"); brand.setObjectName("Brand"); sl.addWidget(brand); sl.addWidget(QLabel("АНАЛИЗ ФИНАНСОВОЙ ОТЧЁТНОСТИ"))
        self.stack=QStackedWidget(); self.nav=[]
        labels=["Главная","Документы","Извлечённые данные","Оценка бизнеса","Публичный долг","Акции и торги","Экспорт"]
        builders=[self.home_page,self.documents_page,self.facts_page,self.valuation_page,self.debt_page,self.stocks_page,self.export_page]
        for i,(name,fn) in enumerate(zip(labels,builders)):
            b=QPushButton(name); b.setObjectName("Nav"); b.setCheckable(True); b.clicked.connect(lambda checked=False,n=i:self.navigate(n)); sl.addWidget(b); self.nav.append(b); self.stack.addWidget(fn())
        sl.addStretch(); sl.addWidget(QLabel("Локальная обработка • v0.5"))
        content=QWidget(); cl=QVBoxLayout(content); cl.setContentsMargins(28,24,24,20); cl.addWidget(self.stack); row.addWidget(side); row.addWidget(content,1); self.setCentralWidget(root); self.navigate(0)
    def navigate(self,i):
        self.stack.setCurrentIndex(i)
        for n,b in enumerate(self.nav): b.setChecked(n==i)
    def table(self,cols):
        t=QTableWidget(0,len(cols)); t.setHorizontalHeaderLabels(cols); t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeToContents)
        if len(cols)>1:t.horizontalHeader().setSectionResizeMode(1,QHeaderView.Stretch)
        t.setAlternatingRowColors(True); return t
    def fill(self,t,rows,cols):
        t.setRowCount(len(rows))
        for i,r in enumerate(rows):
            for j,k in enumerate(cols):
                v=r.get(k); t.setItem(i,j,QTableWidgetItem("" if v is None else str(v)))
    def home_page(self):
        p=QWidget(); l=QVBoxLayout(p); l.addWidget(self.heading("Рабочее пространство","Загрузка отчётности, проверка данных, оценка и рыночные данные."))
        a,al=self.panel("Загрузить отчёт","PDF обрабатывается локально."); b=QPushButton("Выбрать PDF"); b.setObjectName("Primary"); b.clicked.connect(self.choose_pdf); al.addWidget(b); self.home_file=QLabel("Файл не выбран"); al.addWidget(self.home_file)
        c,cc=self.panel("Состояние проекта","Проверяйте извлечённые значения и источники."); self.status=QLabel("Ожидание документа"); self.status.setWordWrap(True); cc.addWidget(self.status)
        r=QHBoxLayout(); r.addWidget(a); r.addWidget(c); l.addLayout(r); self.progress=QProgressBar(); self.progress.setRange(0,1); l.addWidget(self.progress)
        x,xl=self.panel("Порядок работы")
        for s in ["1. Загрузите PDF и проверьте извлечённые данные.","2. Введите проверенные финансовые показатели в разделе оценки.","3. Импортируйте реестр облигаций и ЦФА.","4. Загрузите историю торгов по тикеру или из CSV.","5. Экспортируйте разделы в XLSX или CSV."]: xl.addWidget(QLabel(s))
        l.addWidget(x); l.addStretch(); return p
    def documents_page(self):
        p=QWidget(); l=QVBoxLayout(p); l.addWidget(self.heading("Документы","PDF, качество извлечения и OCR."))
        box,bl=self.panel("Исходный документ"); b=QPushButton("Открыть PDF"); b.clicked.connect(self.choose_pdf); bl.addWidget(b); self.doc_info=QLabel("Документ не загружен"); self.doc_info.setWordWrap(True); bl.addWidget(self.doc_info); l.addWidget(box); l.addStretch(); return p
    def facts_page(self):
        p=QWidget(); l=QVBoxLayout(p); l.addWidget(self.heading("Извлечённые данные","Все найденные кандидаты с периодом и ссылкой на страницу PDF."))
        cols=["Показатель","Строка отчёта","Значение","Период","Валюта","Единица","Множитель","Нормализованное значение","Страница","Статус","Источник"]
        self.fact_cols=cols; self.fact_table=self.table(cols); l.addWidget(self.fact_table)
        b=QPushButton("Экспортировать этот раздел в CSV"); b.clicked.connect(lambda:self.export_csv("Извлечённые данные",self.fact_rows())); l.addWidget(b); return p
    def edit(self,placeholder="Не заполнено"):
        w=QLineEdit(); w.setPlaceholderText(placeholder); w.setClearButtonEnabled(True); return w
    def valuation_page(self):
        p=QWidget(); l=QVBoxLayout(p); l.addWidget(self.heading("Оценка бизнеса","Все суммы должны быть в одной валюте и одном масштабе. Пустое поле — неизвестное значение, не ноль."))
        box,bl=self.panel("Enterprise Value и P/E","EV = капитализация + долг + NCI + привилегированный капитал − денежные средства. Аренда включается отдельно.")
        self.ev_fields={}; form=QFormLayout()
        for key,label in [("market_cap","Рыночная капитализация"),("debt","Финансовый долг без аренды"),("cash","Денежные средства"),("nci","NCI (0 только если подтверждён ноль)"),("preferred","Привилегированный капитал (0 если отсутствует)"),("leases","Обязательства по аренде IFRS 16"),("income","Прибыль для P/E")]:
            w=self.edit("Введите число"); self.ev_fields[key]=w; form.addRow(label,w)
        self.currency=QComboBox(); self.currency.addItems(["RUB","USD","EUR","CNY","KZT","Другая"]); form.addRow("Валюта",self.currency)
        self.include_leases=QCheckBox("Включать аренду в EV"); form.addRow(self.include_leases); bl.addLayout(form)
        calc=QPushButton("Рассчитать EV и P/E"); calc.setObjectName("Primary"); calc.clicked.connect(self.calculate_valuation); bl.addWidget(calc)
        self.ev_out=QLabel("EV: ожидает ввода"); self.pe_out=QLabel("P/E: ожидает ввода")
        for w in [self.ev_out,self.pe_out]:w.setWordWrap(True);w.setStyleSheet("font-size:14pt;font-weight:700");bl.addWidget(w)
        l.addWidget(box)
        n,nl=self.panel("NRV по IAS 2","Цена продажи − затраты на завершение − затраты на продажу.")
        self.nrv_fields={}; nf=QFormLayout()
        for k,label in [("price","Цена продажи"),("complete","Затраты на завершение"),("sell","Затраты на продажу"),("inventory","Балансовая стоимость запасов")]:
            w=self.edit("Введите сумму"); self.nrv_fields[k]=w; nf.addRow(label,w)
        nl.addLayout(nf); nb=QPushButton("Рассчитать NRV и списание"); nb.clicked.connect(self.calculate_nrv); nl.addWidget(nb); self.nrv_out=QLabel("NRV: ожидает ввода"); nl.addWidget(self.nrv_out); l.addWidget(n)
        ex=QPushButton("Экспорт оценки в CSV"); ex.clicked.connect(lambda:self.export_csv("Оценка",self.valuation_rows)); l.addWidget(ex); l.addStretch(); return p
    def debt_page(self):
        p=QWidget(); l=QVBoxLayout(p); l.addWidget(self.heading("Публичный долг","Отдельные реестры облигаций и ЦФА, график погашения по годам и валютам."))
        bar=QHBoxLayout()
        for title,kind in [("Импорт облигаций","Облигации"),("Импорт ЦФА","ЦФА")]:
            b=QPushButton(title+" CSV/XLSX"); b.clicked.connect(lambda checked=False,k=kind:self.import_debt(k)); bar.addWidget(b)
        l.addLayout(bar); self.debt_status=QLabel("Загрузите подготовленный реестр. Данные не генерируются автоматически."); l.addWidget(self.debt_status)
        self.debt_cols=["Тип","Название","ISIN / ID","Дата погашения","Номинал","Валюта","Остаток долга","Купон, %","Источник"]; self.debt_table=self.table(self.debt_cols); l.addWidget(self.debt_table)
        l.addWidget(QLabel("График погашения по годам и валютам"))
        self.debt_figure=Figure(figsize=(8,3)); self.debt_canvas=FigureCanvas(self.debt_figure); l.addWidget(self.debt_canvas)
        self.maturity_table=self.table(["Год","Валюта","Сумма","Выпусков"]); l.addWidget(self.maturity_table)
        b=QPushButton("Экспорт публичного долга в CSV"); b.clicked.connect(lambda:self.export_csv("Публичный долг",self.debt_rows)); l.addWidget(b); return p
    def stocks_page(self):
        p=QWidget(); l=QVBoxLayout(p); l.addWidget(self.heading("Акции и торги","История цены закрытия и объёма торгов. Загрузка через внешний провайдер или импорт файла."))
        bar=QHBoxLayout(); self.ticker=self.edit("Тикер, например SBER.ME или AAPL"); bar.addWidget(self.ticker); b=QPushButton("Загрузить историю"); b.clicked.connect(self.fetch_stocks); bar.addWidget(b); imp=QPushButton("Импорт CSV/XLSX"); imp.clicked.connect(self.import_stocks); bar.addWidget(imp); l.addLayout(bar)
        self.stock_status=QLabel("Котировки доступны при поддержке тикера внешним провайдером."); l.addWidget(self.stock_status)
        self.stock_cols=["Дата","Цена закрытия","Объём торгов","Источник","Тикер","Получено UTC"]; self.stock_figure=Figure(figsize=(8,3)); self.stock_canvas=FigureCanvas(self.stock_figure); l.addWidget(self.stock_canvas)
        self.stock_table=self.table(self.stock_cols); l.addWidget(self.stock_table)
        b=QPushButton("Экспорт акций в CSV"); b.clicked.connect(lambda:self.export_csv("Акции",self.stock_rows)); l.addWidget(b); return p
    def export_page(self):
        p=QWidget(); l=QVBoxLayout(p); l.addWidget(self.heading("Экспорт данных","Выгрузка всех доступных разделов в одну книгу или отдельного раздела в CSV."))
        box,bl=self.panel("Полный экспорт","Каждый раздел будет на отдельном листе Excel.")
        b=QPushButton("Экспортировать все вкладки в XLSX"); b.setObjectName("Primary"); b.clicked.connect(self.export_all); bl.addWidget(b); l.addWidget(box)
        n,nl=self.panel("Экспорт отдельных разделов","Выберите раздел для отдельного CSV-файла.")
        for title,key in [("Документы","Документы"),("Извлечённые данные","Извлечённые данные"),("Оценка бизнеса","Оценка"),("Публичный долг","Публичный долг"),("Акции и торги","Акции")]:
            b=QPushButton("Сохранить CSV: "+title); b.clicked.connect(lambda checked=False,k=key:self.export_csv(k,self.sections().get(k,[]))); nl.addWidget(b)
        l.addWidget(n); l.addStretch(); return p
    def choose_pdf(self):
        path,_=QFileDialog.getOpenFileName(self,"Выберите отчёт","","PDF (*.pdf)")
        if not path:return
        self.home_file.setText(Path(path).name); self.status.setText("Обработка PDF…"); self.progress.setRange(0,0)
        self.worker=PdfWorker(path); self.worker.done.connect(self.pdf_done); self.worker.failed.connect(self.pdf_failed); self.worker.start()
    def pdf_done(self,pages,facts,ocr):
        self.pages_data,self.candidates=pages,facts; self.progress.setRange(0,1); self.progress.setValue(1)
        self.status.setText(f"Страниц: {len(pages)}; найдено кандидатов: {len(facts)}; проверка обязательна.")
        self.doc_info.setText(f"Страниц: {len(pages)}; кандидатов: {len(facts)}; страницы для проверки OCR: {ocr}")
        self.fill(self.fact_table,self.fact_rows(),self.fact_cols); self.navigate(2)
    def pdf_failed(self,msg):
        self.progress.setRange(0,1); QMessageBox.critical(self,"Ошибка PDF",msg)
    def fact_rows(self):
        return [{"Показатель":x.get("metric"),"Строка отчёта":x.get("label_raw"),"Значение":x.get("value"),"Период":x.get("period"),"Валюта":x.get("currency"),"Единица":x.get("unit"),"Множитель":x.get("multiplier"),"Нормализованное значение":x.get("normalized_value"),"Страница":x.get("page"),"Статус":x.get("status"),"Источник":x.get("source_text")} for x in self.candidates]
    def num(self,w,label,required=False):
        s=w.text().strip().replace(" ","").replace(",",".")
        if not s:
            if required:raise ValueError("Заполните поле «"+label+"».")
            return None
        try:v=float(s)
        except ValueError:raise ValueError("Поле «"+label+"» должно содержать число.")
        if not math.isfinite(v):raise ValueError("Некорректное число: "+label)
        return v
    def calculate_valuation(self):
        try:
            f=self.ev_fields
            market=self.num(f["market_cap"],"Рыночная капитализация",True); debt=self.num(f["debt"],"Финансовый долг",True); cash=self.num(f["cash"],"Денежные средства",True)
            nci=self.num(f["nci"],"NCI",True); pref=self.num(f["preferred"],"Привилегированный капитал",True)
            leases=self.num(f["leases"],"Обязательства по аренде",self.include_leases.isChecked())
            ev=calculate_ev(market,debt,cash,nci=nci,preferred_equity=pref,lease_liabilities=leases,include_leases=self.include_leases.isChecked())
            self.ev_out.setText(f"EV: {ev:,.2f} {self.currency.currentText()}")
            income=self.num(f["income"],"Прибыль для P/E")
            pe=calculate_pe(market,income)
            self.pe_out.setText(f"P/E: {pe:,.2f}x" if pe is not None else "P/E не рассчитывается: нет положительной прибыли или капитализации.")
            self.valuation_rows=[{"Показатель":"EV","Значение":ev,"Валюта":self.currency.currentText()},{"Показатель":"P/E","Значение":float(pe) if pe is not None else None,"Валюта":"x"}]
        except ValueError as e:
            self.ev_out.setText("EV не рассчитан: "+str(e)); self.pe_out.setText("Проверьте обязательные поля."); QMessageBox.warning(self,"Недостаточно данных",str(e))
    def calculate_nrv(self):
        try:
            f=self.nrv_fields; v=calculate_nrv(self.num(f["price"],"Цена продажи",True),self.num(f["complete"],"Затраты на завершение",True),self.num(f["sell"],"Затраты на продажу",True))
            inv=self.num(f["inventory"],"Балансовая стоимость запасов")
            self.nrv_out.setText("NRV: "+format(v,",.2f")+(f"; списание: {max(inv-v,0):,.2f}" if inv is not None else "; укажите стоимость запасов для расчёта списания"))
            self.valuation_rows.append({"Показатель":"NRV","Значение":v,"Валюта":self.currency.currentText()})
        except ValueError as e:QMessageBox.warning(self,"Ошибка расчёта NRV",str(e))
    def import_debt(self,kind):
        path,_=QFileDialog.getOpenFileName(self,"Реестр "+kind,"","CSV/XLSX (*.csv *.xlsx)")
        if not path:return
        try:
            from exporters.data_exporter import read_tabular_file
            for x in read_tabular_file(path):
                self.debt_rows.append({"Тип":kind,"Название":x.get("Название",x.get("Name","")),"ISIN / ID":x.get("ISIN",x.get("ID","")),"Дата погашения":x.get("Дата погашения",x.get("Maturity","")),"Номинал":x.get("Номинал",x.get("Nominal","")),"Валюта":x.get("Валюта",x.get("Currency","")),"Остаток долга":x.get("Остаток долга",x.get("Outstanding","")),"Купон, %":x.get("Купон, %",x.get("Coupon","")),"Источник":Path(path).name})
            self.fill(self.debt_table,self.debt_rows,self.debt_cols); self.refresh_maturity()
        except Exception as e:QMessageBox.critical(self,"Ошибка импорта",str(e))
    def refresh_maturity(self):
        totals={}
        for r in self.debt_rows:
            raw=str(r.get("Дата погашения") or "")[:10]
            try:year=datetime.fromisoformat(raw).year
            except ValueError:
                try:year=int(raw[-4:])
                except ValueError:continue
            try:amount=float(str(r.get("Остаток долга") or r.get("Номинал") or "").replace(" ","").replace(",","."))
            except ValueError:continue
            key=(year,str(r.get("Валюта") or "не указана")); totals[key]=totals.get(key,[0,0]); totals[key][0]+=amount; totals[key][1]+=1
        rows=[{"Год":k[0],"Валюта":k[1],"Сумма":v[0],"Выпусков":v[1]} for k,v in sorted(totals.items())]
        self.fill(self.maturity_table,rows,["Год","Валюта","Сумма","Выпусков"])
        self.debt_figure.clear(); ax=self.debt_figure.add_subplot(111)
        currencies=sorted({k[1] for k in totals}); years=sorted({k[0] for k in totals})
        width=0.8/max(len(currencies),1)
        for idx,currency in enumerate(currencies):
            vals=[totals.get((year,currency),[0,0])[0] for year in years]
            ax.bar([y+(idx-(len(currencies)-1)/2)*width for y in range(len(years))],vals,width=width,label=currency)
        ax.set_xticks(range(len(years))); ax.set_xticklabels(years); ax.set_ylabel("Сумма погашения (номинал)")
        ax.set_title("Годовой график погашения"); ax.grid(axis="y",alpha=.25)
        if currencies: ax.legend()
        self.debt_figure.tight_layout(); self.debt_canvas.draw()
        self.debt_status.setText(f"Выпусков: {len(self.debt_rows)}. Суммы агрегированы по году и валюте.")
    def import_stocks(self):
        path,_=QFileDialog.getOpenFileName(self,"История торгов","","CSV/XLSX (*.csv *.xlsx)")
        if not path:return
        try:
            from exporters.data_exporter import read_tabular_file
            self.stock_rows=[{"Дата":r.get("Дата",r.get("Date")),"Цена закрытия":r.get("Цена закрытия",r.get("Close")),"Объём торгов":r.get("Объём торгов",r.get("Volume")),"Источник":Path(path).name,"Тикер":self.ticker.text(),"Получено UTC":""} for r in read_tabular_file(path)]
            self.fill(self.stock_table,self.stock_rows,self.stock_cols); self.draw_stock_chart(); self.stock_status.setText("Загружено строк: "+str(len(self.stock_rows)))
        except Exception as e:QMessageBox.critical(self,"Ошибка импорта",str(e))
    def fetch_stocks(self):
        ticker=self.ticker.text().strip()
        if not ticker:QMessageBox.information(self,"Тикер не указан","Введите тикер.");return
        try:
            self.stock_rows=fetch_yahoo_history(ticker); self.fill(self.stock_table,self.stock_rows,self.stock_cols); self.draw_stock_chart(); self.stock_status.setText("Получено наблюдений: "+str(len(self.stock_rows))+" • источник Yahoo Finance")
        except Exception as e:QMessageBox.warning(self,"Котировки недоступны",str(e))
    def draw_stock_chart(self):
        self.stock_figure.clear(); ax=self.stock_figure.add_subplot(111)
        rows=sorted(self.stock_rows,key=lambda r:str(r.get("Дата") or ""))
        dates=[]; prices=[]; volumes=[]
        for r in rows:
            try:
                dates.append(str(r.get("Дата",""))[:10]); prices.append(float(str(r.get("Цена закрытия")).replace(",","."))); volumes.append(float(str(r.get("Объём торгов") or 0).replace(",",".")))
            except (TypeError,ValueError): continue
        if dates:
            ax.plot(dates,prices,label="Цена закрытия"); ax.set_ylabel("Цена"); ax.tick_params(axis="x",labelrotation=45)
            ax2=ax.twinx(); ax2.bar(dates,volumes,alpha=.18,label="Объём"); ax2.set_ylabel("Объём торгов")
            ax.set_title("Динамика цены и объёма торгов"); ax.grid(alpha=.2); ax.legend(loc="upper left"); ax2.legend(loc="upper right")
        else: ax.text(.5,.5,"Нет числовых наблюдений для графика",ha="center",va="center")
        self.stock_figure.tight_layout(); self.stock_canvas.draw()
    def sections(self):
        return {"Документы":[{"Файл":self.home_file.text(),"Страниц":len(self.pages_data),"Извлечено фактов":len(self.candidates)}],"Извлечённые данные":self.fact_rows(),"Оценка":self.valuation_rows,"Публичный долг":self.debt_rows,"Погашение долга":[{k:self.maturity_table.item(i,j).text() if self.maturity_table.item(i,j) else "" for j,k in enumerate(["Год","Валюта","Сумма","Выпусков"])} for i in range(self.maturity_table.rowCount())],"Акции":self.stock_rows}
    def export_all(self):
        path,_=QFileDialog.getSaveFileName(self,"Экспорт всех разделов",str(OUTPUT_DIR/"IFRS_Analyzer.xlsx"),"Excel (*.xlsx)")
        if not path:return
        if not path.lower().endswith(".xlsx"):path+=".xlsx"
        try:export_all_xlsx(path,self.sections());QMessageBox.information(self,"Готово","Экспорт сохранён: "+path)
        except Exception as e:QMessageBox.critical(self,"Ошибка экспорта",str(e))
    def export_csv(self,name,rows):
        path,_=QFileDialog.getSaveFileName(self,"Экспорт раздела",str(OUTPUT_DIR/(name+".csv")),"CSV (*.csv)")
        if not path:return
        if not path.lower().endswith(".csv"):path+=".csv"
        try:export_section_csv(path,rows);QMessageBox.information(self,"Готово","Экспорт сохранён: "+path)
        except Exception as e:QMessageBox.critical(self,"Ошибка экспорта",str(e))
    def closeEvent(self,event):
        if self.worker and self.worker.isRunning():self.worker.wait(2000)
        event.accept()
