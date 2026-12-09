"""Comunicación con Telegram mediante la Bot API (solo peticiones HTTP, sin librerías extra)."""
import json
import os

import requests

from . import config

LIMITE_MENSAJE = 4000          # Telegram acepta hasta 4096 caracteres por mensaje


def _url(metodo):
    if not config.TELEGRAM_BOT_TOKEN:
        raise RuntimeError("Falta TELEGRAM_BOT_TOKEN (créalo con @BotFather).")
    return f"https://api.telegram.org/bot{config.TELEGRAM_BOT_TOKEN}/{metodo}"


def enviar(chat_id, texto, teclado=None):
    """teclado: filas de botones, por ejemplo [["/menu", "/ayuda"]]. Cada botón envía su propio texto."""
    cuerpo = {"chat_id": chat_id, "text": texto[:LIMITE_MENSAJE]}
    if teclado:
        cuerpo["reply_markup"] = json.dumps({"keyboard": teclado, "resize_keyboard": True})
    respuesta = requests.post(_url("sendMessage"), data=cuerpo, timeout=20)
    datos = respuesta.json()
    if not datos.get("ok"):
        raise RuntimeError(f"Telegram rechazó el mensaje: {datos.get('description')}")
    return datos


def verificar_bot():
    """Devuelve el @usuario del bot o lanza un error claro si el token es inválido."""
    datos = requests.get(_url("getMe"), timeout=20).json()
    if not datos.get("ok"):
        raise RuntimeError("Token de Telegram inválido. Revísalo con @BotFather.")
    return datos["result"]["username"]


def preparar_polling():
    """Quita un webhook previo; si existe, getUpdates no funciona."""
    requests.get(_url("deleteWebhook"), timeout=20)


def obtener_mensajes(offset=None, espera=0):
    """Mensajes pendientes. Telegram los guarda hasta 24 h si nadie los lee."""
    parametros = {"timeout": espera}
    if offset is not None:
        parametros["offset"] = offset
    datos = requests.get(_url("getUpdates"), params=parametros, timeout=espera + 15).json()
    if not datos.get("ok"):
        raise RuntimeError(f"getUpdates falló: {datos.get('description')}")
    return datos["result"]


def confirmar_leidos(ultimo_update_id):
    """Marca como leídos todos los mensajes hasta ese id, para no procesarlos dos veces."""
    obtener_mensajes(offset=ultimo_update_id + 1)


def chat_autorizado(chat_id):
    """Si TELEGRAM_CHAT_ID está configurado, solo ese chat puede usar el bot."""
    return not config.TELEGRAM_CHAT_ID or str(chat_id) == config.TELEGRAM_CHAT_ID


def enviar_documento(chat_id, ruta, descripcion=""):
    with open(ruta, "rb") as archivo:
        datos = requests.post(_url("sendDocument"), data={"chat_id": chat_id, "caption": descripcion},
                              files={"document": (os.path.basename(ruta), archivo, "application/pdf")},
                              timeout=60).json()
    if not datos.get("ok"):
        raise RuntimeError(f"Telegram rechazó el documento: {datos.get('description')}")
    return datos


def registrar_menu(comandos):
    """Publica los comandos en el botón "Menú" de Telegram. Si falla, el bot sigue funcionando."""
    lista = [{"command": nombre, "description": texto} for nombre, texto in comandos.items()]
    try:
        for metodo, cuerpo in (("setMyCommands", {"commands": lista}),
                               ("setChatMenuButton", {"menu_button": {"type": "commands"}})):
            datos = requests.post(_url(metodo), json=cuerpo, timeout=20).json()
            if not datos.get("ok"):
                print(f"⚠️ No pude registrar el menú: {datos.get('description')}")
                return False
        return True
    except requests.RequestException as error:      # solo el tipo: el mensaje incluiría el token
        print(f"⚠️ No pude registrar el menú: {type(error).__name__}")
        return False
