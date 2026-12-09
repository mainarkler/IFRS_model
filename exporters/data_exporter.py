import csv
from pathlib import Path
from openpyxl import Workbook
from openpyxl.styles import Font,PatternFill
from openpyxl.utils import get_column_letter

def export_all_xlsx(path,sections):
    wb=Workbook(); wb.remove(wb.active)
    for name,rows in sections.items():
        rows=list(rows or []); ws=wb.create_sheet(str(name)[:31] or "Данные")
        headers=list(rows[0].keys()) if rows else ["Нет данных"]; ws.append(headers)
        for r in rows:ws.append([r.get(k) for k in headers])
        ws.freeze_panes="A2"; ws.auto_filter.ref=ws.dimensions
        for c in ws[1]:c.font=Font(bold=True,color="FFFFFF");c.fill=PatternFill("solid",fgColor="24415F")
        for col in ws.columns:ws.column_dimensions[get_column_letter(col[0].column)].width=min(max(14,max(len(str(c.value or "")) for c in col)+2),48)
    if not wb.sheetnames:wb.create_sheet("Нет данных")
    wb.save(path);return path

def export_section_csv(path,rows):
    rows=list(rows or []); headers=list(rows[0].keys()) if rows else ["Нет данных"]
    with open(path,"w",newline="",encoding="utf-8-sig") as f:
        w=csv.DictWriter(f,fieldnames=headers,extrasaction="ignore",delimiter=";");w.writeheader();w.writerows(rows)
    return path

def read_tabular_file(path):
    path=Path(path)
    if path.suffix.lower()==".csv":
        for enc in ("utf-8-sig","cp1251"):
            try:
                with open(path,encoding=enc,newline="") as f:
                    sample=f.read(4096);f.seek(0)
                    try:d=csv.Sniffer().sniff(sample,delimiters=";,\t")
                    except csv.Error:d=csv.excel
                    return list(csv.DictReader(f,dialect=d))
            except UnicodeDecodeError:continue
        raise ValueError("Не удалось определить кодировку CSV")
    from openpyxl import load_workbook
    values=list(load_workbook(path,data_only=True,read_only=True).active.values)
    if not values:return []
    headers=[str(x or "").strip() for x in values[0]]
    return [dict(zip(headers,r)) for r in values[1:] if any(x is not None for x in r)]
