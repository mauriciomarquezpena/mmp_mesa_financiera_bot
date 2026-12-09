"""Menú y comandos de Telegram (lo comparten el bot continuo y GitHub Actions)."""
from . import config
from .agentes import DESCARGO, agente_recolector
from .pipeline import normalizar_ticker, pipeline
from .telegram_io import chat_autorizado, enviar, enviar_documento

# Estos comandos aparecen en el botón "Menú" de Telegram (los registra telegram_io.registrar_menu)
COMANDOS = {
    "analiza": "Análisis completo con nota y PDF",
    "precio": "Precio rápido, sin usar Claude",
    "pdf": "Solo el reporte en PDF",
    "menu": "Mostrar los botones",
    "ayuda": "Cómo usar el bot",
}
CON_TICKER = ("analiza", "precio", "pdf")

AYUDA = ("🤖 Mesa Financiera de 3 agentes\n\n"
         "/analiza AAPL → nota y reporte PDF\n"
         "/precio AAPL → precio rápido\n"
         "/pdf AAPL → solo el reporte PDF\n"
         "/menu → botones\n\n"
         "Puedes usar cualquier ticker de Yahoo Finance: MSFT, WALMEX.MX, BTC-USD.\n"
         "Batuta dirige: Iris (datos de Yahoo Finance) → Euler (análisis) → Vera (nota).")


def teclado_menu():
    """Una fila de botones por ticker favorito. Cada botón escribe el comando por ti."""
    filas = [[f"/{comando} {ticker}" for comando in CON_TICKER] for ticker in config.TICKERS_MENU]
    return filas + [["/menu", "/ayuda"]]


def teclado_tickers(comando):
    botones = [f"/{comando} {ticker}" for ticker in config.TICKERS_MENU]
    return [botones[i:i + 2] for i in range(0, len(botones), 2)] + [["/menu"]]


def interpretar(texto):
    """'/pdf@mi_bot aapl' → ('pdf', 'aapl')."""
    partes = (texto or "").split()
    if not partes or not partes[0].startswith("/"):
        return "", ""
    return partes[0][1:].split("@")[0].lower(), partes[1] if len(partes) > 1 else ""


def texto_precio(ficha):
    cambio = "sin dato" if ficha["cambio_pct"] is None else f"{ficha['cambio_pct']:+.2f} %"
    return (f"💵 {ficha['ticker']} · {ficha['nombre']}\n"
            f"Precio: {ficha['precio']:,.2f} {ficha.get('moneda') or ''}\n"
            f"Cambio del día: {cambio}\n"
            f"Fecha del dato: {ficha['fecha_dato']}\n"
            f"Fuente: {ficha['fuente']}\n\n{DESCARGO}")


def atender(mensaje):
    """Procesa un mensaje de Telegram. Devuelve el resultado del pipeline o None."""
    chat_id = mensaje["chat"]["id"]
    if not chat_autorizado(chat_id):
        enviar(chat_id, "Este bot es privado.")
        return None

    comando, argumento = interpretar(mensaje.get("text"))
    if comando in ("menu", "start"):
        enviar(chat_id, "📋 Menú de la Mesa Financiera\nToca un botón o escribe un comando con otro ticker, "
                        "por ejemplo: /analiza TSLA", teclado=teclado_menu())
        return None
    if comando not in CON_TICKER:
        enviar(chat_id, AYUDA, teclado=teclado_menu())
        return None
    if not argumento:                              # tocó el comando en el botón "Menú", que no lleva ticker
        enviar(chat_id, f"¿De qué acción? Toca una opción o escribe /{comando} y el ticker.",
               teclado=teclado_tickers(comando))
        return None

    try:
        ticker = normalizar_ticker(argumento)
    except ValueError:
        enviar(chat_id, f"Escribe un ticker válido. Ejemplo: /{comando} MSFT")
        return None

    try:
        if comando == "precio":
            enviar(chat_id, texto_precio(agente_recolector(ticker)[0]))
            return None
        if comando == "pdf":
            enviar(chat_id, f"📄 Preparando el PDF de {ticker}…")
            resultado = pipeline(ticker, avisar=lambda t: None)
        else:
            resultado = pipeline(ticker, avisar=lambda t: enviar(chat_id, t))
            enviar(chat_id, resultado["entrega_3_nota"])
        entregar_pdf(chat_id, resultado)
        return resultado
    except Exception as error:
        enviar(chat_id, f"⚠️ No pude completar el pedido ({type(error).__name__}). "
                        "Revisa llaves y saldo, o intenta en unos minutos.")
        raise


def entregar_pdf(chat_id, resultado):
    if resultado["archivo_pdf"]:
        enviar_documento(chat_id, resultado["archivo_pdf"], f"📄 Reporte de {resultado['ticker']}. {DESCARGO}")
    else:
        enviar(chat_id, "⚠️ El análisis terminó, pero no pude crear el PDF.")
