"""Public internet and MOEX ISS search for issuer and securities."""
from html.parser import HTMLParser
from urllib.parse import urlencode, urlparse, parse_qs, unquote
from urllib.request import Request, urlopen
import re
from moex_iss import search_securities

class _DDGParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.items=[]
        self.current=None
        self.last_item=None
        self.capture_title=False
        self.capture_snippet=False
    def handle_starttag(self,tag,attrs):
        attrs=dict(attrs); cls=attrs.get("class","")
        if tag=="a" and "result__a" in cls:
            self.current={"url":attrs.get("href",""),"title":"","snippet":""}
            self.capture_title=True
        elif tag in ("a","div") and "result__snippet" in cls:
            self.last_item=self.items[-1] if self.items else self.current
            self.capture_snippet=self.last_item is not None
    def handle_data(self,data):
        if self.capture_title and self.current is not None:
            self.current["title"]+=data
        elif self.capture_snippet and self.last_item is not None:
            self.last_item["snippet"]+=data
    def handle_endtag(self,tag):
        if tag=="a" and self.capture_title and self.current is not None:
            self.current["title"]=re.sub(r"\s+"," ",self.current["title"]).strip()
            self.items.append(self.current)
            self.last_item=self.current
            self.current=None
            self.capture_title=False
        elif tag=="div" and self.capture_snippet:
            self.capture_snippet=False

def _real_url(value):
    if value.startswith("//"): value="https:"+value
    parsed=urlparse(value)
    if "duckduckgo.com" in parsed.netloc and parsed.path.startswith("/l/"):
        target=parse_qs(parsed.query).get("uddg",[])
        if target: return unquote(target[0])
    return value

def web_search(query,limit=15):
    query=(query or "").strip()
    if len(query)<2: raise ValueError("Введите название эмитента, ИНН, тикер или ISIN.")
    request_url="https://html.duckduckgo.com/html/?"+urlencode({"q":query})
    req=Request(request_url,headers={"User-Agent":"Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/123 Safari/537.36","Accept-Language":"ru,en;q=0.8"})
    try:
        with urlopen(req,timeout=18) as response: html=response.read().decode("utf-8","replace")
    except Exception as exc:
        raise RuntimeError("Поиск в интернете недоступен: "+str(exc))
    parser=_DDGParser(); parser.feed(html)
    rows=[]; seen=set()
    for item in parser.items:
        url=_real_url(item.get("url","")); title=item.get("title","")
        if not title or not url.startswith(("http://","https://")) or url in seen: continue
        seen.add(url); host=urlparse(url).netloc.lower().removeprefix("www.")
        rows.append({"Категория":"Интернет","Название":title,"Описание":re.sub(r"\s+"," ",item.get("snippet","")).strip() or "Откройте источник для проверки содержания.","Источник":host,"URL":url,"Поисковый запрос":query})
        if len(rows)>=limit: break
    if not rows: raise RuntimeError("Поисковая система не вернула результатов. Попробуйте ИНН, короткое название или проверьте подключение к интернету.")
    return rows

def search_issuer_everywhere(query):
    query=(query or "").strip()
    if len(query)<2: raise ValueError("Введите название эмитента, ИНН, тикер или ISIN.")
    variants=[query,query+" акции облигации ISIN",query+" облигации ЦФА погашение купон",query+" раскрытие информации финансовая отчетность"]
    all_rows=[]; seen=set(); errors=[]
    for term in variants:
        try:
            for row in web_search(term,limit=8):
                if row["URL"] not in seen: seen.add(row["URL"]); all_rows.append(row)
        except Exception as exc: errors.append(str(exc))
    securities=[]; moex_error=None
    try: securities=search_securities(query,limit=100)
    except Exception as exc: moex_error=str(exc)
    if not all_rows and not securities:
        details="; ".join(errors+([moex_error] if moex_error else []))
        raise RuntimeError(details or "Ничего не найдено.")
    return {"web":all_rows,"securities":securities,"warnings":errors+([moex_error] if moex_error else [])}

def detect_issuer(pages):
    text="\n".join((p.get("text") or "") for p in (pages or [])[:5])
    patterns=[
        r"(?im)(?:Публичное акционерное общество|ПАО)\s*[«\"]?([^»\"\n]{3,100})",
        r"(?im)(?:Акционерное общество|АО)\s*[«\"]?([^»\"\n]{3,100})",
        r"(?im)(?:Public Joint Stock Company|PJSC)\s+([^\n]{3,100})",
    ]
    for pattern in patterns:
        match=re.search(pattern,text)
        if match:
            name=re.sub(r"\s+"," ",match.group(1)).strip(" .,:;»\"")
            if name and not re.search(r"(?i)(финансовая|financial|отч[её]тность|statements)",name): return name[:100]
    return ""
