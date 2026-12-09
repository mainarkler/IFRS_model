from datetime import datetime,timezone

def fetch_yahoo_history(ticker,period="1y",interval="1d"):
    try:import yfinance as yf
    except ImportError as e:raise RuntimeError("Установите yfinance для загрузки рыночной истории.") from e
    frame=yf.Ticker(ticker.strip()).history(period=period,interval=interval,auto_adjust=False)
    if frame is None or frame.empty:raise ValueError("Провайдер не вернул данные. Проверьте тикер и доступность инструмента.")
    result=[]
    for stamp,row in frame.iterrows():
        close=row.get("Close");volume=row.get("Volume")
        result.append({"Дата":stamp.isoformat(),"Цена закрытия":float(close) if close is not None else None,"Объём торгов":int(volume) if volume is not None else None,"Источник":"Yahoo Finance","Тикер":ticker,"Получено UTC":datetime.now(timezone.utc).isoformat()})
    return result
