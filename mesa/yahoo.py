"""Fuente de datos de Iris: Yahoo Finance, mediante la librería gratuita yfinance (no necesita llave)."""
import math
from datetime import datetime, timezone

FUENTE = "Yahoo Finance"


def simbolo_yahoo(ticker):
    """Yahoo escribe las clases de acciones con guion: BRK.B → BRK-B. Los mercados (.MX, .L) no cambian."""
    return ticker[:-2] + "-" + ticker[-1] if ticker.endswith((".A", ".B")) else ticker


def _accion(ticker):
    import yfinance                     # se importa aquí para que la simulación no lo necesite
    return yfinance.Ticker(simbolo_yahoo(ticker))


def _numero(valor, decimales=4):
    try:
        numero = float(valor)
    except (TypeError, ValueError):
        return None
    return round(numero, decimales) if math.isfinite(numero) else None


def _precios_diarios(accion):
    return accion.history(period="1y", auto_adjust=False).dropna(subset=["Close"])


def obtener_ficha(ticker):
    """Devuelve (ficha, consultas_usadas). Un dato no disponible queda en None; nunca se inventa."""
    accion, consultas = _accion(ticker), []
    try:
        info = accion.info or {}
        consultas.append("yfinance.info")
    except Exception:                   # a veces Yahoo limita esta consulta: seguimos con el historial
        info = {}

    precio = _numero(info.get("regularMarketPrice"))
    previo = _numero(info.get("regularMarketPreviousClose"))
    maximo, minimo = _numero(info.get("fiftyTwoWeekHigh")), _numero(info.get("fiftyTwoWeekLow"))
    momento = info.get("regularMarketTime")
    fecha = datetime.fromtimestamp(momento, timezone.utc).strftime("%Y-%m-%d %H:%M UTC") if momento else None

    moneda = info.get("currency")
    if precio is None:
        diario = _precios_diarios(accion)
        if diario.empty:
            raise LookupError(f"Yahoo Finance no devolvió precios para {ticker}")
        consultas.append("yfinance.history")
        precio = _numero(diario["Close"].iloc[-1])
        previo = _numero(diario["Close"].iloc[-2]) if len(diario) > 1 else None
        maximo, minimo = _numero(diario["High"].max()), _numero(diario["Low"].min())
        fecha = diario.index[-1].strftime("%Y-%m-%d")
        moneda = moneda or (accion.history_metadata or {}).get("currency")

    return {
        "ticker": ticker,
        "nombre": info.get("longName") or info.get("shortName") or ticker,
        "sector": info.get("sector"),
        "moneda": moneda,
        "precio": precio,
        "cambio_pct": round((precio / previo - 1) * 100, 2) if previo else None,
        "fecha_dato": fecha,
        "pe_ratio": _numero(info.get("trailingPE"), 2),
        "beta": _numero(info.get("beta"), 2),
        "max_52s": maximo,
        "min_52s": minimo,
        "cap_mercado": _numero(info.get("marketCap"), 0),
        "fuente": FUENTE,
    }, consultas


def obtener_historial(ticker):
    """Cierres diarios del último año para la gráfica del PDF: [(fecha, cierre), ...]."""
    return [(dia.strftime("%Y-%m-%d"), float(cierre)) for dia, cierre in _precios_diarios(_accion(ticker))["Close"].items()]
