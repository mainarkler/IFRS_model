"""Public MOEX ISS client."""
from datetime import datetime, timezone
from urllib.parse import urlencode
from urllib.request import Request, urlopen
import json

BASE = "https://iss.moex.com/iss"

def _get(path, params=None):
    query = dict(params or {})
    query.setdefault("iss.meta", "off")
    url = BASE + "/" + path.lstrip("/") + "?" + urlencode(query)
    req = Request(url, headers={"User-Agent": "IFRS-Analyzer-Desktop/0.6", "Accept": "application/json"})
    try:
        with urlopen(req, timeout=20) as response:
            return json.loads(response.read().decode("utf-8"))
    except Exception as exc:
        raise RuntimeError("Ошибка запроса MOEX ISS: " + str(exc)) from exc

def _rows(payload, section):
    block = payload.get(section, {})
    return [dict(zip(block.get("columns", []), row)) for row in block.get("data", [])]

def search_securities(query, limit=100):
    query = (query or "").strip()
    if len(query) < 3:
        raise ValueError("Введите не менее 3 символов для поиска MOEX.")
    payload = _get("securities.json", {"q": query, "limit": limit})
    result = []
    def norm(value):
        import re
        value = str(value or "").lower().replace("ё", "е")
        return re.sub(r"[^a-zа-я0-9]", "", value)
    expected = norm(query)
    for row in _rows(payload, "securities"):
        issuer_title = row.get("emitent_title") or ""
        actual = norm(issuer_title)
        if not actual or (actual != expected and expected not in actual and actual not in expected):
            continue
        board = str(row.get("primary_boardid") or row.get("marketprice_boardid") or "").upper()
        group = str(row.get("group") or "").lower()
        kind = str(row.get("type") or "").lower()
        if board.startswith("TQ") and ("OB" in board or "bond" in group or "облигац" in kind):
            market, label = "bonds", "Облигация"
        elif board.startswith("TQ") and ("shares" in group or "акц" in kind or board in ("TQBR", "TQBS")):
            market, label = "shares", "Акция"
        elif "bond" in group or "облигац" in kind:
            market, label = "bonds", "Облигация"
        elif "shares" in group or "акц" in kind:
            market, label = "shares", "Акция"
        else:
            continue
        secid = row.get("secid")
        if not secid:
            continue
        result.append({
            "secid": str(secid), "shortname": row.get("shortname") or row.get("name") or str(secid),
            "name": row.get("name") or row.get("shortname") or str(secid),
            "isin": row.get("isin"), "regnumber": row.get("regnumber"),
            "matdate": row.get("matdate"), "facevalue": row.get("facevalue"),
            "faceunit": row.get("faceunit"), "board": board or None,
            "market": market, "type_label": label, "source": "MOEX ISS",
            "emitent_inn": row.get("emitent_inn"), "emitent_title": row.get("emitent_title")
        })
    unique = {}
    for item in result:
        unique[(item["market"], item["secid"])] = item
    return list(unique.values())

def fetch_history(secid, market, board=None, date_from="2010-01-01", date_till=None):
    if market not in ("shares", "bonds"):
        raise ValueError("Поддерживаются только акции и облигации.")
    board = board or ("TQBR" if market == "shares" else "TQOB")
    params = {"from": date_from, "interval": 24, "start": 0}
    if date_till:
        params["till"] = date_till
    path = "engines/stock/markets/" + market + "/boards/" + board + "/securities/" + secid + "/candles.json"
    result = []
    while True:
        batch = _rows(_get(path, params), "candles")
        if not batch:
            break
        for row in batch:
            result.append({
                "Дата": row.get("begin"), "Цена открытия": row.get("open"),
                "Максимум": row.get("high"), "Минимум": row.get("low"),
                "Цена закрытия": row.get("close"), "Объём торгов": row.get("volume"),
                "Оборот": row.get("value"), "Источник": "MOEX ISS", "Тикер": secid,
                "Рынок": market, "Режим торгов": board,
                "Получено UTC": datetime.now(timezone.utc).isoformat()
            })
        if len(batch) < 500:
            break
        params["start"] += len(batch)
    if not result:
        raise ValueError("MOEX ISS не вернул историю для " + secid + " (" + market + "/" + board + ").")
    return result
