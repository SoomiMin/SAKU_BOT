import os, re, discord, asyncio, requests, time, json, unicodedata, copy
from discord.ext import commands
from bs4 import BeautifulSoup
from datetime import datetime, timedelta
from google.oauth2 import service_account
from googleapiclient.discovery import build
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from google.auth.transport.requests import Request
from dotenv import load_dotenv
from google.oauth2.credentials import Credentials
from typing import Optional, Dict, Any, List
from urllib.parse import urlparse, urlunparse, quote
from discord.ext import commands, tasks
from googleapiclient.errors import HttpError
import traceback
from PIL import Image, ImageDraw, ImageFont, ImageFilter
import io
import aiohttp
from telethon import TelegramClient
from telethon.sessions import StringSession
from telethon.tl.functions.messages import CreateForumTopicRequest
from telethon.tl.types import MessageService, MessageActionTopicCreate
from playwright.sync_api import sync_playwright, TimeoutError as PlaywrightTimeoutError
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from googleapiclient.http import MediaIoBaseDownload, MediaFileUpload, MediaIoBaseUpload
from contextlib import asynccontextmanager
from io import BytesIO

# 💖 Editado por Rami
load_dotenv()
TOKEN = os.getenv("DISCORD_TOKEN")
GUILD_IDS = [int(x.strip()) for x in os.getenv("GUILD_IDS", "").split(",") if x.strip()]

intents = discord.Intents.default()
intents.message_content = True
bot = commands.Bot(command_prefix="!", intents=intents)

CATH_EXECUTOR = ThreadPoolExecutor(
    max_workers=1,
    thread_name_prefix="Catharsis"
)

_cath_pw = None
_cath_browser = None
_cath_page = None


def obtener_pagina_cath():
    """
    Mantiene un único navegador y una única pestaña para Catharsis.

    IMPORTANTE:
    Esta función debe ejecutarse siempre desde CATH_EXECUTOR,
    para que Playwright trabaje desde el mismo hilo.
    """
    global _cath_pw, _cath_browser, _cath_page

    navegador_conectado = False

    if _cath_browser is not None:
        try:
            navegador_conectado = _cath_browser.is_connected()
        except Exception:
            navegador_conectado = False

    # Si el navegador se cerró o se desconectó, reconstruirlo.
    if not navegador_conectado:
        if _cath_browser is not None:
            try:
                _cath_browser.close()
            except Exception:
                pass

        _cath_browser = None
        _cath_page = None

        if _cath_pw is not None:
            try:
                _cath_pw.stop()
            except Exception:
                pass

            _cath_pw = None

        _cath_pw = sync_playwright().start()
        _cath_browser = _cath_pw.chromium.launch(headless=True)
        _cath_page = _cath_browser.new_page()

        print("🌸 CATHARSIS: navegador persistente iniciado.")

    # Si solo se cerró la pestaña, crear otra en el mismo navegador.
    elif _cath_page is None or _cath_page.is_closed():
        _cath_page = _cath_browser.new_page()
        print("🌸 CATHARSIS: pestaña reconstruida.")

    return _cath_page

# - SISTEMA DE PERMISOS
CANALES_COMANDOS = {
    "trad": [1314958804856733788, 1462211348380389426],
    "clean": [1314959202749251687, 1462211348380389426],
    "type": [1314958959378956338, 1462211348380389426],
    "check": [1470647289860063263],
    "update": [1440464661031157940],
    "asset": [1484531526581620868],
    "tyclean": [1577485946608156682, 1462211348380389426],
}

ROLES_COMANDOS = {
    "upraw": [1479178635327045702, 1357527939226533920],
    "table": [1470647289860063263, 1357527939226533920],
    "gen": [1470647289860063263, 1357527939226533920],
    "status": [1470647289860063263, 1357527939226533920],
    "ficha": [1470647289860063263, 1357527939226533920],
    "acmin": [1357527939226533920],
}

CANALES_REGISTRO = {
    "regis-trad": [1314989167851343963], 
    "regis-clean": [1420511464090898535],
    "regis-type": [1420511546874003614],
    "regis-tyclean": [1577488108897837217],
}

ROLES_INDIVIDUALES = {
    "admin_": [1357527939226533920], 
    "qc_": [1463686138689622250],
    "newbie_": [1483529826253148201],
    "ed_": [1314992379480113163], 
    "ed_manga_": [1485736975964311756],
    "tr_jap_": [1482883229072621680],
    "tr_ing_manga_": [1485736815406223411],
    "tr_kr_": [1314991067342442497],
    "tr_ing_": [1314992105742925906],
    "tr_indo_": [1314991988306612235],
    "cl_": [1314992238979321867],
    "cl_manga_": [1485736296205914112],
    "tc-manhwa": [1573748477937197066],
    "tc-manga" : [1569049020742115409],
}

CORREOS_AUTORIZADOS_ASSIST = {
    "vbriana355@gmail.com",
    "soulferre1995@gmail.com",
    "bibimoon.zxc@gmail.com",
    "brian65225356@gmail.com",
    "janis-leori@listener-break.iam.gserviceaccount.com",
}

# — Configuración de la hoja
SPREADSHEET_ID = os.getenv("SPREADSHEET_ID")
SHEET_NAME = os.getenv("SHEET_NAME")
SHEET_NAME2 = os.getenv("SHEET_NAME2")
SHEET_NAME3 = os.getenv("SHEET_NAME3")
SHEET_NAME4 = os.getenv("SHEET_NAME4")
ROL_NEWBIE = 1483529826253148201
PROJECT_COVERS_CHANNEL_ID = 1451574623064821771
NANI_ASSIST_CHANNEL_ID = 1567409556919816252
SAKU_RUSH_CHANNEL_ID = 1569918178224775269
TELEGRAM_API_ID = int(os.getenv("TELEGRAM_API_ID"))
TELEGRAM_API_HASH = os.getenv("TELEGRAM_API_HASH")
TELEGRAM_GRUPO_ID = int(os.getenv("TELEGRAM_GRUPO_ID"))
TELEGRAM_SESSION = os.getenv("TELEGRAM_SESSION")
CATH_API_KEY = os.getenv("CATH_API_KEY", "")
CAPI_API_KEY = os.getenv("CAPI_API_KEY", "")
ultimo_calendario_run = None

# — Crear credenciales de servicio
SERVICE_ACCOUNT_FILE = "service_account.json"
creds = service_account.Credentials.from_service_account_file(
    SERVICE_ACCOUNT_FILE,
    scopes=[
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]
)

# — Crear cliente de Sheets
sheet_service = build("sheets", "v4", credentials=creds)
sheet = sheet_service.spreadsheets()

# Funciones de Saku-COMMS
def canal_permitido(nombre_comando):
    async def predicate(ctx):
        canales = CANALES_COMANDOS.get(nombre_comando, [])
        if not canales:
            return True
        if ctx.channel.id not in canales:
            await ctx.send("🌸 Lo siento amor, no puedes usar este comando aquí.")
            return False
        return True
    return commands.check(predicate)
    
def rol_permitido(nombre_comando):
    async def predicate(ctx):
        roles = ROLES_COMANDOS.get(nombre_comando, [])
        if not roles:
            return True

        if not any(role.id in roles for role in ctx.author.roles):
            await ctx.send("🌸 No puedes usar este comando ya que no tienes el rol adecuado, cielito.")
            return False
        return True
    return commands.check(predicate)

# Funciones de Saku_Registra
async def buscar_hilo(canal, nombre_hilo):
    for thread in canal.threads:
        if thread.name.upper() == nombre_hilo.upper():
            return thread

    async for thread in canal.archived_threads(limit=50):
        if thread.name.upper() == nombre_hilo.upper():
            return thread
    return None

async def obtener_o_crear_hilo(canal, nombre):
    hilo = await buscar_hilo(canal, nombre)
    if hilo:
        return hilo
    hilo = await canal.create_thread(
        name=nombre,
        type=discord.ChannelType.public_thread
    )
    return hilo

async def crear_registro_base(hilo):
    texto = "📒 REGISTRO\n\n"
    for i in range(100):
        texto += f"> {i:02d} --\n"
    mensaje = await hilo.send(texto)
    await mensaje.pin()
    return mensaje

async def obtener_registro(hilo):
    async for m in hilo.history(limit=10):
        if m.author == bot.user and "00 --" in m.content:
            return m
    return await crear_registro_base(hilo)

# Funciones de Saku_Status
def barra(valor: str, ancho=40):
    if not valor or valor in ["N/A", "0"]:
        return ""
    try:
        v = int(valor)
    except ValueError:
        return ""
    completos = v // 2          # cada █ vale 2
    medio = v % 2               # sobra 1 → |
    barras = "█" * completos
    if medio:
        barras += "|"
    return barras.ljust(ancho)

def recortar_proyecto(nombre):
    nombre = nombre.strip()

    if not nombre:
        return nombre

    if nombre.startswith("#"):
        partes = nombre.split("-", 1)
        if len(partes) > 1:
            numero = partes[0]
            resto = partes[1].split("-")[0]
            return f"{numero}-{resto}"
        return nombre
    else:
        return nombre.split("-")[0]

# Funciones de Saku_Asigna 
# Memoria temporal para todos los procesos
assignments: Dict[int, Dict[str, Any]] = {}
# Estructura:
# assignments[message_id] = {
#     "fila": fila_index,
#     "proceso": "TRAD" | "CLEAN" | "TYPE",
#     "hoja": SHEET_NAME3
# }
# 🔒 Locks y cooldowns
assign_lock = asyncio.Lock()
reaction_lock = asyncio.Lock()
REACTION_COOLDOWN = 2  # segundos
ASSIGN_COOLDOWN = 30  #seugndos
last_assign_time = 0
DRIVE_COOLDOWN = 45  # segundos
last_drive_time = 0
ASSIST_PROCESS_LOCK = asyncio.Lock()
RUSH_PROCESS_LOCK = asyncio.Lock()

@bot.event
async def on_reaction_add(reaction, user):
    if user.bot:
        return
    locked = False
    try:
        await reaction_lock.acquire()
        locked = True
        try:
            emoji_map = {
                "🟡": ("TRAD", 4, 14),   # E, O
                "🔵": ("CLEAN", 5, 15), # F, P
                "🟣": ("TYPE", 6, 16),  # G, Q
                "🟠": ("TYCLEAN", [5, 6], [15, 16]), #F/P, G/Q
            }
            emoji = str(reaction.emoji)
            if emoji not in emoji_map:
                return
            proceso, col_status, col_id = emoji_map[emoji]
            msg_id = reaction.message.id
            print(f"[REACTION] {proceso} msg {msg_id} por {user.id}")
            # --- Buscar en memoria ---
            mem = assignments.get(msg_id)
            now_ts = datetime.utcnow().timestamp()
            # Si existe en memoria, validar expiración
            if mem and now_ts - mem["timestamp"] > 300:
                assignments.pop(msg_id, None)
                mem = None
            # 🔥 SI NO EXISTE (o expiró), buscar SIEMPRE en Sheets
            if not mem:
                print("[FALLBACK] Buscando en Sheets...")
                mem = buscar_en_sheets_por_message_id(msg_id, proceso)
                if not mem:
                    print("[FALLBACK] No encontrado en Sheets")
                    return
                mem["timestamp"] = now_ts
                assignments[msg_id] = mem
            # Validar proceso
            if mem["proceso"] != proceso:
                return
            fila = mem["fila"]
            hoja = mem["hoja"]
            # ACTUALIZACIÓN DE ESTADOS E IDs
            if proceso == "TYCLEAN":
                # Actualización conjunta: CLEAN + TYPE
                sheet.values().batchUpdate(
                    spreadsheetId=SPREADSHEET_ID,
                    body={
                        "valueInputOption": "RAW",
                        "data": [
                            {
                                "range": f"{hoja}!F{fila}:G{fila}",
                                "values": [["COMPLETADO", "COMPLETADO"]]
                            },
                            {
                                "range": f"{hoja}!P{fila}:Q{fila}",
                                "values": [["", ""]]
                            }
                        ]
                    }
                ).execute()
            else:
                # Procesos individuales existentes
                sheet.values().update(
                    spreadsheetId=SPREADSHEET_ID,
                    range=f"{hoja}!{chr(65+col_status)}{fila}",
                    valueInputOption="RAW",
                    body={"values": [["COMPLETADO"]]}
                ).execute()
                sheet.values().update(
                    spreadsheetId=SPREADSHEET_ID,
                    range=f"{hoja}!{chr(65+col_id)}{fila}",
                    valueInputOption="RAW",
                    body={"values": [[""]]}
                ).execute()
            try:
                lineas = reaction.message.content.splitlines()
                # Conservar encabezado y proyecto
                encabezado = lineas[0] if lineas else ""
                proyecto = lineas[1] if len(lineas) > 1 else ""
                if proceso == "TYPE":
                    nuevo_contenido = (
                        f"{encabezado}\n"
                        f"{proyecto}\n"
                        f"Capítulo completado, pasa a QC.\n"
                    )
                elif proceso == "TYCLEAN":
                    nuevo_contenido = (
                        f"{encabezado}\n"
                        f"{proyecto}\n"
                        f"🧹 Limpieza y edición completadas. "
                        f"El capítulo pasa a QC 💖"
                    )
                else:
                    nuevo_contenido = (
                        f"{encabezado}\n"
                        f"{proyecto}\n"
                        f"Rol completado, actualizado en tabla."
                    )
                await reaction.message.edit(content=nuevo_contenido)
            except Exception:
                traceback.print_exc()
                await reaction.message.channel.send(
                    f"✨ <@{user.id}> completó {proceso}.\n"
                    f"El capítulo ha sido añadido al proceso de QC 💖"
                )
            # --- Eliminar de memoria ---
            assignments.pop(msg_id, None)
            print(f"[MEMORY] Eliminado msg {msg_id}")
        except Exception as e:
            print("[REACTION ERROR]")
            traceback.print_exc()
    finally:
        if locked:
            await asyncio.sleep(REACTION_COOLDOWN)
            reaction_lock.release()
def buscar_en_sheets_por_message_id(msg_id: int, proceso: str):
    try:
        emoji_map = {
            "TRAD": [14],
            "CLEAN": [15],
            "TYPE": [16],
            "TYCLEAN": [15, 16],
        }
        if proceso not in emoji_map:
            return None
        indices = emoji_map[proceso]
        data = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME3}!A:X"
        ).execute()
        rows = data.get("values", [])
        for idx, original_row in enumerate(rows, start=1):
            row = original_row + [""] * 30
            for id_index in indices:
                if str(row[id_index]).strip() == str(msg_id):
                    return {
                        "fila": idx,
                        "proceso": proceso,
                        "hoja": SHEET_NAME3
                    }
    except Exception as e:
        print(f"[FALLBACK ERROR] {e}")
        traceback.print_exc()
    return None
async def check_assign_cooldown(ctx) -> bool:
    global last_assign_time
    now = time.time()
    remaining = ASSIGN_COOLDOWN - (now - last_assign_time)
    if remaining > 0:
        await ctx.send(
            f"⏳ El asignador está procesando otra solicitud.\n"
            f"Por favor intenta de nuevo en **{int(remaining)} segundos** 💖"
        )
        return False
    return True
async def check_drive_cooldown(ctx) -> bool:
    global last_drive_time
    now = time.time()
    remaining = DRIVE_COOLDOWN - (now - last_drive_time)
    if remaining > 0:
        await ctx.send(
            f"⏳ SAKU_BOT está revisando otro proyecto por el momento.\n"
            f"Por favor intenta de nuevo en **{int(remaining)} segundos** 💖"
        )
        return False
    return True
PROCESS_CONFIG = {
    "TRAD": {
        "status_col": 4,      # E
        "time_col": 18,       # S
        "user_col": 11,       # L
        "msg_col": 14,        # O
        "channel_col": 21,    # V
        "emoji": "🟡",
        "interval_hours": 2
    },
    "CLEAN": {
        "status_col": 5,      # F
        "time_col": 19,       # T
        "user_col": 12,       # M
        "msg_col": 15,        # P
        "channel_col": 22,    # W
        "emoji": "🔵",
        "interval_hours": 2
    },
    "TYPE": {
        "status_col": 6,      # G
        "time_col": 20,       # U
        "user_col": 13,       # N
        "msg_col": 16,        # Q
        "channel_col": 23,    # X
        "emoji": "🟣",
        "interval_hours": 2
    },
    "TYCLEAN": {
        "status_col": 5,      # F
        "time_col": 19,       # T
        "user_col": 12,       # M
        "msg_col": 15,        # P
        "channel_col": 22,    # W
        "emoji": "🟠",
        "interval_hours": 2
    }
}

def format_cap(cap):
    if cap.is_integer():
        return str(int(cap))
    return str(cap)

async def contar_caps_usuario(user_id: int, proceso: str) -> int:
    hoja = SHEET_NAME3
    data = sheet.values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{hoja}!A:N"
    ).execute()

    rows = data.get("values", [])

    count = 0

    # Columnas según proceso
    col_map = {
        "TRAD": 11,   # L
        "CLEAN": 12,  # M
        "TYPE": 13,    # N
        "TYCLEAN": 12  #M porque es lo mismo entre M/N
    }

    col_index = col_map.get(proceso)
    for i in range(1, len(rows)):
        row = rows[i] + [""] * 14
        usuario = str(row[col_index]).strip()

        if str(user_id) in usuario:
            count += 1

    return count

def obtener_mensaje_newbie(progreso: int) -> str:
    mensajes = {
        1: "🥚 ¡Eres un huevito apenas rompiendo el cascarón, tú puedes!",
        2: "🐣 ¡Si pudiste con el primero, puedes con este, sigue adelante!",
        3: "🌱 ¡Ya en ombliguito del proceso, vámonos!",
        4: "🔥 ¡Mira cuán lejos has llegado, sigue firme!",
        5: "🎓 ¡Ya estás listo para dejar el nido, soy lloros!"
    }
    return mensajes.get(progreso, "")
        
@tasks.loop(minutes=40)
async def revisar_asignaciones_atrasadas():
    try:
        data = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME3}!A:X"
        ).execute()
    except Exception as e:
        print("[SHEETS ERROR]", e)
        return

    rows = data.get("values", [])
    now = datetime.utcnow()
    guild = bot.get_guild(GUILD_IDS[1])

    if not guild:
        return

    for i in range(1, len(rows)):
        row = rows[i] + [""] * 30
        proyecto = row[1]
        capitulo = row[2]

        for proceso, cfg in PROCESS_CONFIG.items():
            status = row[cfg["status_col"]]
            timestamp = row[cfg["time_col"]]
            # Evitar recordatorios duplicados para TYCLEAN
            if proceso in ("CLEAN", "TYPE"):
                msg_clean = str(row[15]).strip()
                msg_type = str(row[16]).strip()
                if msg_clean and msg_clean == msg_type:
                    continue
            if status != "ASIGNADO" or not timestamp:
                continue
            try:
                asignado_time = datetime.fromisoformat(timestamp)
            except:
                continue

            horas = (now - asignado_time).total_seconds() / 3600
            if horas < cfg["interval_hours"]:
                continue

            user_cell = row[cfg["user_col"]]
            msg_id = row[cfg["msg_col"]]
            asign_channel_id = row[cfg["channel_col"]]

            mention = user_cell
            if "/" in user_cell:
                try:
                    mention = f"<@{user_cell.split('/')[-1].strip()}>"
                except:
                    pass

            await enviar_recordatorio(
                guild=guild,
                proyecto=proyecto,
                asign_channel_id=asign_channel_id,
                mention=mention,
                capitulo=capitulo,
                msg_id=msg_id,
                proceso=proceso,
                emoji=cfg["emoji"]
            )
            
@tasks.loop(minutes=10)
async def calendario_window():
    global ultimo_calendario_run

    # 🔥 Ajuste manual de zona horaria
    now = datetime.now() - timedelta(hours=8)

    today_key = now.date()

    # 🔒 evita doble ejecución
    if ultimo_calendario_run == today_key:
        return

    # 🎯 ventana: entre 07:00 y 08:00
    if not (7 <= now.hour < 8):
        return

    print("🌸 Ejecutando calendario (ventana 7-8am)")
    await revisar_calendario()

    ultimo_calendario_run = today_key
        
def tiene_rol(ctx, claves_roles):
    user_roles = [role.id for role in ctx.author.roles]
    roles_validos = []

    for clave in claves_roles:
        roles_validos.extend(ROLES_INDIVIDUALES.get(clave, []))

    return any(role_id in user_roles for role_id in roles_validos)
    
async def tiene_asignacion_larga_activa(user_id):
    data = sheet.values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{SHEET_NAME3}!E:G"
    ).execute()
    rows = data.get("values", [])
    user_id = str(user_id)
    for i in range(1, len(rows)):
        row = rows[i] + [""] * 3
        trad = str(row[0]).strip()
        clean = str(row[1]).strip()
        type_ = str(row[2]).strip()
        # TRAD individual
        if f"ASIGNADO LARGO | {user_id}" in trad:
            return "TRADUCCIÓN"
        # TYCLEAN: mismo estado largo en F y G
        if (
            clean == type_
            and f"ASIGNADO LARGO | {user_id}" in clean
        ):
            return "TYCLEAN"
        # Procesos antiguos individuales
        if f"ASIGNADO LARGO | {user_id}" in clean:
            return "LIMPIEZA"
        if f"ASIGNADO LARGO | {user_id}" in type_:
            return "EDICIÓN"
    return None

async def verificar_bloqueo_largo(ctx):
    proceso = await tiene_asignacion_larga_activa(ctx.author.id)
    if proceso:
        await ctx.send(
            f"🚫 <@{ctx.author.id}> Tienes una asignación larga activa en **{proceso}**.\n"
            f"👉 Si ya terminaste, comunícate con un **ADMIN** para cerrar el proceso 💖"
        )
        return True
    return False

async def obtener_filas_batch(hoja, fila, col_letra):
    # Leer la celda base
    data = sheet.values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{hoja}!{col_letra}{fila}"
    ).execute()
    valor = data.get("values", [[""]])[0][0]
    if "ASIGNADO LARGO" not in valor:
        return [(fila, col_letra)]  # normal, no batch
        # Extraer batch_id
    try:
        batch_id = valor.split("|")[1].strip()
    except:
        return [(fila, col_letra)]

    # Leer toda la hoja
    data = sheet.values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{hoja}!E:G"
    ).execute()

    rows = data.get("values", [])

    filas_encontradas = []

    for i in range(1, len(rows)):
        row = rows[i] + [""] * 3

        if f"ASIGNADO LARGO | {batch_id}" in str(row[0]):
            filas_encontradas.append((i+1, "E"))

        if f"ASIGNADO LARGO | {batch_id}" in str(row[1]):
            filas_encontradas.append((i+1, "F"))

        if f"ASIGNADO LARGO | {batch_id}" in str(row[2]):
            filas_encontradas.append((i+1, "G"))
    return filas_encontradas if filas_encontradas else [(fila, col_letra)]    

def parse_cap(x):
    try:
        x = str(x).replace("'", "").replace(",", ".").strip()
        return float(x)
    except:
        return None

# Funciones de Saku_Drive 
def authenticate():
    SCOPES = [
        "https://www.googleapis.com/auth/spreadsheets",
        "https://www.googleapis.com/auth/drive"
    ]

    token_info = os.getenv("GOOGLE_TOKEN_DRIVE_JSON")
    if not token_info:
        raise Exception("GOOGLE_TOKEN_DRIVE_JSON no encontrado en env")

    creds = Credentials.from_authorized_user_info(
        json.loads(token_info),
        SCOPES
    )

    if creds.expired and creds.refresh_token:
        creds.refresh(Request())

    return creds

def extract_drive_links(text):
    return re.findall(r"https?://drive\.google\.com/(?:file/d|drive/(?:u/\d+/)?folders)/[a-zA-Z0-9_-]+", text)

def extract_id(link):
    clean_link = re.sub(r'/u/\d+/', '/', link)
    match = re.search(r"/(?:d|folders)/([a-zA-Z0-9_-]+)", clean_link)
    return match.group(1) if match else None

def folder_has_files(service, folder_id):
    try:
        results = service.files().list(
            q=f"'{folder_id}' in parents and trashed=false and mimeType!='application/vnd.google-apps.folder'",
            fields="files(id)"
        ).execute()
        return len(results.get("files", [])) > 0
    except Exception:
        return False

def traverse_folder(service, folder_id):
    try:
        items = service.files().list(q=f"'{folder_id}' in parents and trashed=false",
                                     fields="files(id,name,mimeType)").execute().get("files", [])
        caps = []
        for item in items:
            if item["mimeType"] == "application/vnd.google-apps.folder" and folder_has_files(service, item["id"]):
                nums = re.findall(r"\d+", item["name"])
                if nums: caps.append(int(nums[0]))
        return sorted(caps)
    except Exception:
        return None

def traverse_trad(service, folder_id):
    try:
        items = service.files().list(q=f"'{folder_id}' in parents and trashed=false",
                                     fields="files(id,name,mimeType)").execute().get("files", [])
        caps = []
        for item in items:
            if item["mimeType"] == "application/vnd.google-apps.folder": continue
            nums = re.findall(r"\d+", item["name"])
            if nums: caps.append(int(nums[0]))
        return sorted(caps)
    except Exception:
        return None

def traverse_cover(service, folder_id):
    try:
        items = service.files().list(
            q=f"'{folder_id}' in parents and trashed=false",
            fields="files(id,name,mimeType)"
        ).execute().get("files", [])

        caps = []

        for item in items:
            # Ignorar subcarpetas
            if item["mimeType"] == "application/vnd.google-apps.folder":
                continue

            name = item["name"].strip().lower()

            # Regex estricta: solo número + extensión imagen
            match = re.match(r"^(\d+)\.(png|jpg|jpeg|webp)$", name)
            if match:
                caps.append(int(match.group(1)))

        return sorted(caps)

    except Exception:
        return []

def join_ranges(numbers):
    if not numbers: return "0"
    numbers = sorted(numbers)
    ranges = []
    start = prev = numbers[0]
    for n in numbers[1:]:
        if n == prev + 1: prev = n
        else:
            ranges.append(f"{start}" if start==prev else f"{start} al {prev}")
            start = prev = n
    ranges.append(f"{start}" if start==prev else f"{start} al {prev}")
    return " / ".join(ranges)
    
# Funciones de Saku_RAW (DESACTIVADO)
# Funciones de Saku_Search
MESES = {
    "enero": "January", "febrero": "February", "marzo": "March", "abril": "April",
    "mayo": "May", "junio": "June", "julio": "July", "agosto": "August",
    "septiembre": "September", "octubre": "October", "noviembre": "November",
    "diciembre": "December"
}

# Lista de dominios Catharsis válidos (fácil de actualizar)
CATH_DOMAINS = [
    "catharsisworld.dig-it.info",
    "catharsisworld.vxviral.xyz",
    "catharsisworld.lat",
    "catharsisworld.online",
    "newcatharsis.dig-it.info"
]
LOBOTOMIA = 1
LOBOTOMIA_CATH_DOMAIN = "https://newcatharsis.dig-it.info"
LEC_DOMAINS = [
    "lectorjpg.com",
    "visorjpg.lat"
]
def url_with_domain(url: str, new_domain: str) -> str:
    """Reemplaza el dominio de un URL manteniendo esquema y path."""
    p = urlparse(url)
    return urlunparse((p.scheme, new_domain, p.path, "", "", ""))

def check_alive(url: str, timeout=10):
    try:
        r = requests.get(url, timeout=timeout)

        if r.status_code != 200:
            return False

        soup = BeautifulSoup(r.text, "html.parser")

        # comprobar que existan capítulos reales
        blocks = soup.select("a.group.relative.flex")

        return len(blocks) > 0

    except:
        return False

def evento_eter(url, preestreno=False, retries=3, delay=5):
    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/142.0.0.0 Safari/537.36",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
        "Referer": "https://eternalmangas.org/"
    }

    for intento in range(1, retries + 1):
        try:
            response = requests.get(url, headers=headers, timeout=20)
            response.raise_for_status()
            soup = BeautifulSoup(response.text, "html.parser")

            caps = "N/A"
            actual = "N/A"

            # =====================================================
            # MÉTODO ANTIGUO
            # =====================================================
            h1_blocks = soup.find_all("h1", class_="font-semibold text-medium")

            if h1_blocks:
                for h1 in h1_blocks:
                    texto = h1.get_text(strip=True)
                    div = h1.find_next_sibling("div")

                    if div and div.p:
                        valor = div.p.get_text(strip=True)

                        if "Capítulos" in texto:
                            caps = valor

                        elif "Última actualización" in texto:
                            actual = valor

            # =====================================================
            # MÉTODO NUEVO (Beta)
            # =====================================================
            if caps == "N/A" and actual == "N/A":
                for li in soup.find_all("li"):
                    texto = li.get_text(" ", strip=True)

                    if texto.startswith("Capítulos:"):
                        caps = texto.replace("Capítulos:", "").strip()

                    elif texto.startswith("Última actualización:"):
                        actual = texto.replace("Última actualización:", "").strip()

            # =====================================================
            # Ajuste para preestrenos
            # =====================================================
            if preestreno:
                try:
                    caps_num = int(caps)
                    if caps_num > 0:
                        caps_num -= 1
                    caps = str(caps_num)
                except:
                    pass

            actual = fecha_a_dias_atras(actual)

            return f"ETERNAL\n> Capítulo: {caps}\n> Actualizado: {actual}"

        except requests.exceptions.HTTPError as e:
            if response.status_code in [520, 503, 429]:
                print(f"⚠ Intento {intento}/{retries}: {response.status_code} recibido, reintentando en {delay}s...")
                time.sleep(delay)
                continue

            return f"❌ Error HTTP: {e}"

        except Exception as e:
            print(f"⚠ Intento {intento}/{retries} falló: {e}")
            time.sleep(delay)
            continue
    return "❌ No se pudo acceder a EternalMangas después de varios intentos."

def evento_lec(url, preestreno=False, retries=3, delay=5):
    # ---------- 1) Intento: usar el link tal como viene ----------
    if not check_alive(url):

        # ---------- 2) Intentar con todos los dominios ----------
        try:
            dominio_actual = urlparse(url).netloc
        except:
            dominio_actual = ""

        for dom in LEC_DOMAINS:
            if dom == dominio_actual:
                continue

            alt_url = url_with_domain(url, dom)
            if check_alive(alt_url):
                url = alt_url
                break
        else:
            print("❌ Ningún dominio LECTOR respondió.")
            return "❌ Lector parece estar caído en todos los dominios."

    # ---------- 3) Dominio final ----------
    try:
        dominio = urlparse(url).netloc
    except:
        dominio = "lectorjpg.com"

    headers = {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                      "AppleWebKit/537.36 (KHTML, like Gecko) "
                      "Chrome/142.0.0.0 Safari/537.36",
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
        "Referer": f"https://{dominio}/"
    }

    for intento in range(1, retries + 1):
        try:
            response = requests.get(url, headers=headers, timeout=20)
            response.raise_for_status()
            response.encoding = 'utf-8'
            soup = BeautifulSoup(response.text, "html.parser")

            blocks = soup.select("a.group.relative.flex")
            if not blocks:
                return "❌ No se encontró ningún capítulo."

            candidatos = [blocks[0]]
            if len(blocks) > 1:
                candidatos.append(blocks[-1])

            def extraer_cap_num(block):
                cap_span = block.select_one("span.truncate.text-sm")
                if not cap_span:
                    return -1
                cap_text = cap_span.get_text(strip=True)
                m = re.search(r'capitulo\s*(\d+)', cap_text, re.I)
                return int(m.group(1)) if m else -1

            block = max(candidatos, key=extraer_cap_num)

            cap_span = block.select_one("span.truncate.text-sm")
            cap_text = cap_span.get_text(strip=True) if cap_span else "Desconocido"
            cap_match = re.search(r'capitulo\s*(\d+)', cap_text, re.I)
            cap = cap_match.group(1) if cap_match else cap_text

            if preestreno:
                try:
                    cap_num = int(cap)
                    if cap_num > 0:
                        cap_num -= 1
                    cap = str(cap_num)
                except:
                    pass

            fecha_span = block.select_one("span[class*='text-white/50'], span[class*='text-white/60']")
            fecha_text = fecha_span.get_text(strip=True) if fecha_span else "Desconocido"

            fecha_text = fecha_text.encode("latin1", "ignore").decode("utf-8", "ignore")
            fecha_text = fecha_a_dias_atras(fecha_text)

            return f"LECTORJPG\n> Capítulo: {cap}\n> Actualizado: {fecha_text}"

        except requests.exceptions.HTTPError as e:
            if response.status_code in [503, 429]:
                print(f"⚠ Intento {intento}/{retries}: {response.status_code}, reintentando...")
                time.sleep(delay)
                continue
            return f"❌ Error HTTP: {e}"
        except Exception as e:
            print(f"⚠ Intento {intento}/{retries} falló: {e}")
            time.sleep(delay)
            continue

    return "❌ No se pudo acceder a Lector después de varios intentos."
def evento_cath(url, preestreno=False, retries=3, delay=5):
    if not url:
        return "❌ No se proporcionó un enlace de Catharsis."

    # ------------------------------------------------------
    # 1. NORMALIZAR EL ENLACE
    # ------------------------------------------------------
    if LOBOTOMIA == 1:
        url = lobotomizar_cath_link(url)

    print(f"🔎 Catharsis → consultando: {url}")

    try:
        parsed = urlparse(url)
        path = parsed.path.strip("/")

        if not path.startswith("manga/"):
            return "❌ El enlace de Catharsis no tiene un formato válido."

        slug = path[len("manga/"):].strip("/")

        if not slug:
            return "❌ No se pudo obtener el slug del manga."

        slug = quote(slug, safe="-_")

    except Exception as e:
        print(f"⚠️ Catharsis → error obteniendo slug: {e}")
        return "❌ No se pudo interpretar el enlace de Catharsis."

    base_url = "https://newcatharsis.dig-it.info"
    api_url = f"{base_url}/api/mangas/{slug}"
    page_url = f"{base_url}/manga/{slug}"

    print(f"🌐 Catharsis → página: {page_url}")
    print(f"📡 Catharsis → API esperada: {api_url}")
    # ------------------------------------------------------
    # 2. CONSULTAR MEDIANTE EL NAVEGADOR PERSISTENTE
    # ------------------------------------------------------
    data = None

    for intento in range(1, retries + 1):
        try:
            print(
                f"🔎 Catharsis → intento "
                f"{intento}/{retries}"
            )

            # 💖 Reutilizar el navegador y la pestaña existentes.
            page = obtener_pagina_cath()

            # Escuchar la respuesta de la API mientras navegamos.
            with page.expect_response(
                lambda r: r.url.startswith(api_url),
                timeout=20000
            ) as respuesta:
                page.goto(
                    page_url,
                    wait_until="domcontentloaded",
                    timeout=20000
                )

            response = respuesta.value

            print(
                f"📡 Catharsis → HTTP "
                f"{response.status}"
            )

            if response.status == 404:
                return (
                    "❌ El manga no existe en Catharsis "
                    "(HTTP 404)."
                )

            if response.status != 200:
                raise RuntimeError(
                    f"La API respondió HTTP {response.status}"
                )

            data = response.json()

            # Consulta completada: no cerrar navegador ni pestaña.
            break

        except PlaywrightTimeoutError as e:
            print(
                f"⚠️ Catharsis → tiempo agotado "
                f"(intento {intento}/{retries}): {e}"
            )

        except Exception as e:
            print(
                f"⚠️ Catharsis → error "
                f"(intento {intento}/{retries}): {e}"
            )

        if intento < retries:
            time.sleep(delay)

    if data is None:
        return (
            "❌ No se pudo acceder a Catharsis "
            "después de varios intentos."
        )
    # ------------------------------------------------------
    # 3. VALIDAR LOS DATOS
    # ------------------------------------------------------
    total_capitulos = data.get("n_capitulos")
    capitulos = data.get("capitulos") or []

    if total_capitulos is None:
        print("⚠️ Catharsis → falta n_capitulos.")
        return (
            "❌ Catharsis respondió, "
            "pero no devolvió el total de capítulos."
        )

    if not capitulos:
        print("⚠️ Catharsis → no hay capítulos.")
        return (
            "❌ Catharsis respondió, "
            "pero no devolvió la lista de capítulos."
        )

    # ------------------------------------------------------
    # 4. ELEGIR EL CAPÍTULO CON EL NÚMERO MÁS ALTO
    # No se usa la fecha para decidir cuál es el último.
    # ------------------------------------------------------
    from decimal import Decimal, InvalidOperation

    def convertir_numero(cap):
        numero = cap.get("numero")

        if numero is None:
            return None

        try:
            return Decimal(
                str(numero).strip().replace(",", ".")
            )
        except (InvalidOperation, ValueError, TypeError):
            return None

    capitulos_validos = [
        cap for cap in capitulos
        if convertir_numero(cap) is not None
    ]

    if not capitulos_validos:
        print(
            "⚠️ Catharsis → ningún capítulo tiene "
            "un número válido."
        )
        return "❌ No se encontraron números de capítulo válidos."

    ultimo_capitulo = max(
        capitulos_validos,
        key=convertir_numero
    )

    numero = ultimo_capitulo.get("numero")

    fecha_raw = (
        ultimo_capitulo.get("fecha_publicacion")
        or ultimo_capitulo.get("date_created")
        or ""
    )

    print(
        f"📚 Catharsis → capítulo con número más alto: "
        f"{numero}"
    )
    print(
        f"🆔 Catharsis → ID del capítulo: "
        f"{ultimo_capitulo.get('id', 'N/D')}"
    )
    print(f"📅 Catharsis → fecha original: {fecha_raw}")

    # ------------------------------------------------------
    # 5. APLICAR PREESTRENO
    # Conservamos el comportamiento anterior del bot.
    # ------------------------------------------------------
    if preestreno:
        try:
            numero_decimal = Decimal(
                str(numero).replace(",", ".")
            )

            if numero_decimal > 0:
                numero_decimal -= Decimal("1")

            if numero_decimal == numero_decimal.to_integral_value():
                numero = str(int(numero_decimal))
            else:
                numero = str(numero_decimal)

            print(
                f"🧪 Catharsis → preestreno activado: {numero}"
            )

        except (InvalidOperation, ValueError, TypeError) as e:
            print(
                f"⚠️ Catharsis → no se pudo aplicar "
                f"preestreno: {e}"
            )

    # ------------------------------------------------------
    # 6. CONVERTIR FECHA A DÍAS ATRÁS
    # La fecha corresponde al capítulo seleccionado.
    # ------------------------------------------------------
    fecha = "N/D"

    if fecha_raw:
        try:
            fecha_obj = datetime.fromisoformat(
                str(fecha_raw).replace("Z", "+00:00")
            )

            fecha_formateada = fecha_obj.strftime("%d/%m/%Y")

            fecha = fecha_a_dias_atras(fecha_formateada)

            print(
                f"📅 Catharsis → fecha normalizada: "
                f"{fecha_formateada}"
            )
            print(f"🕐 Catharsis → antigüedad: {fecha}")

        except Exception as e:
            print(
                f"⚠️ Catharsis → error convirtiendo fecha: {e}"
            )

    # ------------------------------------------------------
    # 7. DEVOLVER EL FORMATO QUE ESPERA !sitio
    # ------------------------------------------------------
    print(
        f"✅ Catharsis → capítulo: {numero} | "
        f"actualizado: {fecha}"
    )

    return (
        f"CATHARSIS\n"
        f"> Capítulo: {numero}\n"
        f"> Actualizado: {fecha}"
    )
def evento_capi(url, preestreno=False, retries=3, delay=5):
    headers_web = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/142.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
        "Referer": "https://capibaratraductor.com/"
    }
    api_key = CAPI_API_KEY.strip()
    if not api_key:
        print("❌ CAPIBARA: falta CAPI_API_KEY.")
        return "❌ Falta la API key de CAPIBARA."
    # EXTRAER SLUG DE LA URL
    # Acepta /breakscan/manga/slug y /red/breakscan/manga/slug
    try:
        parsed_url = urlparse(url)
        if parsed_url.hostname != "capibaratraductor.com":
            return "❌ El enlace no pertenece a CAPIBARA."
        partes = [
            parte for parte in parsed_url.path.split("/")
            if parte
        ]
        if "manga" not in partes:
            return "❌ No se encontró la ruta del manga en CAPIBARA."
        indice_manga = partes.index("manga")
        if indice_manga + 1 >= len(partes):
            return "❌ No se encontró el slug de la obra."
        slug_url = partes[indice_manga + 1]
    except Exception as e:
        print(f"⚠️ CAPIBARA: error interpretando el enlace: {e}")
        return "❌ No se pudo interpretar el enlace de CAPIBARA."
    # CONSULTA Y REINTENTOS
    for intento in range(1, retries + 1):
        try:
            with requests.Session() as session:
                session.headers.update(headers_web)
                # Se conserva la cookie que usaba la función anterior.
                session.cookies.set(
                    "nsfw",
                    "1",
                    domain="capibaratraductor.com",
                    path="/"
                )
                # 1. DESCARGAR LA PÁGINA Y EXTRAER EL ID
                page_response = session.get(
                    url,
                    timeout=20
                )
                page_response.raise_for_status()
                # Buscamos el atributo props que contiene manga.
                props_match = re.search(
                    r'\bprops\s*=\s*"([^"]*&quot;manga&quot;[^"]*)"',
                    page_response.text,
                    re.IGNORECASE
                )
                if not props_match:
                    raise ValueError(
                        "No se encontró el atributo props con los datos del manga."
                    )
                props_text = props_match.group(1)
                # Patrón verificado con las obras de prueba:
                # &quot;manga&quot;:[0,{&quot;id&quot;:[0,2769]
                id_match = re.search(
                    r'&quot;manga&quot;\s*:\s*\[\s*0\s*,\s*\{'
                    r'.*?&quot;id&quot;\s*:\s*\[\s*0\s*,\s*(\d+)',
                    props_text,
                    re.DOTALL
                )
                if not id_match:
                    raise ValueError(
                        "Se encontró props, pero no se pudo extraer el ID."
                    )
                manga_id = int(id_match.group(1))
                print(
                    f"🔎 CAPIBARA: slug={slug_url}, "
                    f"ID extraído={manga_id}"
                )
                # 2. CONSULTAR LA API OFICIAL
                api_response = session.get(
                    f"https://capibaratraductor.com/api/v1/works/{manga_id}",
                    headers={
                        "Authorization": f"Bearer {api_key}",
                        "Accept": "application/json"
                    },
                    timeout=20
                )
                api_response.raise_for_status()
                resultado = api_response.json()
                if not resultado.get("status"):
                    raise ValueError(
                        "La API respondió con error: "
                        + str(resultado.get("message", resultado))
                    )
                obra = resultado.get("data")
                if not isinstance(obra, dict):
                    raise ValueError(
                        "La API no devolvió los datos esperados de la obra."
                    )
                # 3. VALIDAR QUE SEA LA OBRA CORRECTA
                id_api = obra.get("id")
                slug_api = obra.get("slug")
                if id_api != manga_id:
                    raise ValueError(
                        f"El ID de la API ({id_api}) no coincide "
                        f"con el ID extraído ({manga_id})."
                    )
                if slug_api != slug_url:
                    raise ValueError(
                        f"El slug de la API ({slug_api}) no coincide "
                        f"con el slug del enlace ({slug_url})."
                    )
                # 4. OBTENER CAPÍTULOS
                capitulos = obra.get("chapters")

                if capitulos is None:
                    raise ValueError(
                        "La API no devolvió el número de capítulos."
                    )

                # 💖 Editado por Rami: aplicar preestreno
                if preestreno:
                    try:
                        capitulos_num = int(capitulos)

                        if capitulos_num > 0:
                            capitulos_num -= 1

                        capitulos = capitulos_num

                        print(
                            f"🧪 CAPIBARA: preestreno activado: "
                            f"{capitulos}"
                        )

                    except (ValueError, TypeError):
                        print(
                            "⚠️ CAPIBARA: no se pudo aplicar "
                            "el preestreno al total de capítulos."
                        )

                # 5. CALCULAR DÍAS DESDE LA ACTUALIZACIÓN
                ultima_actualizacion = obra.get("lastChapterAt")
                if ultima_actualizacion:
                    fecha_dt = datetime.fromisoformat(
                        ultima_actualizacion.replace("Z", "+00:00")
                    )
                    ahora = datetime.now(fecha_dt.tzinfo)
                    dias = (ahora.date() - fecha_dt.date()).days
                    if dias == 1:
                        fecha_texto = "1 día atrás"
                    else:
                        fecha_texto = f"{dias} días atrás"
                else:
                    fecha_texto = "Desconocido"
                print(
                    f"✅ CAPIBARA: {obra.get('title')} | "
                    f"Capítulos: {capitulos} | "
                    f"Actualizado: {fecha_texto}"
                )
                
                # Conservamos el formato que utiliza !sit.
                return (
                    f"CAPIBARA\n"
                    f"> Capítulo: {capitulos}\n"
                    f"> Actualizado: {fecha_texto}"
                )
        except requests.HTTPError as e:
            codigo = (
                e.response.status_code
                if e.response is not None
                else None
            )
            if codigo in (429, 503, 520) and intento < retries:
                print(
                    f"⚠️ CAPIBARA intento {intento}/{retries}: "
                    f"HTTP {codigo}; reintentando en {delay}s..."
                )
                time.sleep(delay)
                continue
            print(f"❌ CAPIBARA: error HTTP: {e}")
            return f"❌ Error HTTP en CAPIBARA: {codigo}"
        except (requests.RequestException, ValueError, KeyError) as e:
            print(
                f"⚠️ CAPIBARA intento {intento}/{retries}: {e}"
            )
            if intento < retries:
                time.sleep(delay)
                continue
            return (
                "❌ No se pudo consultar CAPIBARA "
                "después de varios intentos."
            )
        except Exception as e:
            print(
                f"⚠️ CAPIBARA: error inesperado "
                f"en intento {intento}/{retries}: {e}"
            )
            if intento < retries:
                time.sleep(delay)
                continue
            return "❌ Error inesperado al consultar CAPIBARA."
    return "❌ No se pudo consultar CAPIBARA."
def evento_manga(url, preestreno=False, retries=3, delay=5):
    headers = {
        "User-Agent": (
            "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
            "AppleWebKit/537.36 (KHTML, like Gecko) "
            "Chrome/142.0.0.0 Safari/537.36"
        ),
        "Accept-Language": "es-ES,es;q=0.9,en;q=0.8",
        "Referer": "https://mangation.com/"
    }

    # Validar el dominio
    try:
        parsed = urlparse(url)

        if parsed.hostname not in (
            "mangation.com",
            "www.mangation.com"
        ):
            return "❌ El enlace no pertenece a Mangation."

    except Exception:
        return "❌ No se pudo interpretar el enlace de Mangation."

    for intento in range(1, retries + 1):
        try:
            response = requests.get(
                url,
                headers=headers,
                timeout=20
            )
            response.raise_for_status()

            soup = BeautifulSoup(
                response.text,
                "html.parser"
            )

            # Buscar el texto visible, por ejemplo: "31 cap."
            capitulo = None

            for span in soup.find_all("span"):
                texto = span.get_text(" ", strip=True)
                match = re.fullmatch(
                    r"(\d+)\s*cap\.?",
                    texto,
                    re.IGNORECASE
                )

                if match:
                    capitulo = int(match.group(1))
                    break

            if capitulo is None:
                return (
                    "❌ No se encontró el número de capítulo "
                    "en Mangation."
                )
            if preestreno and capitulo > 0:
                capitulo -= 1

            capitulo = str(capitulo)

            return (
                "MANGATION\n"
                f"> Capítulo: {capitulo}\n"
                "> Actualizado: N/A"
            )

        except requests.HTTPError as e:
            codigo = (
                e.response.status_code
                if e.response is not None
                else None
            )

            if codigo in (429, 503, 520) and intento < retries:
                print(
                    f"⚠️ Mangation intento "
                    f"{intento}/{retries}: HTTP {codigo}. "
                    f"Reintentando en {delay}s..."
                )
                time.sleep(delay)
                continue

            return f"❌ Error HTTP en Mangation: {codigo}"

        except requests.RequestException as e:
            print(
                f"⚠️ Mangation intento "
                f"{intento}/{retries}: {e}"
            )

            if intento < retries:
                time.sleep(delay)
                continue

            return (
                "❌ No se pudo consultar Mangation "
                "después de varios intentos."
            )

        except Exception as e:
            print(f"⚠️ Error inesperado en Mangation: {e}")
            return "❌ Error inesperado al consultar Mangation."
    return "❌ No se pudo consultar Mangation."
def fecha_a_dias_atras(fecha_str):
    fecha_str = fecha_str.strip().lower()

    if fecha_str in ["ayer"]:
        return "1 día atrás"
    if fecha_str in ["anteayer"]:
        return "2 días atrás"

    try:
        fecha_dt = datetime.strptime(fecha_str, "%d/%m/%Y")
        delta = datetime.today() - fecha_dt
        return f"{delta.days} días atrás"
    except:
        pass

    try:
        for es, en in MESES.items():
            if fecha_str.startswith(es):
                fecha_str = fecha_str.replace(es, en, 1)
                break
        fecha_dt = datetime.strptime(fecha_str, "%B %d, %Y")
        delta = datetime.today() - fecha_dt
        return f"{delta.days} días atrás"
    except:
        pass

    horas_match = re.search(r'(\d+)\s*hora', fecha_str)
    dias_match = re.search(r'(\d+)\s*día', fecha_str)
    meses_match = re.search(r'(\d+)\s*mes', fecha_str)

    if horas_match:
        horas = int(horas_match.group(1))
        return "0 días atrás" if horas < 24 else f"{horas//24} días atrás"

    if dias_match:
        dias = int(dias_match.group(1))
        return f"{dias} días atrás"

    if meses_match:
        meses = int(meses_match.group(1))
        dias = meses * 30
        return f"{dias} días atrás"

    return fecha_str
    pass

def obtener_color(dias_str, sitio):
    try:
        dias = int(re.search(r'(\d+)', dias_str).group(1))
    except:
        dias = 0

    if sitio == "CATHARSIS":
        if dias <= 7:
            return 0x2ECC71  # Verde
        elif 8 <= dias <= 13:
            return 0xF1C40F  # Amarillo
        else:
            return 0xE74C3C  # Rojo
    else:  # ETERNAL o LECTOR
        if dias <= 45:
            return 0x2ECC71
        elif 46 <= dias <= 59:
            return 0xF1C40F
        else:
            return 0xE74C3C
    pass
# Funciones de Saku_Ficha
telegram_client = TelegramClient(
    StringSession(TELEGRAM_SESSION),
    TELEGRAM_API_ID,
    TELEGRAM_API_HASH
)
# FORMATO DEL TOPIC DE TELEGRAM---------
def formatear_topic_telegram(nombre):
    """
    Convierte:
        001-el-tanque-de-rango-c-no-morirá
    en:
        001 | El tanque de rango c no morirá
    """
    partes = nombre.split("-", 1)
    if len(partes) == 2:
        num, titulo = partes
        titulo = titulo.replace("-", " ").capitalize()
        return f"{num} | {titulo}"
    return nombre
# CREAR TOPIC EN TELEGRAM----------
async def crear_topic_telegram(nombre_canal):
    """
    Crea un Topic en el grupo de Telegram y devuelve
    el enlace directo al Topic.
    Ejemplo:
        https://t.me/c/3595221763/1517
    """
    titulo_topic = formatear_topic_telegram(nombre_canal)
    print(
        f"📱 Telegram → Creando topic:\n"
        f"   Canal Discord: {nombre_canal}\n"
        f"   Topic: {titulo_topic}"
    )
    try:
        # Asegurar conexión con Telegram----------
        if not telegram_client.is_connected():
            print("🔌 Telegram → Conectando...")
            await telegram_client.connect()
        if not telegram_client.is_connected():
            raise RuntimeError(
                "No se pudo establecer conexión con Telegram."
            )
        # --------------------------------------------------
        # Crear Topic
        #
        # IMPORTANTE:
        # Telethon 1.45.0 usa argumentos posicionales aquí.
        # --------------------------------------------------
        resultado = await telegram_client(
            CreateForumTopicRequest(
                TELEGRAM_GRUPO_ID,
                titulo_topic
            )
        )
        # --------------------------------------------------
        # Buscar específicamente el mensaje de creación
        # del Topic.
        # --------------------------------------------------
        topic_id = None
        for update in getattr(resultado, "updates", []):
            mensaje = getattr(update, "message", None)
            if not isinstance(mensaje, MessageService):
                continue
            if isinstance(
                mensaje.action,
                MessageActionTopicCreate
            ):
                topic_id = mensaje.id
                break
        # --------------------------------------------------
        # Validar que obtuvimos el ID
        # --------------------------------------------------
        if not topic_id:
            raise RuntimeError(
                "Telegram creó el topic, pero no se pudo "
                "obtener el ID del mensaje principal."
            )
        # --------------------------------------------------
        # Convertir:
        #
        # -1003595221763
        #
        # en:
        #
        # 3595221763
        # --------------------------------------------------
        grupo_link_id = str(TELEGRAM_GRUPO_ID)
        if grupo_link_id.startswith("-100"):
            grupo_link_id = grupo_link_id[4:]
        # --------------------------------------------------
        # Construir enlace directo
        # --------------------------------------------------
        link_topic = (
            f"https://t.me/c/{grupo_link_id}/{topic_id}"
        )
        print(
            f"✅ Telegram → Topic creado correctamente.\n"
            f"   Título: {titulo_topic}\n"
            f"   ID: {topic_id}\n"
            f"   Link: {link_topic}"
        )
        return link_topic
    except Exception as e:
        print(
            f"❌ Telegram → Error creando topic "
            f"'{titulo_topic}': {e}"
        )
        raise
# ==========================================================
# COVER — CREAR MENSAJE + HILO PARA EL PROYECTO
# ==========================================================
async def crear_hilo_cover(guild, canal_proyecto):
    """
    Busca el canal #cover, publica una mención del canal
    del proyecto y crea un hilo debajo de ese mensaje.
    Dentro del hilo vuelve a mencionar el canal del proyecto.
    Ejemplo:
    #cover
        └── #001-el-tanque-de-rango-c-no-morirá
             └── 🧵 001-el-tanque-de-rango-c-no-morirá
                  └── #001-el-tanque-de-rango-c-no-morirá
    """
    try:
        # --------------------------------------------------
        # Buscar canal #cover
        # --------------------------------------------------
        canal_cover = discord.utils.get(
            guild.text_channels,
            name="cover"
        )
        if not canal_cover:
            raise RuntimeError(
                "No encontré el canal #cover en el servidor."
            )
        print(
            f"🧵 Cover → Creando hilo para "
            f"#{canal_proyecto.name}"
        )
        # --------------------------------------------------
        # Crear mensaje inicial mencionando el canal
        # --------------------------------------------------
        mensaje = await canal_cover.send(
            canal_proyecto.mention
        )
        # --------------------------------------------------
        # Crear hilo debajo del mensaje
        # --------------------------------------------------
        hilo = await mensaje.create_thread(
            name=canal_proyecto.name,
            auto_archive_duration=1440
        )
        # --------------------------------------------------
        # Primer mensaje dentro del hilo
        # --------------------------------------------------
        await hilo.send(
            canal_proyecto.mention
        )
        print(
            f"✅ Cover → Hilo creado correctamente.\n"
            f"   Canal: #{canal_proyecto.name}\n"
            f"   Hilo: {hilo.name}\n"
            f"   Link: {hilo.jump_url}"
        )
        return hilo.jump_url
    except Exception as e:
        print(
            f"❌ Cover → Error creando hilo para "
            f"#{canal_proyecto.name}: {e}"
        )
        raise
# ==========================================================
# DRIVE — ENCONTRAR CARPETA TYPE DESDE LOS PINS
# ==========================================================
async def encontrar_drive_type(channel):
    """
    Lee los mensajes fijados del canal, encuentra un enlace
    de Google Drive y busca dentro de esa carpeta la carpeta
    correspondiente a TYPE.
    Nombres aceptados:
        Type
        Ed
        Edición
        Edit
        Typeset
    Devuelve:
        URL de la carpeta TYPE
        o None si no se encuentra.
    """
    try:
        pins = await channel.pins()
    except Exception as e:
        print(f"❌ Drive → No pude leer los pins: {e}")
        return None
    # ------------------------------------------------------
    # Buscar enlaces de Drive en los mensajes fijados
    # ------------------------------------------------------
    drive_links = []
    for msg in pins:
        text = (
            (msg.content or "")
            + "\n"
            + " ".join(att.url for att in msg.attachments)
        )
        links = extract_drive_links(text)
        for link in links:
            if link not in drive_links:
                drive_links.append(link)
    if not drive_links:
        print("⚠️ Drive → No encontré ningún enlace de Drive en los pins.")
        return None
    # ------------------------------------------------------
    # Autenticación
    # ------------------------------------------------------
    creds = authenticate()
    service = build("drive", "v3", credentials=creds)
    # ------------------------------------------------------
    # Nombres válidos para la carpeta TYPE
    # ------------------------------------------------------
    nombres_type = {
        "type",
        "ed",
        "edicion",
        "edición",
        "edit",
        "typeset"
    }
    # ------------------------------------------------------
    # Revisar cada carpeta de Drive encontrada
    # ------------------------------------------------------
    for link in drive_links:
        folder_id = extract_id(link)
        if not folder_id:
            continue
        try:
            items = service.files().list(
                q=f"'{folder_id}' in parents and trashed=false",
                fields="files(id,name,mimeType)"
            ).execute().get("files", [])
            # --------------------------------------------------
            # Buscar carpeta TYPE
            # --------------------------------------------------
            for item in items:
                if item["mimeType"] != "application/vnd.google-apps.folder":
                    continue
                nombre = item["name"].strip().lower()
                if nombre in nombres_type:
                    type_id = item["id"]
                    # ------------------------------------------
                    # Construir URL directa de la carpeta
                    # ------------------------------------------
                    link_type = (
                        f"https://drive.google.com/drive/u/1/folders/{type_id}"
                    )
                    print(
                        f"✅ Drive → Carpeta TYPE encontrada:\n"
                        f"   Nombre: {item['name']}\n"
                        f"   ID: {type_id}\n"
                        f"   Link: {link_type}"
                    )
                    return link_type
        except Exception as e:
            print(
                f"⚠️ Drive → Error revisando "
                f"'{link}': {e}"
            )
    print(
        "⚠️ Drive → Encontré carpetas de Drive, "
        "pero no encontré una carpeta TYPE válida."
    )
    return None
# Funciones de Saku_Update
PROJECT_COVERS_CHANNEL_ID = 1451574623064821771
def extraer_numeros(texto:str) -> List[int]:
    nums = re.findall(r"\d+", texto)
    return [int(n) for n in nums]
def obtener_codigo_proyecto(channel_name: str) -> Optional[str]:
    m = re.match(r"(\d{3})-", channel_name)
    if m:
        return m.group(1)
    return None
async def buscar_cover_global(
    guild: discord.Guild,
    project_channel: discord.TextChannel,
    numeros: List[int]
) -> Optional[str]:
    covers_channel = guild.get_channel(PROJECT_COVERS_CHANNEL_ID)

    if covers_channel is None:
        return None
    codigo = obtener_codigo_proyecto(project_channel.name)

    if codigo is None:
        return None

    threads = list(covers_channel.threads)
    async for thread in covers_channel.archived_threads(limit=None):
        threads.append(thread)
    hilo = None

    for thread in threads:

        if thread.name.startswith(f"{codigo}-"):
            hilo = thread
            break

    if hilo is None:
        print(f"❌ No existe hilo para el proyecto {codigo}.")
        return None

    encontrados = []
    async for msg in hilo.history(limit=None, oldest_first=True):
        contenido = msg.content or ""
        if not msg.attachments:
            continue
        nums_msg = extraer_numeros(contenido)
        if not nums_msg:
            continue
        if not set(nums_msg).intersection(numeros):
            continue
        for att in msg.attachments:
            if not att.filename.lower().endswith(
                (".png", ".jpg", ".jpeg", ".webp")
            ):
                continue
            encontrados.append(
                (
                    msg.created_at,
                    att.url
                )
            )
    if not encontrados:
        return None
    encontrados.sort(
        key=lambda x: x[0],
        reverse=True
    )
    return encontrados[0][1]    
async def descargar_cover(url: str) -> Optional[str]:
    try:
        async with aiohttp.ClientSession() as session:
            async with session.get(url) as resp:
                if resp.status != 200:
                    return None
                data = await resp.read()
                ext = url.split("?")[0].split(".")[-1].lower()
                if ext not in ["jpg", "jpeg", "png", "webp"]:
                    ext = "png"
                path = f"temp_cover.{ext}"
                with open(path, "wb") as f:
                    f.write(data)
                return path
    except:
        return None
def pegar_cover_en_banner(base: Image.Image, cover_path: str):
    try:
        cover = Image.open(cover_path).convert("RGBA")
        cover = cover.resize((350, 350), Image.LANCZOS)
        mask = Image.new("L", (350, 350), 0)
        draw = ImageDraw.Draw(mask)
        draw.rounded_rectangle([(0, 0), (349, 349)], radius=10, fill=255)
        shadow = Image.new("RGBA", (390, 390), (0, 0, 0, 0))
        shadow_mask = Image.new("L", (390, 390), 0)
        d = ImageDraw.Draw(shadow_mask)
        d.rounded_rectangle(
            (20,20,369,369),
            radius=10,
            fill=110
        )
        shadow.putalpha(shadow_mask)
        shadow = shadow.filter(ImageFilter.GaussianBlur(12))
        base.paste(shadow, (380,115), shadow)
        cover.putalpha(mask)
        base.paste(cover, (400, 135), cover) ##antes 130
    except Exception:
        pass
def draw_glow_text(base, pos, text, font,
       text_color=(255,255,255,255),
       glow_color=(255,255,255,180),
       blur=8):
    glow = Image.new("RGBA", base.size, (0,0,0,0))
    d = ImageDraw.Draw(glow)
    d.text(pos, text, font=font, fill=glow_color)
    glow = glow.filter(ImageFilter.GaussianBlur(blur))
    base.alpha_composite(glow)
    d = ImageDraw.Draw(base)
    d.text(pos, text, font=font, fill=text_color)
TEXT_AREA_X = 380 #aantes 320
BANNER_W, BANNER_H = 775, 500
TEXT_AREA_W = BANNER_W - TEXT_AREA_X
def font1(size, bold=False, italic=False):
    try:
        path = "fonts/sephora.ttf"
        return ImageFont.truetype(path, size)
    except Exception as e:
        print("⚠ Error cargando fuente:", e)
        return ImageFont.load_default()
def font2(size, bold=False, italic=False):
    try:
        path = "fonts/Moonstaire.ttf"
        return ImageFont.truetype(path, size)
    except Exception as e:
        print("⚠ Error cargando fuente:", e)
        return ImageFont.load_default()
def resize_cover(img, w, h):
    scale = max(w / img.width, h / img.height)
    return img.resize((int(img.width * scale), int(img.height * scale)), Image.LANCZOS)
def crop_center(img, w, h):
    left = (img.width - w) // 2
    top = (img.height - h) // 2
    return img.crop((left, top, left + w, top + h))
def get_text_x_center_zone(draw, text, font, start_x, width):
    bbox = draw.textbbox((0, 0), text, font=font)
    text_width = bbox[2] - bbox[0]
    return start_x + (width - text_width) // 2
def generate_update_banner(portada_path, cap_text, caps_word, palabra_banner, cover_path: Optional[str] = None):
    base = Image.new("RGBA", (BANNER_W, BANNER_H), (0, 0, 0, 255))
    # ---------------- Fondo blur ----------------
    bg = Image.open(portada_path).convert("RGBA")
    bg = resize_cover(bg, BANNER_W, BANNER_H)
    bg = crop_center(bg, BANNER_W, BANNER_H)
    bg = bg.filter(ImageFilter.GaussianBlur(5))
    alpha = bg.split()[3]
    alpha = alpha.point(lambda p: int(p * 0.5))
    bg.putalpha(alpha)
    base = Image.alpha_composite(base, bg)
    # ---------------- Portada izquierda ----------------
    portada = Image.open(portada_path).convert("RGBA")
    scale = BANNER_H / portada.height
    portada = portada.resize((int(portada.width * scale), BANNER_H), Image.LANCZOS)
    base.paste(portada, (0, 0), portada)
    # ---------------- ¿Existe cover? ------------------
    has_cover = cover_path and os.path.exists(cover_path)
    if has_cover:
        font_title = font1(78, bold=True)
        font_caps = font2(42, italic=True)
        title_x = 395
        caps_x = 427
    else:
        font_title = font1(65, bold=True)   # un poco más grande
        font_caps = font2(50, italic=True)
        title_x = 427  # más centrado hacia la derecha
        caps_x = 450
    # ---------------- Texto ----------------
    draw = ImageDraw.Draw(base)
    if has_cover:
        draw_glow_text(
            base,
            (title_x, 15),
            "Actualización",
            font_title,
            blur=6
        )
        draw_glow_text(
            base,
            (caps_x, 85),
            f"{palabra_banner} {cap_text}",
            font_caps,
            blur=4
        )
    else:
        title_text = "¡Ding Dong,\nactualización!"
        caps_text = f"{palabra_banner} {cap_text}"
        title_x = get_text_x_center_zone(draw, title_text, font_title, TEXT_AREA_X, TEXT_AREA_W)
        caps_x = get_text_x_center_zone(draw, caps_text, font_caps, TEXT_AREA_X, TEXT_AREA_W)
        draw_glow_text(
            base,
            (title_x, 75),
            title_text,
            font_title,
            blur=6
        )

        draw_glow_text(
            base,
            (caps_x, 300),
            caps_text,
            font_caps,
            blur=4
        )
    #--------------- Cover personaje (si existe) ----------------
    if cover_path and os.path.exists(cover_path):
        pegar_cover_en_banner(base, cover_path)
    # ---------------- Export ----------------
    output = io.BytesIO()
    base.convert("RGB").save(output, format="PNG")
    output.seek(0)
    return output
# --- Constantes / variables fijas ---
LINK_TELE = os.getenv("LINK_TELEGRAM", "https://t.me/+voe0LK-TSzA1NjUx")
LINK_DIS  = os.getenv("LINK_DISCORD", "https://discord.gg/NRdjpBFy9E")

LINK_GLOBAL_ETER = "https://eternalmangas.org/"
LINK_GLOBAL_CATH = "https://catharsisworld.com/"
LINK_GLOBAL_LEC  = "https://lectorjpg.com/"
LINK_GLOBAL_COL  = "https://capibaratraductor.com/"
LINK_GLOBAL_MANGA = "https://mangation.com/"

# --- Helpers para Google Sheets ---
def normalize_channel_name(ch: str) -> str:
    """
    Normaliza el canal que el usuario ingresa.
    Acepta formatos:
      - "#nombre"
      - "nombre"
      - "<#1234567890>" (mención)
    Devuelve el nombre sin '#', en minusculas para comparar.
    """
    ch = ch.strip()
    # mención: <#id>
    m = re.match(r"<#(\d+)>", ch)
    if m:
        return m.group(1)  # devolvemos id en este caso, lo manejaremos separado
    # si comienza con '#'
    if ch.startswith("#"):
        return ch[1:].strip().lower()
    return ch.lower()

def get_sheet_rows() -> List[List[str]]:
    """
    Trae filas desde la hoja VARIABLES.
    Espera que la hoja tenga encabezado en fila 1 y datos desde fila 2 en adelante.
    Retorna la matriz de filas (cada fila es lista de celdas como strings).
    """
    try:
        range_name = f"{SHEET_NAME2}!A2:F"
        result = sheet.values().get(spreadsheetId=SPREADSHEET_ID, range=range_name).execute()
        values = result.get("values", [])
        return values
    except Exception as e:
        # Este es un punto crítico para depurar si las credenciales no están ok
        print(f"⚠️ Error leyendo Google Sheet: {e}")
        return []

def find_project_row_by_channel(channel_lookup: str) -> Optional[Dict[str, str]]:
    """
    Busca la fila cuyo valor en la columna B (index 1) coincida con channel_lookup.
    channel_lookup debe estar normalizado (sin '#', minúsculas) o puede ser channel ID como string.
    Retorna diccionario con claves: canal, titulo, sinopsis, generos, tipo
    """
    rows = get_sheet_rows()
    lookup = channel_lookup.lower()
    for row in rows:
        # row puede tener longitud variable; aseguramos índices
        col_b = row[1].strip().lower() if len(row) > 1 and row[1] else ""
        if col_b == lookup:
            return {
                "CANAL": col_b,
                "TITULO": row[2].strip() if len(row) > 2 else "",
                "SINOPSIS": row[3].strip() if len(row) > 3 else "",
                "GENEROS": row[4].strip() if len(row) > 4 else "",
                "TIPO": row[5].strip() if len(row) > 5 else ""
            }
    # no encontrado
    return None

# --- Helpers para leer pinned messages del canal ---
URL_REGEX = re.compile(r"https?://[^\s>]+")
def extract_urls_from_text(text: str) -> List[str]:
    return URL_REGEX.findall(text)

async def read_channel_pins(channel: discord.TextChannel) -> Dict[str, Optional[str]]:
    """
    Lee los mensajes fijados (pins) de un canal y busca links relacionados con:
      - catharsis
      - eternal/eternalmangas
      - lectorjpg
      - capibaratraductor
    Devuelve dict con claves LINK_CATH, LINK_ETER, LINK_LEC, LINK_COL (valor string o None)
    """
    found = {
        "LINK_CATH": None,
        "LINK_ETER": None,
        "LINK_LEC": None,
        "LINK_COL": None,
        "LINK_MANGA": None,
        "PRE_ETER": False,
        "PRE_CATH": False,
        "PRE_LEC": False,
        "PRE_COL": False,
        "PRE_MANGA": False
    }
    try:
        pins = await channel.pins()
    except Exception as e:
#        print(f"⚠️ No pude leer pins del canal {channel}: {e}")
        return found

    for msg in pins:
        text = (msg.content or "") + "\n" + " ".join([att.url for att in msg.attachments]) if msg.attachments else (msg.content or "")
        urls = extract_urls_from_text(text)

        # si hay URLs, buscar por dominio
        for u in urls:
            lu = u.lower()
            if "catharsis" in lu and not found["LINK_CATH"]:
                found["LINK_CATH"] = u
            if "eternalmangas" in lu and not found["LINK_ETER"]:
                found["LINK_ETER"] = u
            if any(dom in lu for dom in LEC_DOMAINS) and not found["LINK_LEC"]:
                found["LINK_LEC"] = u
            if "capibara" in lu and not found["LINK_COL"]:
                found["LINK_COL"] = u
            if "mangation.com" in lu and not found["LINK_MANGA"]:
                found["LINK_MANGA"] = u

    # Si no hay URLs, intentar detectar formatos tipo "Eternal: 00" o "Eternal: slug"
        # Buscamos líneas con prefijos conocidos
        lines = (msg.content or "").splitlines()
        for ln in lines:
            ln_stripped = ln.strip()
            # formato "Eternal: slug" -> no es URL, pero puede indicar que existe una referencia
            if ln_stripped.lower().startswith("eternal"):
                parts = ln_stripped.split(":", 1)
                if len(parts) > 1:
                    valor = parts[1].strip().lower()
                    if valor == "00":
                        found["PRE_ETER"] = True
                    elif valor and not found["LINK_ETER"]:
                        found["LINK_ETER"] = valor

            if ln_stripped.lower().startswith("catharsis"):
                parts = ln_stripped.split(":", 1)
                if len(parts) > 1:
                    valor = parts[1].strip().lower()
                    if valor == "00":
                        found["PRE_CATH"] = True
                    elif valor and not found["LINK_CATH"]:
                        found["LINK_CATH"] = valor

            if ln_stripped.lower().startswith("jpg"):
                parts = ln_stripped.split(":", 1)
                if len(parts) > 1:
                    valor = parts[1].strip().lower()
                    if valor == "00":
                        found["PRE_LEC"] = True
                    elif valor and not found["LINK_LEC"]:
                        found["LINK_LEC"] = valor

            if ln_stripped.lower().startswith("capibara"):
                parts = ln_stripped.split(":", 1)
                if len(parts) > 1:
                    valor = parts[1].strip().lower()
                    if valor == "00":
                        found["PRE_COL"] = True
                    elif valor and not found["LINK_COL"]:
                        found["LINK_COL"] = valor
            if ln_stripped.lower().startswith("manga"):
                parts = ln_stripped.split(":", 1)
                if len(parts) > 1:
                    valor = parts[1].strip().lower()
                    if valor == "00":
                        found["PRE_MANGA"] = True
                    elif valor and not found["LINK_MANGA"]:
                        found["LINK_MANGA"] = valor
    return found
async def buscar_portada(channel):
    pins = await channel.pins()
    for msg in pins:
        if (msg.content or "").strip().upper() != "PORTADA":
            continue
        if not msg.attachments:
            print("⚠️ No tiene adjuntos.")
            return None
        return msg.attachments[0]
    return None
def lobotomizar_cath_link(original_url: str) -> str:
    """
    🌸 Editado por Rami
    Convierte links antiguos de Catharsis:
        https://catharsisworld.dig-it.info/serie/mi-manga/
        ↓
        https://newcatharsis.dig-it.info/manga/mi-manga
    Si ya es NewCatharsis, no lo modifica.
    """
    if not original_url:
        return original_url
    try:
        parsed = urlparse(original_url)
        # ---------------------------------------------
        # Ya está en el dominio nuevo
        # ---------------------------------------------
        if parsed.netloc.lower() == "newcatharsis.dig-it.info":
            return original_url
        # ---------------------------------------------
        # Extraer ruta
        # ---------------------------------------------
        path = parsed.path.strip("/")
        # ---------------------------------------------
        # Formato antiguo:
        # /serie/slug
        # ---------------------------------------------
        if path.startswith("serie/"):
            slug = path[len("serie/"):].strip("/")
            if slug:
                nuevo_url = (
                    f"{LOBOTOMIA_CATH_DOMAIN}/manga/{slug}"
                )

                return nuevo_url
        # ---------------------------------------------
        # Si no sabemos transformarlo, no tocarlo
        # ---------------------------------------------
        return original_url
    except Exception as e:
        print(f"⚠️ Error lobotomizando Catharsis: {e}")
        return original_url
async def resolve_cath_domain(original_url: str) -> str:
    """
    🌸 Editado por Rami
    Normaliza el enlace de Catharsis.
    Cuando LOBOTOMIA = 1, convierte cualquier URL antigua
    al formato de NewCatharsis.
    """
    if not original_url:
        return original_url
    if LOBOTOMIA == 1:
        return lobotomizar_cath_link(original_url)
    return original_url
# Normalizar dominio Catharsis si hace falta
# 🌸 Editado por Rami
def normalize_cath_link(url_or_text: str) -> str:
    if not url_or_text:
        return url_or_text

    if LOBOTOMIA == 1:
        return lobotomizar_cath_link(url_or_text)
    return url_or_text
async def resolve_lec_domain(original_url: str) -> str:
    if not original_url:
        return None

    # 1 — Probar el link tal cual
    if check_alive(original_url):
        return original_url

    # 2 — Intentar con dominios alternativos
    try:
        parsed = urlparse(original_url)
        original_domain = parsed.netloc.lower()
    except:
        return original_url

    for dom in LEC_DOMAINS:
        if dom == original_domain:
            continue

        test_url = url_with_domain(original_url, dom)
        if check_alive(test_url):
            return test_url

    return original_url
    
# --- Construcción del diccionario final de variables ---
async def build_variables_for_channel(ctx: commands.Context, channel_input: str) -> Dict[str, Any]:
    """
    Dado el input del usuario para canal (por ejemplo "#por-tu-destino" o "<#id>"), construye
    el diccionario con todas las variables: fijas + semifijas desde sheet + semifijas desde pins.
    """
    # 1) Normalizar input
    norm = normalize_channel_name(channel_input)
    # 2) Resolver canal: puede ser id o nombre
    target_channel = None
    if re.fullmatch(r"\d+", norm):
        # es un id
        ch_id = int(norm)
        target_channel = bot.get_channel(ch_id)
    else:
        # buscar por nombre en los guilds que tenemos
        for g in bot.guilds:
            for ch in g.text_channels:
                if ch.name.lower() == norm:
                    target_channel = ch
                    break
            if target_channel:
                break

    if not target_channel:
        raise ValueError("CANAL_NO_ENCONTRADO")

    # 3) Leer sheet usando el nombre del canal tal como aparece en la hoja (col B)
    sheet_lookup = target_channel.name.lower()
    sheet_row = find_project_row_by_channel(sheet_lookup)
    if not sheet_row:
        # intentar con "#name"
        sheet_row = find_project_row_by_channel(f"#{sheet_lookup}")

    # 4) Leer pins del canal
    pin_vars = await read_channel_pins(target_channel)

    # Normalizar cath link si existe
    if pin_vars.get("LINK_CATH"):
        pin_vars["LINK_CATH"] = normalize_cath_link(pin_vars["LINK_CATH"])

    # 5) Merge final
    final = {
        # fijas
        "LINK_TELE": LINK_TELE,
        "LINK_DIS": LINK_DIS,
        "LINK_GLOBAL_ETER": LINK_GLOBAL_ETER,
        "LINK_GLOBAL_CATH": LINK_GLOBAL_CATH,
        "LINK_GLOBAL_LEC": LINK_GLOBAL_LEC,
        "LINK_GLOBAL_COL": LINK_GLOBAL_COL,
        "LINK_GLOBAL_MANGA": LINK_GLOBAL_MANGA,
        # semifijas desde sheet (pueden ser None)
        "TITULO": sheet_row["TITULO"] if sheet_row else None,
        "SINOPSIS": sheet_row["SINOPSIS"] if sheet_row else None,
        "GENEROS": sheet_row["GENEROS"] if sheet_row else None,
        "TIPO": sheet_row["TIPO"] if sheet_row else None,
        # semifijas desde pins
        "LINK_CATH": pin_vars.get("LINK_CATH"),
        "LINK_ETER": pin_vars.get("LINK_ETER"),
        "LINK_LEC": pin_vars.get("LINK_LEC"),
        "LINK_COL": pin_vars.get("LINK_COL"),
        "LINK_MANGA": pin_vars.get("LINK_MANGA"),
        # detalle del canal
        "CHANNEL_OBJ": target_channel,
        "CHANNEL_NAME": target_channel.name
    }
    return final

# --- Render de plantilla_fb ---
def render_plantilla_fb(vars_dict: Dict[str, Any], cap_text: str, caps_word: str, use_links: bool) -> str:
    def safe(k):
        v = vars_dict.get(k)
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v

    enlaces = []

    if use_links:
        if safe("LINK_CATH"):  enlaces.append(f"✦ {safe('LINK_CATH')}")
        if safe("LINK_ETER"):  enlaces.append(f"✦ {safe('LINK_ETER')}")
        if safe("LINK_LEC"):   enlaces.append(f"✦ {safe('LINK_LEC')}")
        if safe("LINK_COL"):   enlaces.append(f"✦ {safe('LINK_COL')}")
        if safe("LINK_MANGA"):   enlaces.append(f"✦ {safe('LINK_MANGA')}")
    else:
        if safe("LINK_CATH"):  enlaces.append("✦ ¡Búscanos en CatharsisWorld!")
        if safe("LINK_ETER"):  enlaces.append("✦ ¡Búscanos en EternalMangas!")
        if safe("LINK_LEC"):   enlaces.append("✦ ¡Búscanos en VisorJPG!")
        if safe("LINK_COL"):   enlaces.append("✦ ¡Búscanos en CapibaraTraductor!")
        if safe("LINK_MANGA"):   enlaces.append("✦ ¡Búscanos en Mangation!")

    enlaces_texto = "\n".join(enlaces) if enlaces else "✦ [No hay enlaces]"

    titulo  = safe("TITULO")  or "[SIN_TITULO]"
    sinop   = safe("SINOPSIS") or "[SIN_SINOPSIS]"
    generos = safe("GENEROS") or "[SIN_GENEROS]"
    tipo    = safe("TIPO")    or "[SIN_TIPO]"

    return (
f"🌹⋆｡°✩ ˚｡⋆ 𝓐𝓬𝓽𝓾𝓪𝓵𝓲𝔃𝓪𝓬𝓲𝓸𝓷 ⋆｡°✩ ˚｡⋆🌹\n"
f"༺📘༻ **{titulo}** ༺📘༻\n"
f"┏━━━━━━༻❁༺━━━━━━┓\n"
f"🖋 {caps_word} {cap_text}\n"
f"┗━━━━━━༻❁༺━━━━━━┛\n"
f"🌐 Lectura disponible en:\n"
f"{enlaces_texto}\n"
f"꧁─────────────✧─────────────꧂\n"
f"🗝          Sinopsis\n"
f"{sinop}\n"
f"꧁─────────────✧─────────────꧂\n\n"
f"🎀 Géneros: {generos}\n"
f"📚 Formato: {tipo}\n"
f"💬 Conéctate con nosotros en Telegram y Discord:\n"
f"➤ {safe('LINK_TELE')}\n"
f"➤ {safe('LINK_DIS')}\n"
f"✦───༺♡༻───✦\n\n"
f"#CapítuloNuevo #Manhwa #BreakScan"
    )

# --- Render de plantilla_dis ---
def render_plantilla_dis(vars_dict: Dict[str, Any], cap_text: str, caps_word: str, use_links: bool) -> str:
    def safe(k):
        v = vars_dict.get(k)
        if v is None or (isinstance(v, str) and not v.strip()):
            return None
        return v
    enlaces = []

    if use_links:
        if safe("LINK_CATH"):  enlaces.append(f"✦ {safe('LINK_CATH')}")
        if safe("LINK_ETER"):  enlaces.append(f"✦ {safe('LINK_ETER')}")
        if safe("LINK_LEC"):   enlaces.append(f"✦ {safe('LINK_LEC')}")
        if safe("LINK_COL"):   enlaces.append(f"✦ {safe('LINK_COL')}")
        if safe("LINK_MANGA"):   enlaces.append(f"✦ {safe('LINK_MANGA')}")
    else:
        if safe("LINK_CATH"):  enlaces.append("✦ ¡Búscanos en CatharsisWorld!")
        if safe("LINK_ETER"):  enlaces.append("✦ ¡Búscanos en EternalMangas!")
        if safe("LINK_LEC"):   enlaces.append("✦ ¡Búscanos en VisorJPG!")
        if safe("LINK_COL"):   enlaces.append("✦ ¡Búscanos en CapibaraTraductor!")
        if safe("LINK_MANGA"):  enlaces.append("✦ ¡Búscanos en Mangation!")

    enlaces_texto = "\n".join(enlaces) if enlaces else "✦ [No hay enlaces]"

    titulo = safe("TITULO") or "[SIN_TITULO]"

    return (
f"# @everyone,\n"
f"🌹 𝓐𝓬𝓽𝓾𝓪𝓵𝓲𝔃𝓪𝓬𝓲𝓸𝓷 🌹\n"
f"## ༺📘༻ **{titulo}** ༺📘༻\n\n"
f"🖋 {caps_word} {cap_text}\n\n"
f"🌐 Lectura disponible en:\n"
f"{enlaces_texto}\n"
f"# Muchas gracias por su apoyo 💖\n"
    )

# --- Render de plantilla_tel ---
def render_plantilla_tel(vars_dict: Dict[str, Any], cap_text: str, caps_word: str, choice: str, use_links: bool) -> str:
    titulo = (vars_dict.get("TITULO") or "[SIN_TITULO]").strip().upper()

    # 🔥 línea fija
    linea = "✨━━━━━━━━━━━━━━━✨"

    enlaces = []

    if use_links:
        for k in ("LINK_CATH", "LINK_ETER", "LINK_LEC", "LINK_COL", "LINK_MANGA"):
            v = vars_dict.get(k)
            if v: enlaces.append(v)
    else:
        if vars_dict.get("LINK_CATH"): enlaces.append("¡Búscanos en CatharsisWorld!")
        if vars_dict.get("LINK_ETER"): enlaces.append("¡Búscanos en EternalMangas!")
        if vars_dict.get("LINK_LEC"):  enlaces.append("¡Búscanos en VisorJPG!")
        if vars_dict.get("LINK_COL"):  enlaces.append("¡Búscanos en CapibaraTraductor!")
        if vars_dict.get("LINK_MANGA"):  enlaces.append("¡Búscanos en Mangation!")

    enlaces_texto = "\n".join(enlaces) if enlaces else "[No hay enlaces]"

    disponible_text = "𝔂𝓪 𝓭𝓲𝓼𝓹𝓸𝓷𝓲𝓫𝓵𝓮" if choice == "1" else "𝔂𝓪 𝓭𝓲𝓼𝓹𝓸𝓷𝓲𝓫𝓵𝓮𝓼"

    return (
f"✨ ¡Buenas buenas, gente hermosa! ✨\n"
f"🔔 ¡Habemus actualización! 🔔\n\n"
f"{linea}\n"
f"**{titulo}**\n"
f"{linea}\n\n"
f"📘 {caps_word} {cap_text} {disponible_text}\n\n"
f"📍 LÉELO AQUÍ:\n"
f"{enlaces_texto}\n\n"
f"¡Gracias por su paciencia, por leer y por todos esos comentarios que nos motivan! 💫"
    )

# --- Render de plantilla_cath ---
def render_plantilla_cath(vars_dict: Dict[str, Any], cap_text: str) -> str:
    """
    Rellena la plantilla_cath usando las variables encontradas.
    Si falta alguna semifija, la reemplaza por un placeholder visible.
    """
    def safe(k):
        v = vars_dict.get(k)
        if v is None or (isinstance(v, str) and not v.strip()):
            return f"[NO_{k}]"
        return v

    texto_cath = (
f"### 📢 <@&1339346858459402353> de: Break Scan\n"
f"# 📚 {safe('TITULO')}\n"
f"- 🔹 **Capítulo(s) actualizado:** {cap_text} 💖\n"
f"- 🔸 **Ver en:** {safe('LINK_GLOBAL_CATH')}\n"
f"## ¡Muchas gracias por el apoyo, disfrútenlo!"
    )
    return texto_cath

# --- Render de plantilla_eter ---
def render_plantilla_eter(vars_dict: Dict[str, Any], cap_text: str, caps_word_text: str) -> str:
    """
    Rellena la plantilla_eter.
    Se usa solo si existe LINK_ETER en los fijados.
    """
    def safe(k):
        v = vars_dict.get(k)
        if v is None or (isinstance(v, str) and not v.strip()):
            return f"[NO_{k}]"
        return v

    texto_eter = (
f"@everyone\n"
f"**{caps_word_text} {cap_text}**\n"
f"## 📖✨ **{safe('TITULO')}** ✨📖\n"
f"🔗 Link: 👉 {safe('LINK_ETER')}\n\n"
f"🎀━━━━━━━━━━━━━━━━━🎀"
    )
    return texto_eter
    
# --- Render de plantilla_lec ---
def render_plantilla_lec(vars_dict: Dict[str, Any], cap_text: str, caps_word_text: str) -> str:
    """
    Rellena la plantilla_lec.
    Se usa solo si existe LINK_LEC en los fijados.
    """
    def safe(k):
        v = vars_dict.get(k)
        if v is None or (isinstance(v, str) and not v.strip()):
            return f"[NO_{k}]"
        return v

    texto_lec = (
f"@everyone\n"
f"**{caps_word_text} {cap_text}**\n"
f"## 📖✨ **{safe('TITULO')}** ✨📖\n"
f"🔗 Link: 👉 {safe('LINK_LEC')}\n\n"
f"🎀━━━━━━━━━━━━━━━━━🎀"
    )
    return texto_lec

# --- Render de plantilla_col ---
def render_plantilla_col(vars_dict: Dict[str, Any], cap_text: str, caps_word_text: str) -> str:
    """
    Rellena la plantilla_col.
    Se usa solo si existe LINK_col en los fijados.
    """
    def safe(k):
        v = vars_dict.get(k)
        if v is None or (isinstance(v, str) and not v.strip()):
            return f"[NO_{k}]"
        return v

    texto_col = (
f"@everyone\n"
f"**{caps_word_text} {cap_text}**\n"
f"## 📖✨ **{safe('TITULO')}** ✨📖\n"
f"🔗 Link: 👉 {safe('LINK_COL')}\n\n"
f"🎀━━━━━━━━━━━━━━━━━🎀"
    )
    return texto_col
# --- Render de plantilla_manga ---
def render_plantilla_manga(vars_dict: Dict[str, Any], cap_text: str, caps_word_text: str) -> str:
    def safe(k):
        v = vars_dict.get(k)
        if v is None or (isinstance(v, str) and not v.strip()):
            return f"[NO_{k}]"
        return v
    texto_manga = (
f"@everyone\n"
f"**{caps_word_text} {cap_text}**\n"
f"## 📖✨ **{safe('TITULO')}** ✨📖\n"
f"🔗 Link: 👉 {safe('LINK_MANGA')}\n\n"
f"🎀━━━━━━━━━━━━━━━━━🎀"
    )
    return texto_manga

# Funciones de Saku_Assist
def obtener_id_asignado(valor):
    """
    Extrae el ID de Discord de campos como:
    le_roiz / 641362442701766698
    """
    if not valor:
        return ""
    partes = str(valor).split("/")
    posible_id = partes[-1].strip()
    return posible_id if posible_id.isdigit() else ""
def obtener_idioma(row):
    """
    H: KR
    I: ING
    J: INDO
    K: CHIN
    Solo devuelve un idioma si existe exactamente un 1.
    """
    idiomas = ["KR", "ING", "INDO", "CHIN"]
    seleccionados = []
    for indice, idioma in enumerate(idiomas, start=7):
        valor = str(row[indice]).strip().upper()
        if valor in ("1", "1.0"):
            seleccionados.append(idioma)
    if len(seleccionados) == 1:
        return seleccionados[0]
    return "—"
def formato_capitulo(valor):
    try:
        numero = float(valor)
        return str(int(numero)) if numero.is_integer() else str(numero)
    except (ValueError, TypeError):
        return str(valor)
def construir_tabla(headers, datos):
    """
    Construye una tabla ASCII con anchos dinámicos.
    """
    if not datos:
        return ""
    anchos = [
        max(len(str(fila[i])) for fila in [headers] + datos)
        for i in range(len(headers))
    ]
    def separador():
        return "+" + "+".join(
            "-" * (ancho + 2) for ancho in anchos
        ) + "+"
    def fila_texto(fila):
        return "| " + " | ".join(
            str(fila[i]).ljust(anchos[i])
            for i in range(len(headers))
        ) + " |"
    lineas = [
        separador(),
        fila_texto(headers),
        separador()
    ]
    for fila in datos:
        lineas.append(fila_texto(fila))
        lineas.append(separador())
    return "\n".join(lineas)
async def enviar_tabla(ctx, texto):
    """
    Divide las tablas sin cortar filas ni bloques de código.
    """
    lineas = texto.splitlines()
    chunk = ""
    for linea in lineas:
        candidato = chunk + linea + "\n"
        if len(candidato) > 1800 and chunk:
            await ctx.send(f"```{chunk}```")
            chunk = ""
        chunk += linea + "\n"
    if chunk:
        await ctx.send(f"```{chunk}```")
def obtener_asignaciones_personales(discord_id):
    data = sheet.values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{SHEET_NAME3}!A:Y"
    ).execute()
    rows = data.get("values", [])
    asignaciones = []
    orden_roles = [
        ("TRAD", 4, 11),
        ("CLEAN", 5, 12),
        ("TYPE", 6, 13)
    ]
    for i in range(1, len(rows)):
        row = rows[i] + [""] * max(0, 24 - len(rows[i]))
        proyecto = recortar_proyecto(row[1])[:15]
        capitulo = row[2]
        cap_num = parse_cap(capitulo)
        if cap_num is None:
            continue
        for rol, col_estado, col_usuario in orden_roles:
            estado = str(row[col_estado]).strip().upper()
            if not estado.startswith("ASIGNADO"):
                continue
            usuario_id = obtener_id_asignado(
                row[col_usuario]
            )
            if usuario_id != str(discord_id):
                continue
            # El idioma solo se muestra para TRAD
            idioma = obtener_idioma(row) if rol == "TRAD" else ""
            asignaciones.append({
                "rol": rol,
                "proyecto": proyecto,
                "capitulo": capitulo,
                "cap_num": cap_num,
                "idioma": idioma
            })
    return asignaciones
def validar_asignacion_assist(
    discord_id,
    canal,
    rol,
    capitulo,
    idioma=None
):
    """
    Comprueba directamente en ASIGNACIONES que el usuario
    tenga asignado el proyecto, capítulo y rol solicitados.
    Utiliza el nombre COMPLETO del proyecto de la hoja,
    no la abreviación utilizada en la cuadrícula.
    """
    resultado = {
        "ok": False,
        "motivo": None,
        "proyecto": None,
        "capitulo": None,
        "rol": rol,
        "idioma": None
    }
    rol = str(rol).strip().upper()
    idioma = str(idioma or "").strip().upper()
    # 1. VALIDAR ROL
    columnas = {
        "TRAD": (4, 11),
        "CLEAN": (5, 12)
    }
    if rol not in columnas:
        resultado["motivo"] = (
            "Rol no válido para NANI ASSIST. "
            "Por ahora solamente están habilitados TRAD y CLEAN."
        )
        return resultado
    # 2. VALIDAR IDIOMA
    idiomas_validos = ["KR", "ING", "INDO", "CHIN"]
    if rol == "TRAD":
        if idioma not in idiomas_validos:
            resultado["motivo"] = (
                "Para TRAD debes indicar un idioma válido: "
                "KR, ING, INDO o CHIN."
            )
            return resultado
    elif idioma:
        resultado["motivo"] = (
            "CLEAN no necesita idioma. "
            "Utiliza el comando sin ese argumento."
        )
        return resultado
    # 3. VALIDAR CAPÍTULO
    cap_solicitado = parse_cap(capitulo)
    if cap_solicitado is None:
        resultado["motivo"] = (
            f"El capítulo '{capitulo}' no tiene un formato válido."
        )
        return resultado
    # 4. LEER ASIGNACIONES
    try:
        data = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME3}!A:Y"
        ).execute()
        rows = data.get("values", [])
    except Exception as e:
        resultado["motivo"] = (
            f"No pude consultar ASIGNACIONES: {e}"
        )
        return resultado
    # 5. COMPARAR PROYECTO, CAPÍTULO Y USUARIO
    canal_normalizado = normalizar_nombre_drive(canal.name)
    col_estado, col_usuario = columnas[rol]
    coincidencias = []
    for i in range(1, len(rows)):
        row = rows[i] + [""] * max(0, 24 - len(rows[i]))
        proyecto_original = str(row[1]).strip()
        if not proyecto_original:
            continue
        # Comparar el nombre completo, sin la almohadilla
        proyecto_normalizado = normalizar_nombre_drive(
            proyecto_original.lstrip("#")
        )
        if proyecto_normalizado != canal_normalizado:
            continue
        cap_fila = parse_cap(row[2])
        if cap_fila is None or cap_fila != cap_solicitado:
            continue
        estado = str(row[col_estado]).strip().upper()
        if not estado.startswith("ASIGNADO"):
            continue
        usuario_id = obtener_id_asignado(row[col_usuario])
        if usuario_id != str(discord_id):
            continue
        # --------------------------------------------------
        # 6. VALIDAR IDIOMA DE TRAD
        # --------------------------------------------------
        idioma_fila = ""
        if rol == "TRAD":
            idioma_fila = obtener_idioma(row)
            if idioma_fila != idioma:
                continue
        coincidencias.append({
            "proyecto": proyecto_original,
            "capitulo": formato_capitulo(row[2]),
            "rol": rol,
            "idioma": idioma_fila
        })
    # 7. RESULTADO
    if not coincidencias:
        resultado["motivo"] = (
            "No encontré una asignación activa que coincida "
            "con tu usuario, proyecto, capítulo, rol e idioma."
        )
        return resultado
    if len(coincidencias) > 1:
        resultado["motivo"] = (
            "Encontré varias asignaciones coincidentes. "
            "No continuaré para evitar procesar una solicitud ambigua."
        )
        return resultado
    resultado.update(coincidencias[0])
    resultado["ok"] = True
    print(
        f"✅ ASSIST → Asignación validada\n"
        f"   Usuario: {discord_id}\n"
        f"   Proyecto: {resultado['proyecto']}\n"
        f"   Rol: {rol}\n"
        f"   Capítulo: {resultado['capitulo']}\n"
        f"   Idioma: {resultado['idioma'] or 'N/A'}"
    )
    return resultado
def normalizar_nombre_drive(nombre):
    """
    Normaliza nombres para comparar carpetas:
    - Minúsculas.
    - Sin acentos.
    - Espacios y guiones uniformes.
    """
    nombre = str(nombre).strip().lower()
    nombre = unicodedata.normalize("NFKD", nombre)
    nombre = "".join(
        c for c in nombre
        if not unicodedata.combining(c)
    )
    nombre = re.sub(r"[_\s]+", "-", nombre)
    nombre = re.sub(r"-+", "-", nombre)
    return nombre.strip("-")
def coincide_capitulo_drive(nombre, capitulo):
    """
    Comprueba si el nombre de una carpeta corresponde
    exactamente al capítulo solicitado.
    Ejemplos para capítulo 13:
        13
        RR-13
        Capitulo 13
        Chapter 13
    No acepta:
        130
        13.1
        Chapter 130
    """
    nombre = normalizar_nombre_drive(nombre)
    capitulo = str(capitulo).strip()
    try:
        numero = float(capitulo)
        if numero.is_integer():
            capitulo = str(int(numero))
        else:
            capitulo = str(numero)
    except (ValueError, TypeError):
        return False
    patron = (
        r"(?<![\d.])"
        + re.escape(capitulo)
        + r"(?![\d.])"
    )
    return re.search(patron, nombre) is not None
def listar_elementos_drive(service, folder_id):
    """
    Obtiene todos los elementos de una carpeta,
    incluyendo resultados paginados.
    """
    elementos = []
    page_token = None
    while True:
        respuesta = service.files().list(
            q=f"'{folder_id}' in parents and trashed=false",
#            fields="nextPageToken,files(id,name,mimeType,size)",
            fields="nextPageToken,files(id,name,mimeType,size,owners(emailAddress))",
            pageSize=1000,
            pageToken=page_token
        ).execute()
        elementos.extend(respuesta.get("files", []))
        page_token = respuesta.get("nextPageToken")
        if not page_token:
            break
    return elementos
# 💖 Editado por Rami
def validar_carpeta_clean_drive(service, elementos_padre, capitulo):
    """
    Busca CLEAN o Limpieza al mismo nivel que RAW.
    Comprueba si ya existe una carpeta con el nombre exacto
    del capítulo solicitado y si contiene imágenes.
    Devuelve el ID de CLEAN/Limpieza para reutilizarlo
    posteriormente durante la subida de resultados.
    """
    resultado = {
        "ok": False,
        "motivo": None,
        "clean_id": None,
        "clean_nombre": None,
        "capitulo_terminado": False
    }
    MIME_CARPETA = "application/vnd.google-apps.folder"
    # --------------------------------------------------
    # 1. LOCALIZAR CLEAN / LIMPIEZA
    # --------------------------------------------------
    carpetas_clean = [
        item for item in elementos_padre
        if item["mimeType"] == MIME_CARPETA
        and normalizar_nombre_drive(item["name"]) in (
            "clean",
            "limpieza",
            "limpios"
        )
    ]
    if not carpetas_clean:
        resultado["motivo"] = (
            "No encontré ninguna carpeta CLEAN o Limpieza "
            "al mismo nivel que RAW."
        )
        return resultado
    if len(carpetas_clean) > 1:
        resultado["motivo"] = (
            "Encontré varias carpetas CLEAN/Limpieza. "
            "No puedo determinar cuál utilizar."
        )
        return resultado
    carpeta_clean = carpetas_clean[0]
    resultado["clean_id"] = carpeta_clean["id"]
    resultado["clean_nombre"] = carpeta_clean["name"]
    # --------------------------------------------------
    # 2. LEER CONTENIDO DE CLEAN / LIMPIEZA
    # --------------------------------------------------
    try:
        elementos_clean = listar_elementos_drive(
            service,
            carpeta_clean["id"]
        )
    except Exception as e:
        resultado["motivo"] = (
            f"No pude consultar la carpeta "
            f"{carpeta_clean['name']}: {e}"
        )
        return resultado
    # --------------------------------------------------
    # 3. BUSCAR EL CAPÍTULO EXACTO O PROCESADO (_PR)
    # --------------------------------------------------
    capitulo_normalizado = normalizar_nombre_drive(
        formato_capitulo(capitulo)
    )
    carpetas_capitulo = [
        item for item in elementos_clean
        if (
            item["mimeType"] == MIME_CARPETA
            and normalizar_nombre_drive(item["name"]) in (
                capitulo_normalizado,
                f"{capitulo_normalizado}-pr"
            )
        )
    ]
    if len(carpetas_capitulo) > 1:
        resultado["motivo"] = (
            f"Encontré varias carpetas correspondientes "
            f"al capítulo {capitulo} dentro de "
            f"{carpeta_clean['name']}."
        )
        return resultado
    if carpetas_capitulo:
        carpeta_cap = carpetas_capitulo[0]
        nombre_capitulo = normalizar_nombre_drive(
            carpeta_cap["name"]
        )
        # --------------------------------------------------
        # 4. DETECTAR CAPÍTULO PROCESADO POR ASSIST
        # --------------------------------------------------
        if nombre_capitulo.endswith("-pr"):
            resultado["capitulo_terminado"] = True
            resultado["motivo"] = (
                f"El capítulo {capitulo} ya fue procesado "
                f"anteriormente por NANI ASSIST "
                f"({carpeta_cap['name']})."
            )
            return resultado
        # --------------------------------------------------
        # 5. COMPROBAR SI CONTIENE IMÁGENES
        # --------------------------------------------------
        try:
            elementos_cap = listar_elementos_drive(
                service,
                carpeta_cap["id"]
            )
        except Exception as e:
            resultado["motivo"] = (
                f"No pude revisar el capítulo terminado: {e}"
            )
            return resultado
        extensiones_imagen = (
            ".jpg",
            ".jpeg",
            ".png",
            ".webp"
        )
        imagenes = [
            item for item in elementos_cap
            if (
                item["mimeType"].startswith("image/")
                or item["name"].lower().endswith(
                    extensiones_imagen
                )
            )
        ]
        if imagenes:
            resultado["capitulo_terminado"] = True
            resultado["motivo"] = (
                f"El capítulo {capitulo} ya tiene "
                f"{len(imagenes)} imágenes dentro de "
                f"{carpeta_clean['name']}. "
                "Se considera terminado y no puede procesarse nuevamente."
            )
            return resultado
    # --------------------------------------------------
    # 6. VALIDACIÓN CORRECTA
    # --------------------------------------------------
    resultado["ok"] = True
    print(
        f"✅ CLEAN → Carpeta validada\n"
        f"   Carpeta: {resultado['clean_nombre']}\n"
        f"   ID: {resultado['clean_id']}\n"
        f"   Capítulo terminado: NO"
    )
    return resultado
async def encontrar_drive_raw(channel, capitulo, rol="TRAD"):
    """
    Busca:
        1. Enlaces de Drive en los mensajes fijados.
        2. Carpeta RAW.
        3. Carpeta del capítulo solicitado.
        4. Archivos dentro del capítulo.
    Devuelve un diccionario con el resultado.
    No modifica ni crea archivos.
    """
    resultado = {
        "ok": False,
        "motivo": None,
        "drive_id": None,
        "clean_id": None,
        "clean_nombre": None,
        "raw_id": None,
        "raw_nombre": None,
        "capitulo_id": None,
        "capitulo_nombre": None,
        "archivos": [],
        "total_archivos": 0
    }
    # 1. LEER MENSAJES FIJADOS
    try:
        pins = await channel.pins()
    except Exception as e:
        resultado["motivo"] = f"No pude leer los mensajes fijados: {e}"
        return resultado
    drive_links = []
    for msg in pins:
        texto = (
            (msg.content or "")
            + "\n"
            + " ".join(att.url for att in msg.attachments)
        )
        links = extract_drive_links(texto)
        for link in links:
            if link not in drive_links:
                drive_links.append(link)
    if not drive_links:
        resultado["motivo"] = (
            "No encontré ningún enlace de Google Drive "
            "en los mensajes fijados."
        )
        return resultado
    # 2. AUTENTICACIÓN
    try:
        creds = authenticate_assist()
        service = build("drive", "v3", credentials=creds)
    except Exception as e:
        resultado["motivo"] = f"Error de autenticación de Drive: {e}"
        return resultado
    # 3. BUSCAR CARPETA RAW
    carpetas_raw = []
    for link in drive_links:
        folder_id = extract_id(link)
        if not folder_id:
            continue
        try:
            elementos = listar_elementos_drive(service, folder_id)
            for item in elementos:
                if item["mimeType"] != "application/vnd.google-apps.folder":
                    continue
                if normalizar_nombre_drive(item["name"]) == "raw":
                    carpetas_raw.append({
                        "drive_id": folder_id,
                        "raw_id": item["id"],
                        "raw_nombre": item["name"],
                        "elementos_padre": elementos
                    })
        except Exception as e:
            print(
                f"⚠️ Drive → Error revisando carpeta "
                f"{folder_id}: {e}"
            )
    if not carpetas_raw:
        resultado["motivo"] = (
            "No encontré ninguna carpeta RAW "
            "dentro de los enlaces fijados."
        )
        return resultado
    # Evitar seleccionar una RAW arbitrariamente
    if len(carpetas_raw) > 1:
        resultado["motivo"] = (
            f"Encontré {len(carpetas_raw)} carpetas RAW. "
            "No puedo determinar cuál corresponde al proyecto."
        )
        resultado["coincidencias_raw"] = carpetas_raw
        return resultado
    raw = carpetas_raw[0]
    resultado["drive_id"] = raw["drive_id"]
    resultado["raw_id"] = raw["raw_id"]
    resultado["raw_nombre"] = raw["raw_nombre"]
    # 4. BUSCAR CAPÍTULO
    try:
        elementos_raw = listar_elementos_drive(
            service,
            raw["raw_id"]
        )
    except Exception as e:
        resultado["motivo"] = f"Error leyendo RAW: {e}"
        return resultado
    carpetas_capitulo = []
    for item in elementos_raw:
        if item["mimeType"] != "application/vnd.google-apps.folder":
            continue
        if coincide_capitulo_drive(item["name"], capitulo):
            carpetas_capitulo.append(item)
    if not carpetas_capitulo:
        resultado["motivo"] = (
            f"No encontré el capítulo {capitulo} "
            "dentro de RAW."
        )
        return resultado
    if len(carpetas_capitulo) > 1:
        resultado["motivo"] = (
            f"Encontré varias carpetas que coinciden "
            f"con el capítulo {capitulo}."
        )
        resultado["coincidencias_capitulo"] = [
            {
                "id": item["id"],
                "nombre": item["name"]
            }
            for item in carpetas_capitulo
        ]
        return resultado
    carpeta_cap = carpetas_capitulo[0]
    resultado["capitulo_id"] = carpeta_cap["id"]
    resultado["capitulo_nombre"] = carpeta_cap["name"]
    # 5. COMPROBAR ARCHIVOS
    try:
        elementos_cap = listar_elementos_drive(
            service,
            carpeta_cap["id"]
        )
    except Exception as e:
        resultado["motivo"] = (
            f"Error leyendo la carpeta del capítulo: {e}"
        )
        return resultado
    archivos = [
        item for item in elementos_cap
        if item["mimeType"] != "application/vnd.google-apps.folder"
    ]
    if not archivos:
        resultado["motivo"] = (
            f"La carpeta del capítulo {capitulo} existe, "
            "pero no contiene archivos."
        )
        return resultado
    # 5.1. VALIDAR PROPIETARIOS DE TODAS LAS IMÁGENES RAW
    try:
        imagenes_raw = obtener_imagenes_raw_recursivas(
            service,
            carpeta_cap["id"]
        )

        resultado_propietarios = validar_propietarios_imagenes_assist(
            imagenes_raw
        )

    except Exception as e:
        resultado["motivo"] = (
            "No pude verificar los propietarios de todas "
            "las imágenes RAW. Por seguridad, se cancela "
            "la operación."
        )

        print(
            "🚨 ASSIST → ERROR VALIDANDO PROPIETARIOS RAW\n"
            f"   Capítulo: {carpeta_cap['name']}\n"
            f"   Error: {e}"
        )

        return resultado

    if not resultado_propietarios["ok"]:

        resultado["motivo"] = (
            "La carpeta RAW contiene imágenes cuyo propietario "
            "no está autorizado o no pudo verificarse. "
            "La operación ha sido cancelada."
        )

        print(
            "⛔ ASSIST → VALIDACIÓN DE PROPIETARIOS RECHAZADA\n"
            f"   Capítulo: {carpeta_cap['name']}\n"
            f"   Imágenes revisadas: "
            f"{resultado_propietarios['total_imagenes']}\n"
            f"   Imágenes rechazadas: "
            f"{len(resultado_propietarios['rechazadas'])}"
        )

        for imagen in resultado_propietarios["rechazadas"]:
            print(
                f"   ⛔ Archivo: {imagen['nombre']}\n"
                f"      ID: {imagen['id']}\n"
                f"      Motivo: {imagen['motivo']}\n"
                f"      Propietarios: "
                f"{imagen.get('propietarios', ['No disponible'])}"
            )

        return resultado

    print(
        "✅ ASSIST → PROPIETARIOS RAW AUTORIZADOS\n"
        f"   Capítulo: {carpeta_cap['name']}\n"
        f"   Imágenes verificadas: "
        f"{resultado_propietarios['total_imagenes']}"
    )
    # 6. RESULTADO CORRECTO
    resultado["archivos"] = archivos
    resultado["total_archivos"] = len(archivos)
    # --------------------------------------------------
    # 7. VALIDAR CLEAN / LIMPIEZA SI EL ROL ES CLEAN
    # --------------------------------------------------
    if rol == "CLEAN":
        resultado_clean = validar_carpeta_clean_drive(
            service,
            raw["elementos_padre"],
            capitulo
        )
        if not resultado_clean["ok"]:
            resultado["motivo"] = resultado_clean["motivo"]
            print(
                f"⛔ CLEAN → Solicitud detenida\n"
                f"   Motivo: {resultado_clean['motivo']}"
            )
            return resultado
        # Guardar el ID para la futura subida a Drive
        resultado["clean_id"] = resultado_clean["clean_id"]
        resultado["clean_nombre"] = resultado_clean["clean_nombre"]
    # --------------------------------------------------
    # 8. RESULTADO CORRECTO
    # --------------------------------------------------
    resultado["ok"] = True
    print(
        f"✅ Drive → RAW validado\n"
        f"   RAW: {raw['raw_nombre']}\n"
        f"   Capítulo: {carpeta_cap['name']}\n"
        f"   Archivos: {len(archivos)}"
    )
    return resultado
# 💖 Editado por Rami
def descargar_carpeta_drive(service, folder_id, destino, permitir_subcarpetas=True):
    """
    Descarga recursivamente el contenido de una carpeta de Drive.
    Conserva las subcarpetas y mide el tiempo y tamaño descargado.
    No modifica los archivos originales de Drive.
    """
    destino = Path(destino)
    destino.mkdir(parents=True, exist_ok=True)
    inicio = time.perf_counter()
    total_archivos = 0
    total_bytes = 0
    errores = []
    MIME_CARPETA = "application/vnd.google-apps.folder"
    def recorrer(carpeta_id, ruta_local):
        nonlocal total_archivos, total_bytes
        elementos = listar_elementos_drive(service, carpeta_id)
        for item in elementos:
            nombre = item["name"]
            elemento_id = item["id"]
            mime = item["mimeType"]
            # Evitar rutas peligrosas o nombres inválidos
            nombre_seguro = Path(nombre).name
            if nombre_seguro in ("", ".", ".."):
                errores.append(f"Nombre de archivo no válido: {nombre}")
                continue
            ruta_elemento = ruta_local / nombre_seguro
            if mime == MIME_CARPETA:
                if not permitir_subcarpetas:
                    errores.append(
                        f"Subcarpeta no permitida en RUSH: {nombre}"
                    )
                    continue
                ruta_elemento.mkdir(parents=True, exist_ok=True)
                recorrer(elemento_id, ruta_elemento)
                continue
            # La API no descarga directamente documentos nativos
            if mime.startswith("application/vnd.google-apps."):
                errores.append(
                    f"Archivo nativo de Google no compatible: {nombre} ({mime})"
                )
                continue
            try:
                request = service.files().get_media(fileId=elemento_id)
                with open(ruta_elemento, "wb") as archivo:
                    downloader = MediaIoBaseDownload(
                        archivo,
                        request,
                        chunksize=1024 * 1024
                    )
                    terminado = False
                    while not terminado:
                        _, terminado = downloader.next_chunk()
                tamano = ruta_elemento.stat().st_size
                total_archivos += 1
                total_bytes += tamano
            except Exception as e:
                # No dejar archivos parciales como si fueran válidos
                try:
                    if ruta_elemento.exists():
                        ruta_elemento.unlink()
                except OSError:
                    pass
                errores.append(f"{nombre}: {e}")
    try:
        recorrer(folder_id, destino)
    except Exception as e:
        errores.append(f"Error recorriendo la carpeta: {e}")
    duracion = time.perf_counter() - inicio
    resultado = {
        "ok": len(errores) == 0 and total_archivos > 0,
        "destino": str(destino),
        "total_archivos": total_archivos,
        "total_bytes": total_bytes,
        "total_mb": round(total_bytes / (1024 * 1024), 2),
        "duracion_segundos": round(duracion, 2),
        "errores": errores
    }
    print(
        f"{'✅' if resultado['ok'] else '⚠️'} DESCARGA DRIVE\n"
        f"   Archivos: {total_archivos}\n"
        f"   Tamaño: {resultado['total_mb']} MB\n"
        f"   Tiempo: {resultado['duracion_segundos']} segundos\n"
        f"   Destino: {destino}"
    )
    for error in errores:
        print(f"   ⚠️ {error}")
    return resultado
# 💖 Editado por Rami
def crear_request_assist(rol, capitulo, idioma, carpeta_destino):
    """
    Genera request.json según el rol:
    TRAD  -> {"chapter": "26", "language": "ING"}
    CLEAN -> {"chapter": "15"}
    """
    rol = str(rol).strip().upper()
    capitulo = formato_capitulo(capitulo)

    if rol == "CLEAN":
        datos = {
            "chapter": capitulo
        }

    elif rol == "TRAD":
        idioma = str(idioma or "").strip().upper()

        if idioma not in ("KR", "ING", "INDO", "CHIN"):
            raise ValueError(
                f"Idioma no válido para TRAD: {idioma}"
            )

        datos = {
            "chapter": capitulo,
            "language": idioma
        }

    else:
        raise ValueError(f"Rol no válido: {rol}")

    carpeta_destino = Path(carpeta_destino)
    carpeta_destino.mkdir(parents=True, exist_ok=True)

    ruta_request = carpeta_destino / "request.json"
    ruta_temporal = carpeta_destino / "request.json.tmp"

    with open(ruta_temporal, "w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, ensure_ascii=False, indent=4)

    os.replace(ruta_temporal, ruta_request)

    print(f"✅ REQUEST CREADA → {ruta_request}")

    return str(ruta_request)
# 💖 Editado por Rami
def ejecutar_descarga_assist(resultado_drive, destino):
    """
    Autentica Google Drive y descarga la carpeta RAW
    en el destino indicado.
    """
    creds = authenticate_assist()
    service = build("drive", "v3", credentials=creds)

    return descargar_carpeta_drive(
        service,
        resultado_drive["capitulo_id"],
        destino
    )
GOOGLE_ASSIST_TOKEN = Path("/root/NANI_POSTING/token.json")
GOOGLE_ASSIST_SCOPES = [
    "https://www.googleapis.com/auth/drive",
    "https://www.googleapis.com/auth/spreadsheets.readonly"
]


def authenticate_assist():
    """
    Autentica NANI ASSIST utilizando el OAuth personal
    de NANI_POSTING.

    - Lee token.json.
    - Renueva el token si ha expirado.
    - No modifica el archivo token.json.
    - Devuelve las credenciales OAuth.
    """

    if not GOOGLE_ASSIST_TOKEN.exists():
        raise FileNotFoundError(
            f"No encontré el token OAuth: {GOOGLE_ASSIST_TOKEN}"
        )

    creds = Credentials.from_authorized_user_file(
        str(GOOGLE_ASSIST_TOKEN),
        GOOGLE_ASSIST_SCOPES
    )

    if creds.expired:
        if not creds.refresh_token:
            raise Exception(
                "El token OAuth expiró y no tiene refresh_token."
            )

        print("🔄 ASSIST → Renovando token OAuth personal...")
        creds.refresh(Request())

    if not creds.valid:
        raise Exception(
            "Las credenciales OAuth personales no son válidas."
        )

    if not creds.has_scopes(GOOGLE_ASSIST_SCOPES):
        raise Exception(
            "El token OAuth no contiene todos los permisos necesarios."
        )

    print("✅ ASSIST → OAuth personal autenticado correctamente.")

    return creds

# 💖 Editado por Rami
def crear_drive_upload(rol, capitulo, resultado_drive, carpeta_destino):
    """
    Genera drive_upload.json solo para CLEAN.
    Ejemplo:
    {
        "chapter": "4",
        "clean_id": "iddrive",
        "clean_name": "CLEAN"
    }
    """
    rol = str(rol).strip().upper()

    if rol != "CLEAN":
        raise ValueError(
            "drive_upload.json solamente se utiliza para CLEAN."
        )

    capitulo = formato_capitulo(capitulo)

    clean_id = resultado_drive.get("clean_id")
    clean_nombre = resultado_drive.get("clean_nombre")

    if not clean_id:
        raise ValueError(
            "No se recibió el ID de la carpeta CLEAN."
        )

    datos = {
        "chapter": capitulo,
        "clean_id": clean_id,
        "clean_name": clean_nombre
    }

    carpeta_destino = Path(carpeta_destino)
    carpeta_destino.mkdir(parents=True, exist_ok=True)

    ruta_drive_upload = carpeta_destino / "drive_upload.json"
    ruta_drive_temporal = carpeta_destino / "drive_upload.json.tmp"

    with open(ruta_drive_temporal, "w", encoding="utf-8") as archivo:
        json.dump(datos, archivo, ensure_ascii=False, indent=4)

    os.replace(ruta_drive_temporal, ruta_drive_upload)

    print(f"✅ DRIVE_JSON CREADO → {ruta_drive_upload}")

    return str(ruta_drive_upload)


# 💖 Editado por Rami
def subir_resultados_clean_drive(carpeta_capitulo, carpeta_resultados):
    """
    Sube los resultados CLEAN a Google Drive.

    Estructura:
        CLEAN/
        └── 13_PR/
            ├── CAP_01_PR.jpg
            └── CAP_02_PR.jpg

    No sobrescribe ni mezcla carpetas existentes.
    Verifica los nombres y tamaños después de subir.
    """

    import re

    carpeta_capitulo = Path(carpeta_capitulo)
    carpeta_resultados = Path(carpeta_resultados)

    # --------------------------------------------------
    # 1. LEER METADATOS DEL DRIVE
    # --------------------------------------------------

    ruta_metadata = carpeta_capitulo / "drive_upload.json"

    if not ruta_metadata.is_file():
        raise FileNotFoundError(
            f"No encontré drive_upload.json: {ruta_metadata}"
        )

    with open(ruta_metadata, "r", encoding="utf-8") as archivo:
        datos = json.load(archivo)

    capitulo = str(datos.get("chapter", "")).strip()
    clean_id = str(datos.get("clean_id", "")).strip()

    if not capitulo or not clean_id:
        raise ValueError(
            "drive_upload.json no contiene chapter o clean_id."
        )

    if carpeta_capitulo.name != capitulo:
        raise ValueError(
            f"El capítulo del metadata ({capitulo}) "
            f"no coincide con la carpeta ({carpeta_capitulo.name})."
        )

    nombre_carpeta_drive = f"{capitulo}_PR"

    print("\n==============================================")
    print("NANI ASSIST — SUBIDA CLEAN A GOOGLE DRIVE")
    print("==============================================")
    print(f"Capítulo: {capitulo}")
    print(f"Destino: {nombre_carpeta_drive}")
    print(f"ID CLEAN: {clean_id}")

    # --------------------------------------------------
    # 2. VALIDAR RESULTADOS LOCALES
    # --------------------------------------------------
    
    if not carpeta_resultados.is_dir():
        raise FileNotFoundError(
            f"No existe la carpeta de resultados: {carpeta_resultados}"
        )
    
    archivos = sorted(
        [
            archivo
            for archivo in carpeta_resultados.iterdir()
            if archivo.is_file()
            and re.fullmatch(r"(?:\d+_)?\d+_PR\.jpg", archivo.name, re.IGNORECASE)
        ],
        key=lambda archivo: (
            int(archivo.stem.split("_")[-2])
            if archivo.stem.split("_")[-2].isdigit()
            else 0
        )
    )
    
    if not archivos:
        raise ValueError(
            "No se encontraron imágenes con formato *_PR.jpg."
        )
    
    nombres = [archivo.name for archivo in archivos]
    
    if len(nombres) != len(set(nombres)):
        raise ValueError("Hay nombres de archivos duplicados.")
    
    for archivo in archivos:
        if archivo.stat().st_size <= 0:
            raise ValueError(
                f"El archivo está vacío: {archivo.name}"
            )
    
    print(f"\n[i] Resultados encontrados: {len(archivos)}")
    
    for archivo in archivos:
        print(
            f"    - {archivo.name} "
            f"({archivo.stat().st_size:,} bytes)"
        )
    # --------------------------------------------------
    # 3. AUTENTICAR GOOGLE DRIVE
    # --------------------------------------------------

    creds = authenticate_assist()

    service = build(
        "drive",
        "v3",
        credentials=creds
    )

    # --------------------------------------------------
    # 4. COMPROBAR CARPETA DESTINO
    # --------------------------------------------------

    nombre_busqueda = nombre_carpeta_drive.replace(
        "\\", "\\\\"
    ).replace("'", "\\'")

    consulta = (
        f"'{clean_id}' in parents "
        f"and name='{nombre_busqueda}' "
        f"and mimeType='application/vnd.google-apps.folder' "
        f"and trashed=false"
    )

    existentes = service.files().list(
        q=consulta,
        spaces="drive",
        fields="files(id,name)",
        pageSize=100
    ).execute().get("files", [])

    if existentes:
        raise FileExistsError(
            f"La carpeta {nombre_carpeta_drive} ya existe en Drive. "
            "No se modificará ni sobrescribirá."
        )

    print("\n[✓] El destino está disponible.")

    # --------------------------------------------------
    # 5. CREAR CARPETA DESTINO
    # --------------------------------------------------

    carpeta_creada = service.files().create(
        body={
            "name": nombre_carpeta_drive,
            "mimeType": "application/vnd.google-apps.folder",
            "parents": [clean_id]
        },
        fields="id,name"
    ).execute()

    carpeta_id = carpeta_creada["id"]

    print(
        f"[✓] Carpeta creada: {carpeta_creada['name']}"
    )
    print(f"[i] ID: {carpeta_id}")

    # --------------------------------------------------
    # 6. SUBIR IMÁGENES
    # --------------------------------------------------

    subidos = []

    for indice, archivo in enumerate(archivos, start=1):

        print(
            f"\n[{indice}/{len(archivos)}] "
            f"Subiendo {archivo.name}..."
        )

        media = MediaFileUpload(
            str(archivo),
            mimetype="image/jpeg",
            resumable=True
        )

        resultado = service.files().create(
            body={
                "name": archivo.name,
                "parents": [carpeta_id]
            },
            media_body=media,
            fields="id,name,size"
        ).execute()

        subidos.append({
            "id": resultado["id"],
            "name": resultado["name"],
            "size": int(resultado["size"])
        })

        print(f"[✓] Subido: {resultado['name']}")

    # --------------------------------------------------
    # 7. VERIFICAR CONTENIDO EN DRIVE
    # --------------------------------------------------

    elementos_drive = []
    pagina = None

    while True:

        respuesta = service.files().list(
            q=f"'{carpeta_id}' in parents and trashed=false",
            spaces="drive",
            fields="nextPageToken,files(id,name,size,mimeType)",
            pageSize=100,
            pageToken=pagina
        ).execute()

        elementos_drive.extend(respuesta.get("files", []))

        pagina = respuesta.get("nextPageToken")

        if not pagina:
            break

    archivos_drive = {
        elemento["name"]: elemento
        for elemento in elementos_drive
        if elemento.get("mimeType") != "application/vnd.google-apps.folder"
    }

    errores = []

    if set(archivos_drive) != set(nombres):
        errores.append(
            "Los nombres de archivos en Drive no coinciden."
        )

    for archivo in archivos:

        remoto = archivos_drive.get(archivo.name)

        if not remoto:
            errores.append(
                f"No se encontró en Drive: {archivo.name}"
            )
            continue

        tamano_local = archivo.stat().st_size
        tamano_remoto = int(remoto.get("size", -1))

        if tamano_local != tamano_remoto:
            errores.append(
                f"Tamaño incorrecto en {archivo.name}: "
                f"local={tamano_local}, Drive={tamano_remoto}"
            )

    if errores:
        raise RuntimeError(
            "La subida terminó, pero la verificación falló:\n- "
            + "\n- ".join(errores)
            + f"\nCarpeta creada: {nombre_carpeta_drive} "
            f"(ID: {carpeta_id}). No se eliminó nada."
        )

    # --------------------------------------------------
    # 8. RESULTADO FINAL
    # --------------------------------------------------

    print("\n==============================================")
    print("¡SUBIDA CLEAN COMPLETADA!")
    print("==============================================")
    print(f"Capítulo: {capitulo}")
    print(f"Carpeta Drive: {nombre_carpeta_drive}")
    print(f"Archivos verificados: {len(archivos)}")
    print("Nombres: CORRECTOS")
    print("Tamaños: CORRECTOS")
    print(f"ID carpeta: {carpeta_id}")

    return {
        "ok": True,
        "chapter": capitulo,
        "folder_id": carpeta_id,
        "folder_name": nombre_carpeta_drive,
        "total_archivos": len(archivos),
        "archivos": nombres
    }

# 💖 Editado por Rami
def ejecutar_kaggle_clean_assist(
    carpeta_capitulo,
    archivo_estado=None
):
    """
    Ejecuta kaggle_clean.py desde SAKU_BOT para un capítulo CLEAN.
    Espera a que Kaggle termine y devuelve la carpeta de resultados.
    """
    import subprocess

    carpeta_capitulo = Path(carpeta_capitulo).resolve()
    base_dir = Path(__file__).resolve().parent

    script_kaggle = (
        base_dir / "NANI_ASSIST" / "CLEAN" / "kaggle_clean.py"
    )

    python_venv = base_dir / "venv" / "bin" / "python"

    # ------------------------------------------------------
    # 1. VALIDAR RUTAS
    # ------------------------------------------------------
    if not script_kaggle.is_file():
        raise FileNotFoundError(
            f"No encontré kaggle_clean.py: {script_kaggle}"
        )

    if not python_venv.is_file():
        raise FileNotFoundError(
            f"No encontré Python del entorno virtual: {python_venv}"
        )

    if not carpeta_capitulo.is_dir():
        raise NotADirectoryError(
            f"No existe la carpeta del capítulo: {carpeta_capitulo}"
        )

    print("\n" + "=" * 60)
    print("🌸 ASSIST → INICIANDO NANI_CLEAN")
    print(f"📁 Capítulo: {carpeta_capitulo}")
    print("=" * 60)

    # 💖 Editado por Rami
    # Transmitir la ruta del archivo de estado al launcher.
    entorno = os.environ.copy()

    if archivo_estado:
        entorno["NANI_CLEAN_STATUS_FILE"] = str(
            Path(archivo_estado).resolve()
        )

    # ------------------------------------------------------
    # 2. EJECUTAR KAGGLE Y ESPERAR SU FINALIZACIÓN
    # ------------------------------------------------------
    proceso = subprocess.run(
        [
            str(python_venv),
            str(script_kaggle),
            str(carpeta_capitulo),
            "--no-pause"
        ],
        cwd=str(script_kaggle.parent),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        env=entorno
    )

    # Mostrar los registros en la consola de PM2.
    if proceso.stdout:
        print(proceso.stdout)

    if proceso.stderr:
        print(proceso.stderr)

    # ------------------------------------------------------
    # 3. COMPROBAR RESULTADO DEL PROCESO
    # ------------------------------------------------------
    if proceso.returncode != 0:
        detalle = (
            proceso.stderr
            or proceso.stdout
            or "Sin detalles adicionales."
        )[-6000:]

        raise RuntimeError(
            "Kaggle CLEAN terminó con código "
            f"{proceso.returncode}:\n{detalle}"
        )

    # ------------------------------------------------------
    # 4. LOCALIZAR RESULTADOS
    # ------------------------------------------------------
    capitulo = carpeta_capitulo.name

    carpeta_resultados = (
        script_kaggle.parent / "output" / capitulo
    )

    if not carpeta_resultados.is_dir():
        raise FileNotFoundError(
            "Kaggle terminó correctamente, pero no encontré "
            f"la carpeta de resultados: {carpeta_resultados}"
        )

    resultados = sorted(
        archivo
        for archivo in carpeta_resultados.iterdir()
        if archivo.is_file()
        and re.fullmatch(
            r"(?:\d+_)?\d+_PR\.jpg",
            archivo.name,
            re.IGNORECASE
        )
    )

    if not resultados:
        raise RuntimeError(
            "Kaggle terminó, pero no encontré imágenes "
            f"_PR.jpg en {carpeta_resultados}"
        )

    print("\n" + "=" * 60)
    print("✅ ASSIST → NANI_CLEAN COMPLETADO")
    print(f"📁 Resultados: {carpeta_resultados}")
    print(f"🖼️ Imágenes: {len(resultados)}")
    print("=" * 60)

    return str(carpeta_resultados)

# 💖 Editado por Rami
def limpiar_output_clean_assist():
    """
    Elimina las carpetas de capítulos dentro de CLEAN/output.

    - Conserva la carpeta output.
    - Elimina todas sus subcarpetas.
    - No se ejecuta hasta confirmar una subida CLEAN correcta.
    """
    import shutil

    base_dir = Path(__file__).resolve().parent

    carpeta_output = (
        base_dir
        / "NANI_ASSIST"
        / "CLEAN"
        / "output"
    ).resolve()

    # 1. COMPROBAR QUE LA RUTA ES LA ESPERADA
    if (
        carpeta_output.name != "output"
        or carpeta_output.parent.name != "CLEAN"
        or not carpeta_output.is_dir()
    ):
        raise RuntimeError(
            f"Ruta output no válida: {carpeta_output}"
        )

    # 2. LOCALIZAR CARPETAS DE CAPÍTULOS
    carpetas = [
        elemento
        for elemento in carpeta_output.iterdir()
        if elemento.is_dir() and not elemento.is_symlink()
    ]

    eliminadas = 0
    errores = []

    # 3. ELIMINAR CARPETAS
    for carpeta in carpetas:
        try:
            shutil.rmtree(carpeta)
            eliminadas += 1
            print(
                f"🗑️ CLEAN → Eliminada carpeta: {carpeta.name}"
            )
        except Exception as e:
            errores.append(
                f"{carpeta.name}: {e}"
            )

    # 4. INFORMAR RESULTADO
    print(
        f"🧹 CLEAN → LIMPIEZA DE OUTPUT FINALIZADA\n"
        f"   Carpetas eliminadas: {eliminadas}\n"
        f"   Errores: {len(errores)}"
    )

    for error in errores:
        print(f"⚠️ CLEAN → {error}")

    return {
        "ok": len(errores) == 0,
        "eliminadas": eliminadas,
        "errores": errores
    }

# 💖 Editado por Rami
@asynccontextmanager
async def bloqueo_temporal_assist(canal):
    """
    Alterna los permisos de escritura de los roles autorizados.

    OFF:
        send_messages = False
        send_messages_in_threads = False
        create_public_threads = False
        create_private_threads = False

    ON:
        Los cuatro permisos pasan a True.

    Solo modifica ROL_1, ROL_2 y ROL_3.
    """
    roles_controlados = (
        "TC-MANHWA",
        "TR-KR",
        "TR-INDO",
        "TR-CH",
        "TR-ING"
    )

    permisos_escritura = (
        "send_messages",
        "send_messages_in_threads",
        "create_public_threads",
        "create_private_threads"
    )

    # --------------------------------------------------
    # 1. LOCALIZAR Y VALIDAR LOS ROLES
    # --------------------------------------------------
    roles = []

    for nombre in roles_controlados:
        coincidencias = [
            rol
            for rol in canal.guild.roles
            if rol.name == nombre
        ]

        if len(coincidencias) != 1:
            raise RuntimeError(
                f"No pude localizar un único rol llamado "
                f"{nombre}. Coincidencias: {len(coincidencias)}"
            )

        roles.append(coincidencias[0])

    # --------------------------------------------------
    # 2. APLICAR ESTADO OFF
    # --------------------------------------------------
    try:
        nuevos_permisos = dict(canal.overwrites)

        for rol in roles:
            overwrite = copy.copy(
                nuevos_permisos.get(
                    rol,
                    discord.PermissionOverwrite()
                )
            )

            for permiso in permisos_escritura:
                setattr(overwrite, permiso, False)

            nuevos_permisos[rol] = overwrite

        print(
            f"🔒 ASSIST → Desactivando escritura "
            f"para {len(roles)} roles."
        )

        await canal.edit(
            overwrites=nuevos_permisos,
            reason="NANI ASSIST: inicio del procesamiento."
        )

        print("✅ ASSIST → Permisos OFF aplicados.")

        yield

    finally:
        # --------------------------------------------------
        # 3. APLICAR ESTADO ON
        # --------------------------------------------------
        print(
            "🔓 ASSIST → Reactivando permisos "
            "de escritura."
        )

        try:
            # Obtener el estado actual del canal.
            canal_actualizado = (
                await canal.guild.fetch_channel(canal.id)
            )

            permisos_actuales = dict(
                canal_actualizado.overwrites
            )

            # Reactivar únicamente los roles controlados.
            for rol in roles:
                overwrite = copy.copy(
                    permisos_actuales.get(
                        rol,
                        discord.PermissionOverwrite()
                    )
                )

                for permiso in permisos_escritura:
                    setattr(overwrite, permiso, True)

                permisos_actuales[rol] = overwrite

            await canal_actualizado.edit(
                overwrites=permisos_actuales,
                reason="NANI ASSIST: finalización del procesamiento."
            )

            print(
                f"✅ ASSIST → Permisos ON aplicados "
                f"para: {', '.join(roles_controlados)}"
            )

        except Exception:
            print(
                "🚨 ASSIST → ERROR REACTIVANDO PERMISOS:\n"
                f"{traceback.format_exc()}"
            )
            raise

# 💖 Editado por Rami
def ejecutar_kaggle_trad_assist(carpeta_capitulo, idioma, archivo_estado=None):
    """
    Ejecuta kaggle_trad.py desde SAKU_BOT.
    Espera a que Kaggle termine y devuelve el TXT generado.
    """
    import subprocess

    carpeta_capitulo = Path(carpeta_capitulo).resolve()
    idioma = str(idioma).strip().upper()

    base_dir = Path(__file__).resolve().parent

    script_kaggle = (
        base_dir / "NANI_ASSIST" / "TRAD" / "kaggle_trad.py"
    )
    python_venv = base_dir / "venv" / "bin" / "python"

    # ------------------------------------------------------
    # 1. VALIDAR RUTAS Y PARÁMETROS
    # ------------------------------------------------------
    if not script_kaggle.is_file():
        raise FileNotFoundError(
            f"No encontré kaggle_trad.py: {script_kaggle}"
        )

    if not python_venv.is_file():
        raise FileNotFoundError(
            f"No encontré Python del entorno virtual: {python_venv}"
        )

    if not carpeta_capitulo.is_dir():
        raise NotADirectoryError(
            f"No existe la carpeta del capítulo: {carpeta_capitulo}"
        )

    if idioma not in ("KR", "ING", "INDO", "CHIN"):
        raise ValueError(f"Idioma no válido: {idioma}")

    capitulo = carpeta_capitulo.name

    carpeta_output = script_kaggle.parent / "output"
    archivo_txt = carpeta_output / f"{capitulo}_{idioma}.txt"

    # ------------------------------------------------------
    # 2. EVITAR UTILIZAR UN TXT DE UNA EJECUCIÓN ANTERIOR
    # ------------------------------------------------------
    if archivo_txt.exists():
        archivo_txt.unlink()
        print(
            f"🗑️ TRAD → TXT anterior eliminado: {archivo_txt.name}"
        )

    print("\n" + "=" * 60)
    print("🌸 ASSIST → INICIANDO NANI_TRAD")
    print(f"📁 Capítulo: {carpeta_capitulo}")
    print(f"🌐 Idioma: {idioma}")
    print("=" * 60)

    entorno = os.environ.copy()
    if archivo_estado:
        entorno["NANI_TRAD_STATUS_FILE"] = str(
            Path(archivo_estado).resolve()
        )
    # ------------------------------------------------------
    # 3. EJECUTAR KAGGLE Y ESPERAR SU FINALIZACIÓN
    # ------------------------------------------------------
    proceso = subprocess.run(
        [
            str(python_venv),
            str(script_kaggle),
            idioma,
            str(carpeta_capitulo)
        ],
        cwd=str(script_kaggle.parent),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        env=entorno,
    )

    # Mostrar registros en la consola de PM2
    if proceso.stdout:
        print(proceso.stdout)

    if proceso.stderr:
        print(proceso.stderr)

    # ------------------------------------------------------
    # 4. COMPROBAR RESULTADO DEL PROCESO
    # ------------------------------------------------------
    if proceso.returncode != 0:
        detalle = (
            proceso.stderr
            or proceso.stdout
            or "Sin detalles adicionales."
        )[-6000:]

        raise RuntimeError(
            "Kaggle TRAD terminó con código "
            f"{proceso.returncode}:\n{detalle}"
        )

    # ------------------------------------------------------
    # 5. VALIDAR TXT GENERADO
    # ------------------------------------------------------
    if not archivo_txt.is_file():
        raise FileNotFoundError(
            "Kaggle terminó correctamente, pero no encontré "
            f"el TXT esperado: {archivo_txt}"
        )

    if archivo_txt.stat().st_size <= 0:
        raise RuntimeError(
            f"El TXT generado está vacío: {archivo_txt}"
        )

    print("\n" + "=" * 60)
    print("✅ ASSIST → NANI_TRAD COMPLETADO")
    print(f"📄 TXT: {archivo_txt}")
    print(f"💾 Tamaño: {archivo_txt.stat().st_size:,} bytes")
    print("=" * 60)

    return str(archivo_txt)

async def monitorear_estado_kaggle(
    mensaje_estado,
    archivo_estado,
    prefijo,
    sufijo,
    descripcion_running="*Procesando...*",
    etiqueta_log="KAGGLE"
):
    """
    Lee el estado publicado por el launcher de Kaggle
    y actualiza el mismo mensaje de Discord.
    """
    import asyncio

    ultima_modificacion = None
    animacion = False

    while True:
        try:
            if archivo_estado.exists():
                modificacion = archivo_estado.stat().st_mtime_ns

                # Actualizar únicamente cuando el launcher
                # haya publicado una nueva consulta.
                if modificacion != ultima_modificacion:
                    estado = archivo_estado.read_text(
                        encoding="utf-8"
                    ).strip().upper()

                    if "QUEUED" in estado:
                        descripcion = "*En espera de servidor...*"

                    elif "RUNNING" in estado:
                        descripcion = descripcion_running

                    elif "ACKNOWLEDGED" in estado:
                        descripcion = (
                            "*Solicitud recibida; esperando ejecución...*"
                        )

                    elif any(
                        palabra in estado
                        for palabra in (
                            "COMPLETE",
                            "COMPLETED",
                            "SUCCESS",
                            "SUCCEEDED",
                        )
                    ):
                        descripcion = "*Procesamiento completado.*"

                    elif any(
                        palabra in estado
                        for palabra in (
                            "ERROR",
                            "FAILED",
                            "CANCELLED",
                            "CANCELED",
                        )
                    ):
                        descripcion = "*Servidor reportó un problema.*"

                    else:
                        descripcion = (
                            "*Consultando estado del servidor...*"
                        )

                    # Alternar símbolo en cada actualización.
                    animacion = not animacion
                    simbolo = "◉" if animacion else "○"

                    linea_estado = (
                        f"{simbolo} **Estado:** {descripcion}"
                    )

                    await mensaje_estado.edit(
                        content=(
                            f"{prefijo}"
                            f"{linea_estado}\n"
                            f"{sufijo}"
                        )
                    )

                    ultima_modificacion = modificacion

        except FileNotFoundError:
            pass

        except discord.HTTPException as e:
            print(
                f"⚠️ ASSIST → **No se pudo actualizar** "
                f"el estado {etiqueta_log} en Discord: {e}"
            )
        await asyncio.sleep(1)


# 💖 ASSIST — RECORRIDO RECURSIVO DE IMÁGENES RAW
# ==========================================================

def obtener_imagenes_raw_recursivas(service, folder_id, carpetas_visitadas=None):
    """
    Recorre la carpeta RAW y todas sus subcarpetas.
    Identifica imágenes mediante MIME o extensión.
    """

    if carpetas_visitadas is None:
        carpetas_visitadas = set()

    if folder_id in carpetas_visitadas:
        return []

    carpetas_visitadas.add(folder_id)

    imagenes = []

    extensiones_imagen = (
        ".jpg",
        ".jpeg",
        ".png",
        ".webp",
        ".gif",
        ".bmp",
        ".tif",
        ".tiff"
    )

    elementos = listar_elementos_drive(service, folder_id)

    for item in elementos:

        mime_type = item.get("mimeType", "")
        nombre = item.get("name", "").lower()

        if mime_type == "application/vnd.google-apps.folder":

            imagenes.extend(
                obtener_imagenes_raw_recursivas(
                    service,
                    item["id"],
                    carpetas_visitadas
                )
            )

        elif (
            mime_type.startswith("image/")
            or nombre.endswith(extensiones_imagen)
        ):

            imagenes.append(item)

    return imagenes


def validar_propietarios_imagenes_assist(imagenes):
    """
    Comprueba que todas las imágenes RAW pertenezcan
    exclusivamente a propietarios autorizados.

    Si falta información del propietario o existe
    un propietario no autorizado, rechaza la operación.
    """

    rechazadas = []

    if not imagenes:
        return {
            "ok": False,
            "motivo": "No se encontraron imágenes RAW.",
            "total_imagenes": 0,
            "rechazadas": []
        }

    for imagen in imagenes:

        nombre = imagen.get("name", "Archivo sin nombre")
        archivo_id = imagen.get("id")

        propietarios = imagen.get("owners") or []

        correos = {
            propietario.get("emailAddress", "").strip().lower()
            for propietario in propietarios
            if propietario.get("emailAddress")
        }

        # No se pudo identificar al propietario.
        if not correos:
            rechazadas.append({
                "nombre": nombre,
                "id": archivo_id,
                "motivo": "Propietario no disponible"
            })
            continue

        # Todos los propietarios deben estar autorizados.
        no_autorizados = correos - CORREOS_AUTORIZADOS_ASSIST

        if no_autorizados:
            rechazadas.append({
                "nombre": nombre,
                "id": archivo_id,
                "motivo": "Propietario no autorizado",
                "propietarios": sorted(no_autorizados)
            })

    if rechazadas:
        return {
            "ok": False,
            "motivo": "Se encontraron imágenes no autorizadas.",
            "total_imagenes": len(imagenes),
            "rechazadas": rechazadas
        }

    return {
        "ok": True,
        "motivo": "Todos los propietarios están autorizados.",
        "total_imagenes": len(imagenes),
        "rechazadas": []
    }


# Funciones de Saku_Rush
# 💖 Editado por Rami
async def ejecutar_thread_rush_seguro(funcion, *args):
    """
    Evita liberar el bloqueo RUSH mientras una operación
    ejecutada en segundo plano todavía sigue trabajando.
    """
    tarea = asyncio.create_task(
        asyncio.to_thread(funcion, *args)
    )
    try:
        return await asyncio.shield(tarea)
    except asyncio.CancelledError:
        try:
            await asyncio.shield(tarea)
        except Exception as e:
            print(
                f"⚠️ RUSH → Error durante una operación "
                f"cancelada: {e}"
            )
        raise

RUSH_BASE_DIR = (
    Path(__file__).resolve().parent
    / "NANI_ASSIST"
    / "RUSH"
)
RUSH_CLEAN_DIR = RUSH_BASE_DIR / "CLEAN"
RUSH_OCR_DIR = RUSH_BASE_DIR / "OCR"
RUSH_WORKING_DIR = RUSH_BASE_DIR / "working"
RUSH_CLEAN_WORKING_DIR = (
    RUSH_WORKING_DIR / "CLEAN"
)
RUSH_OCR_WORKING_DIR = (
    RUSH_WORKING_DIR / "OCR"
)

# 💖 Editado por Rami
def validar_carpeta_rush(service, folder_id):
    """
    Valida una carpeta de Drive para los procesos RUSH.
    """

    extensiones = {
        ".jpg", ".jpeg", ".png", ".webp"
    }

    # 1. OBTENER INFORMACIÓN DE LA CARPETA
    try:
        carpeta = service.files().get(
            fileId=folder_id,
            fields="id,name,mimeType"
        ).execute()

    except Exception as e:
        return {
            "ok": False,
            "motivo": (
                "No se pudo acceder a la carpeta de Google Drive.\n"
                f"{str(e)[:800]}"
            )
        }

    if carpeta.get("mimeType") != "application/vnd.google-apps.folder":
        return {
            "ok": False,
            "motivo": "El enlace no corresponde a una carpeta de Drive."
        }

    chapter = carpeta.get("name", "").strip()

    if not chapter or chapter in (".", "..") or "/" in chapter or "\\" in chapter:
        return {
            "ok": False,
            "motivo": "El nombre de la carpeta no es válido."
        }

    # 2. LISTAR CONTENIDO
    try:
        elementos = listar_elementos_drive(
            service,
            folder_id
        )

    except Exception as e:
        return {
            "ok": False,
            "motivo": (
                "No se pudo consultar el contenido de la carpeta.\n"
                f"{str(e)[:800]}"
            )
        }

    # 3. RECHAZAR SUBCARPETAS
    subcarpetas = [
        elemento["name"]
        for elemento in elementos
        if elemento["mimeType"] == "application/vnd.google-apps.folder"
    ]

    if subcarpetas:
        return {
            "ok": False,
            "motivo": (
                "La carpeta contiene subcarpetas. "
                "RUSH solamente admite imágenes en la raíz.\n"
                f"{', '.join(subcarpetas[:10])}"
            )
        }

    # 4. RECHAZAR ARCHIVOS NATIVOS DE GOOGLE
    archivos_google = [
        elemento["name"]
        for elemento in elementos
        if elemento["mimeType"].startswith("application/vnd.google-apps.")
    ]

    if archivos_google:
        return {
            "ok": False,
            "motivo": (
                "La carpeta contiene archivos nativos de Google.\n"
                f"{', '.join(archivos_google[:10])}"
            )
        }

    # 5. IDENTIFICAR IMÁGENES Y RESULTADOS PREEXISTENTES
    imagenes = []
    resultados_pr = []

    for elemento in elementos:
        nombre = elemento["name"]
        extension = Path(nombre).suffix.lower()
        nombre_base = Path(nombre).stem

        if nombre_base.upper().endswith("_PR"):
            resultados_pr.append(nombre)
            continue

        if extension in extensiones:
            imagenes.append(elemento)

    if resultados_pr:
        return {
            "ok": False,
            "motivo": (
                "La carpeta ya contiene archivos procesados (_PR). "
                "No se realizará una nueva ejecución.\n"
                f"{', '.join(resultados_pr[:10])}"
            )
        }

    if not imagenes:
        return {
            "ok": False,
            "motivo": "No se encontraron imágenes compatibles en la carpeta."
        }

    # 6. VALIDACIÓN COMPLETADA
    return {
        "ok": True,
        "folder_id": folder_id,
        "folder_name": chapter,
        "chapter": chapter,
        "imagenes": imagenes,
        "total_archivos": len(imagenes)
    }


# 💖 Editado por Rami
def descargar_carpeta_rush(service, imagenes, destino):
    """
    Descarga únicamente las imágenes previamente validadas
    de una carpeta RUSH.

    No permite subcarpetas ni sobrescribe archivos existentes.
    Verifica el tamaño de cada descarga y elimina los
    archivos parciales si ocurre algún error.
    """
    destino = Path(destino)

    inicio = time.perf_counter()
    total_archivos = 0
    total_bytes = 0
    errores = []

    # Evitar sobrescribir trabajos anteriores
    if destino.exists():
        return {
            "ok": False,
            "destino": str(destino),
            "total_archivos": 0,
            "total_bytes": 0,
            "total_mb": 0,
            "duracion_segundos": 0,
            "errores": ["La carpeta de destino ya existe."]
        }

    try:
        destino.mkdir(parents=True, exist_ok=False)

        nombres = set()

        for item in imagenes:
            nombre = item["name"]
            elemento_id = item["id"]

            # Validar nombre de archivo
            if (
                not nombre
                or nombre in (".", "..")
                or Path(nombre).name != nombre
                or "/" in nombre
                or "\\" in nombre
            ):
                errores.append(
                    f"Nombre de archivo no válido: {nombre}"
                )
                continue

            # Evitar nombres duplicados
            if nombre in nombres:
                errores.append(
                    f"Nombre de archivo duplicado: {nombre}"
                )
                continue

            nombres.add(nombre)

            ruta_elemento = destino / nombre
            ruta_temporal = destino / f"{nombre}.rush_part"

            try:
                request = service.files().get_media(
                    fileId=elemento_id
                )

                with open(ruta_temporal, "wb") as archivo:
                    downloader = MediaIoBaseDownload(
                        archivo,
                        request,
                        chunksize=1024 * 1024
                    )

                    terminado = False

                    while not terminado:
                        _, terminado = downloader.next_chunk()

                tamano = ruta_temporal.stat().st_size

                if tamano <= 0:
                    raise ValueError(
                        "El archivo descargado está vacío."
                    )

                # Verificar tamaño contra los metadatos de Drive
                tamano_drive = item.get("size")

                if tamano_drive is not None:
                    if tamano != int(tamano_drive):
                        raise ValueError(
                            f"Tamaño incorrecto: "
                            f"{tamano} bytes descargados, "
                            f"{tamano_drive} bytes esperados."
                        )

                ruta_temporal.replace(ruta_elemento)

                total_archivos += 1
                total_bytes += tamano

            except Exception as e:
                for ruta in (ruta_temporal, ruta_elemento):
                    try:
                        if ruta.exists():
                            ruta.unlink()
                    except OSError:
                        pass

                errores.append(f"{nombre}: {e}")

    except Exception as e:
        errores.append(
            f"Error preparando la descarga: {e}"
        )

    duracion = time.perf_counter() - inicio

    # Verificar que se descargaron todas las imágenes
    if total_archivos != len(imagenes):
        if not errores:
            errores.append(
                "La cantidad de archivos descargados no coincide."
            )

    resultado = {
        "ok": (
            len(errores) == 0
            and total_archivos == len(imagenes)
            and total_archivos > 0
        ),
        "destino": str(destino),
        "total_archivos": total_archivos,
        "total_bytes": total_bytes,
        "total_mb": round(
            total_bytes / (1024 * 1024), 2
        ),
        "duracion_segundos": round(duracion, 2),
        "errores": errores
    }

    # Eliminar la carpeta incompleta si algo falló
    if not resultado["ok"] and destino.exists():
        try:
            for archivo in destino.iterdir():
                if archivo.is_file():
                    archivo.unlink()

            destino.rmdir()

        except OSError as e:
            print(
                f"⚠️ RUSH → No se pudo limpiar "
                f"la carpeta incompleta: {e}"
            )

    print(
        f"{'✅' if resultado['ok'] else '⚠️'} "
        f"RUSH → DESCARGA DRIVE\n"
        f"   Archivos: {total_archivos}/{len(imagenes)}\n"
        f"   Tamaño: {resultado['total_mb']} MB\n"
        f"   Tiempo: {resultado['duracion_segundos']} segundos\n"
        f"   Destino: {destino}"
    )

    for error in errores:
        print(f"   ⚠️ {error}")

    return resultado


# 💖 Editado por Rami
def ejecutar_kaggle_rush(
    operacion,
    carpeta_capitulo,
    archivo_estado=None,
    idioma=None
):
    """
    Ejecuta la notebook CLEAN u OCR de RUSH.
    Espera a que Kaggle termine y devuelve la ruta del resultado.
    """
    import subprocess

    operacion = str(operacion).strip().upper()
    carpeta_capitulo = Path(carpeta_capitulo).resolve()

    base_dir = Path(__file__).resolve().parent
    python_venv = base_dir / "venv" / "bin" / "python"

    # ------------------------------------------------------
    # 1. SELECCIONAR NOTEBOOK Y VALIDAR PARÁMETROS
    # ------------------------------------------------------
    if operacion == "CLEAN":
        carpeta_launcher = RUSH_CLEAN_DIR
        script_kaggle = carpeta_launcher / "kaggle_rush_clean.py"
        variable_estado = "NANI_RUSH_CLEAN_STATUS_FILE"

    elif operacion == "OCR":
        carpeta_launcher = RUSH_OCR_DIR
        script_kaggle = carpeta_launcher / "kaggle_rush_ocr.py"
        variable_estado = "NANI_RUSH_OCR_STATUS_FILE"

        idioma = str(idioma or "").strip().upper()

        if idioma not in {"ING", "INDO", "CHIN", "KR", "RU"}:
            raise ValueError(f"Idioma RUSH no válido: {idioma}")

    else:
        raise ValueError(f"Operación RUSH no válida: {operacion}")

    if not script_kaggle.is_file():
        raise FileNotFoundError(
            f"No encontré el ejecutor de RUSH: {script_kaggle}"
        )

    if not python_venv.is_file():
        raise FileNotFoundError(
            f"No encontré Python del entorno virtual: {python_venv}"
        )

    if not carpeta_capitulo.is_dir():
        raise NotADirectoryError(
            f"No existe la carpeta del capítulo: {carpeta_capitulo}"
        )

    capitulo = carpeta_capitulo.name

    # ------------------------------------------------------
    # 2. PREPARAR ARCHIVO DE ESTADO
    # ------------------------------------------------------
    entorno = os.environ.copy()
    entorno.pop("NANI_RUSH_CLEAN_STATUS_FILE", None)
    entorno.pop("NANI_RUSH_OCR_STATUS_FILE", None)
    if archivo_estado:
        entorno[variable_estado] = str(
            Path(archivo_estado).resolve()
        )
    # ------------------------------------------------------
    # 3. CONSTRUIR COMANDO
    # ------------------------------------------------------
    comando = [
        str(python_venv),
        str(script_kaggle)
    ]

    if operacion == "CLEAN":
        comando.extend([
            str(carpeta_capitulo),
            "--no-pause"
        ])
    else:
        comando.extend([
            idioma,
            str(carpeta_capitulo)
        ])

    print("\n" + "=" * 60)
    print(f"🌸 RUSH → INICIANDO NANI_{operacion}")
    print(f"📁 Capítulo: {carpeta_capitulo}")
    if operacion == "OCR":
        print(f"🌐 Idioma: {idioma}")
    print("=" * 60)

    # ------------------------------------------------------
    # 4. EJECUTAR KAGGLE
    # ------------------------------------------------------
    proceso = subprocess.run(
        comando,
        cwd=str(carpeta_launcher),
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
        env=entorno
    )

    if proceso.stdout:
        print(proceso.stdout)

    if proceso.stderr:
        print(proceso.stderr)

    if proceso.returncode != 0:
        detalle = (
            proceso.stderr
            or proceso.stdout
            or "Sin detalles adicionales."
        )[-6000:]

        raise RuntimeError(
            f"Kaggle RUSH {operacion} terminó con código "
            f"{proceso.returncode}:\n{detalle}"
        )

    # ------------------------------------------------------
    # 5. LOCALIZAR Y VALIDAR RESULTADOS
    # ------------------------------------------------------
    carpeta_output = carpeta_launcher / "output"

    if operacion == "CLEAN":
        carpeta_resultados = carpeta_output / capitulo

        if not carpeta_resultados.is_dir():
            raise FileNotFoundError(
                "Kaggle terminó correctamente, pero no encontré "
                f"la carpeta de resultados: {carpeta_resultados}"
            )

        resultados = sorted(
            archivo
            for archivo in carpeta_resultados.iterdir()
            if archivo.is_file()
            and archivo.suffix.lower() in {
                ".jpg", ".jpeg", ".png", ".webp"
            }
            and archivo.stem.upper().endswith("_PR")
            and archivo.stat().st_size > 0
        )

        if not resultados:
            raise RuntimeError(
                "Kaggle terminó, pero no encontré imágenes "
                f"_PR válidas en {carpeta_resultados}"
            )

        ruta_resultado = carpeta_resultados

        print(f"🖼️ Imágenes generadas: {len(resultados)}")

    else:
        ruta_resultado = (
            carpeta_output / f"{capitulo}_{idioma}.txt"
        )

        if not ruta_resultado.is_file():
            raise FileNotFoundError(
                "Kaggle terminó correctamente, pero no encontré "
                f"el TXT esperado: {ruta_resultado}"
            )

        if ruta_resultado.stat().st_size <= 0:
            raise RuntimeError(
                f"El TXT generado está vacío: {ruta_resultado}"
            )

        print(
            f"📄 TXT generado: {ruta_resultado.name}"
        )
        print(
            f"💾 Tamaño: {ruta_resultado.stat().st_size:,} bytes"
        )

    print("\n" + "=" * 60)
    print(f"✅ RUSH → NANI_{operacion} COMPLETADO")
    print(f"📁 Resultado: {ruta_resultado}")
    print("=" * 60)

    return str(ruta_resultado)


# 💖 Editado por Rami
def subir_resultados_rush_drive(
    service,
    folder_id,
    carpeta_resultados,
    imagenes_originales
):
    """
    Sube imágenes CLEAN directamente a la carpeta original de Drive.

    - No crea carpetas adicionales.
    - No sobrescribe archivos existentes.
    - Conserva el nombre y la extensión de cada imagen.
    - Verifica los nombres y tamaños después de subir.
    """
    import mimetypes

    carpeta_resultados = Path(carpeta_resultados).resolve()

    # ------------------------------------------------------
    # 1. VALIDAR CARPETA LOCAL
    # ------------------------------------------------------
    if not carpeta_resultados.is_dir():
        raise NotADirectoryError(
            f"No existe la carpeta de resultados: {carpeta_resultados}"
        )

    if not folder_id:
        raise ValueError("No se recibió el ID de la carpeta Drive.")

    # ------------------------------------------------------
    # 2. CONSTRUIR NOMBRES ESPERADOS
    # ------------------------------------------------------
    esperados = {}

    for original in imagenes_originales:
        nombre_original = original["name"]
        ruta_original = Path(nombre_original)

        nombre_resultado = (
            f"{ruta_original.stem}_PR{ruta_original.suffix}"
        )

        clave = nombre_resultado.casefold()

        if clave in esperados:
            raise RuntimeError(
                f"Nombre de resultado duplicado: {nombre_resultado}"
            )

        esperados[clave] = nombre_resultado

    if not esperados:
        raise RuntimeError(
            "No se recibieron imágenes originales para verificar."
        )

    # ------------------------------------------------------
    # 3. VALIDAR RESULTADOS LOCALES
    # ------------------------------------------------------
    resultados_locales = [
        archivo
        for archivo in carpeta_resultados.iterdir()
        if archivo.is_file()
        and archivo.suffix.lower() in {
            ".jpg", ".jpeg", ".png", ".webp"
        }
    ]

    encontrados = {}

    for archivo in resultados_locales:
        clave = archivo.name.casefold()

        if clave not in esperados:
            raise RuntimeError(
                f"Resultado inesperado: {archivo.name}"
            )

        if clave in encontrados:
            raise RuntimeError(
                f"Resultado local duplicado: {archivo.name}"
            )

        if archivo.stat().st_size <= 0:
            raise RuntimeError(
                f"Imagen vacía: {archivo.name}"
            )

        encontrados[clave] = archivo

    faltantes = set(esperados) - set(encontrados)

    if faltantes:
        nombres = [
            esperados[nombre]
            for nombre in sorted(faltantes)
        ]
        raise RuntimeError(
            "Faltan imágenes procesadas: "
            + ", ".join(nombres[:30])
        )

    # ------------------------------------------------------
    # 4. COMPROBAR QUE DRIVE NO TENGA LOS _PR
    # ------------------------------------------------------
    archivos_drive = []
    page_token = None

    while True:
        respuesta = service.files().list(
            q=(
                f"'{folder_id}' in parents "
                "and trashed = false"
            ),
            pageSize=1000,
            pageToken=page_token,
            fields="nextPageToken,files(id,name,size,mimeType)"
        ).execute()

        archivos_drive.extend(respuesta.get("files", []))
        page_token = respuesta.get("nextPageToken")

        if not page_token:
            break

    existentes = {}

    for archivo in archivos_drive:
        clave = archivo["name"].casefold()
        if clave in esperados:
            existentes.setdefault(clave, []).append(archivo["name"])

    if existentes:
        nombres = [
            nombre
            for lista in existentes.values()
            for nombre in lista
        ]
        raise FileExistsError(
            "Ya existen resultados _PR en la carpeta de Drive: "
            + ", ".join(nombres[:30])
        )

    # ------------------------------------------------------
    # 5. SUBIR IMÁGENES
    # ------------------------------------------------------
    print("\n" + "=" * 60)
    print("☁️ RUSH → SUBIENDO RESULTADOS A GOOGLE DRIVE")
    print(f"📁 Carpeta ID: {folder_id}")
    print(f"🖼️ Imágenes: {len(encontrados)}")
    print("=" * 60)

    subidos = []

    for clave, archivo in sorted(encontrados.items()):
        mimetype = mimetypes.guess_type(archivo.name)[0]

        if not mimetype:
            raise RuntimeError(
                f"No pude determinar el tipo de imagen: {archivo.name}"
            )

        metadata = {
            "name": archivo.name,
            "parents": [folder_id]
        }

        media = MediaFileUpload(
            str(archivo),
            mimetype=mimetype,
            resumable=True
        )

        resultado = service.files().create(
            body=metadata,
            media_body=media,
            fields="id,name,size"
        ).execute()

        subidos.append({
            "id": resultado.get("id"),
            "name": resultado.get("name"),
            "size": int(resultado.get("size", 0))
        })

        print(
            f"✅ RUSH → Subida: {archivo.name} "
            f"({archivo.stat().st_size:,} bytes)"
        )

    # ------------------------------------------------------
    # 6. VERIFICAR ARCHIVOS EN DRIVE POR ID
    # ------------------------------------------------------
    verificados = {}
    errores = []

    for subido in subidos:
        archivo_id = subido.get("id")
        nombre = subido.get("name")

        if not archivo_id:
            errores.append(
                f"{nombre}: Drive no devolvió un ID válido"
            )
            continue

        try:
            archivo_drive = service.files().get(
                fileId=archivo_id,
                fields="id,name,size,parents,trashed"
            ).execute()

            # 💖 Editado por Rami
            # Verificar que siga dentro de la carpeta original.
            if folder_id not in archivo_drive.get("parents", []):
                errores.append(
                    f"{nombre}: el archivo no está en la carpeta esperada"
                )
                continue

            if archivo_drive.get("trashed", False):
                errores.append(
                    f"{nombre}: el archivo aparece en la papelera"
                )
                continue

            if archivo_drive.get("name") != nombre:
                errores.append(
                    f"{nombre}: nombre devuelto por Drive "
                    f"no coincide ({archivo_drive.get('name')})"
                )
                continue

            # Buscar el archivo local correspondiente.
            clave = nombre.casefold()
            archivo_local = encontrados.get(clave)

            if archivo_local is None:
                errores.append(
                    f"{nombre}: no se encontró el archivo local"
                )
                continue

            tamano_local = archivo_local.stat().st_size
            tamano_drive = int(archivo_drive.get("size", 0))

            if tamano_local != tamano_drive:
                errores.append(
                    f"{nombre}: tamaño local {tamano_local}, "
                    f"Drive {tamano_drive}"
                )
                continue

            verificados[clave] = archivo_drive

            print(
                f"🔎 RUSH → Verificado: {nombre} "
                f"({tamano_drive:,} bytes)"
            )

        except Exception as e:
            errores.append(
                f"{nombre}: error consultando el archivo por ID: {e}"
            )

    if errores:
        raise RuntimeError(
            "La verificación de Drive no fue satisfactoria:\n"
            + "\n".join(errores[:30])
        )

    if len(verificados) != len(encontrados):
        raise RuntimeError(
            "La cantidad de archivos verificados no coincide "
            "con la cantidad de resultados locales."
        )

    print("\n" + "=" * 60)
    print("✅ RUSH → SUBIDA Y VERIFICACIÓN COMPLETADAS")
    print(f"🖼️ Archivos verificados: {len(encontrados)}")
    print(f"📁 Carpeta ID: {folder_id}")
    print("=" * 60)

    return {
        "ok": True,
        "folder_id": folder_id,
        "total_archivos": len(encontrados),
        "archivos": [
            archivo.name
            for archivo in encontrados.values()
        ]
    }


# 💖 Editado por Rami
def limpiar_output_rush(operacion, capitulo, idioma=None):
    """
    Elimina únicamente el resultado local de la ejecución RUSH
    después de confirmar su entrega.
    """
    import shutil

    operacion = str(operacion).strip().upper()
    capitulo = str(capitulo).strip()

    if not capitulo:
        raise ValueError("El capítulo no puede estar vacío.")

    # ------------------------------------------------------
    # 1. DETERMINAR RESULTADO
    # ------------------------------------------------------
    if operacion == "CLEAN":
        carpeta_output = (RUSH_CLEAN_DIR / "output").resolve()
#        objetivo = (carpeta_output / capitulo).resolve()
        objetivo = carpeta_output / capitulo

    elif operacion == "OCR":
        idioma = str(idioma or "").strip().upper()

        if idioma not in {"ING", "INDO", "CHIN", "KR", "RU"}:
            raise ValueError(f"Idioma RUSH no válido: {idioma}")

        carpeta_output = (RUSH_OCR_DIR / "output").resolve()
#        objetivo = (carpeta_output / f"{capitulo}_{idioma}.txt").resolve()
        objetivo = carpeta_output / f"{capitulo}_{idioma}.txt"

    else:
        raise ValueError(f"Operación RUSH no válida: {operacion}")

    # ------------------------------------------------------
    # 2. PROTEGER LA RUTA DE OUTPUT
    # ------------------------------------------------------
    if objetivo.parent != carpeta_output:
        raise RuntimeError(
            f"Ruta de limpieza no válida: {objetivo}"
        )

    if objetivo.is_symlink():
        raise RuntimeError(
            f"No se eliminará un enlace simbólico: {objetivo}"
        )
    objetivo = objetivo.resolve()
    if not objetivo.exists():
        print(
            f"⚠️ RUSH → No hay resultado para limpiar: {objetivo}"
        )
        return {
            "ok": True,
            "eliminado": False,
            "ruta": str(objetivo)
        }

    # ------------------------------------------------------
    # 3. ELIMINAR ÚNICAMENTE EL RESULTADO INDICADO
    # ------------------------------------------------------
    if operacion == "CLEAN":
        if not objetivo.is_dir():
            raise NotADirectoryError(
                f"El resultado CLEAN no es una carpeta: {objetivo}"
            )

        shutil.rmtree(objetivo)

    else:
        if not objetivo.is_file():
            raise RuntimeError(
                f"El resultado OCR no es un archivo: {objetivo}"
            )

        objetivo.unlink()

    print(
        f"🧹 RUSH → Resultado eliminado: {objetivo}"
    )

    return {
        "ok": True,
        "eliminado": True,
        "ruta": str(objetivo)
    }

# Funciones de Saku_Cover
async def buscar_canal_proyecto_cover(thread):
    """
    Identifica el canal de proyecto a partir del mensaje
    que creó el hilo de Cover.

    Devuelve:
        {
            "ok": bool,
            "motivo": str | None,
            "channel": discord.TextChannel | None
        }
    """

    resultado = {
        "ok": False,
        "motivo": None,
        "channel": None
    }

    # 1. VALIDAR QUE SEA UN HILO
    if not isinstance(thread, discord.Thread):
        resultado["motivo"] = (
            "El comando debe ejecutarse dentro de un hilo."
        )
        return resultado

    # 2. RECUPERAR MENSAJE INICIAL
    try:
        mensaje_inicial = await thread.parent.fetch_message(
            thread.id
        )

    except Exception as e:
        resultado["motivo"] = (
            f"No pude recuperar el mensaje inicial del hilo: {e}"
        )
        return resultado

    # 3. BUSCAR MENCIÓN DE CANAL
    menciones = mensaje_inicial.channel_mentions

    if len(menciones) != 1:
        resultado["motivo"] = (
            "El mensaje inicial del hilo debe contener "
            "exactamente una mención de canal."
        )
        return resultado

    canal_proyecto = menciones[0]

    # 4. VALIDAR QUE EL CANAL EXISTA EN EL SERVIDOR
    canal_servidor = thread.guild.get_channel(
        canal_proyecto.id
    )

    if canal_servidor is None:
        resultado["motivo"] = (
            "No pude localizar el canal de proyecto "
            "dentro de este servidor."
        )
        return resultado

    # 5. RESULTADO CORRECTO
    resultado["ok"] = True
    resultado["channel"] = canal_servidor

    return resultado
async def obtener_carpeta_ready_cover(channel):
    """
    Busca el único Drive fijado en el canal de proyecto
    y localiza o crea la carpeta Ready.
    Devuelve:
        {
            "ok": bool,
            "motivo": str | None,
            "service": object | None,
            "drive_id": str | None,
            "ready_id": str | None,
            "ready_nombre": str | None
        }
    """
    resultado = {
        "ok": False,
        "motivo": None,
        "service": None,
        "drive_id": None,
        "ready_id": None,
        "ready_nombre": None
    }
    # 1. LEER MENSAJES FIJADOS
    try:
        pins = await channel.pins()
    except Exception as e:
        resultado["motivo"] = (
            f"No pude leer los mensajes fijados: {e}"
        )
        return resultado
    # 2. EXTRAER IDS ÚNICOS DE DRIVE
    drive_ids = set()
    for msg in pins:
        texto = (
            (msg.content or "")
            + "\n"
            + " ".join(att.url for att in msg.attachments)
        )
        for link in extract_drive_links(texto):
            folder_id = extract_id(link)
            if folder_id:
                drive_ids.add(folder_id)
    if not drive_ids:
        resultado["motivo"] = (
            "No encontré ningún enlace de Google Drive "
            "en los mensajes fijados."
        )
        return resultado
    if len(drive_ids) > 1:
        resultado["motivo"] = (
            f"Encontré {len(drive_ids)} carpetas de Drive "
            "en los mensajes fijados. "
            "Se requiere exactamente una."
        )
        return resultado
    drive_id = next(iter(drive_ids))
    # 3. AUTENTICACIÓN
    try:
        creds = authenticate_assist()
        service = build(
            "drive",
            "v3",
            credentials=creds
        )
    except Exception as e:
        resultado["motivo"] = (
            f"Error de autenticación de Drive: {e}"
        )
        return resultado
    # 4. VALIDAR DRIVE PRINCIPAL
    try:
        drive_principal = service.files().get(
            fileId=drive_id,
            fields="id,name,mimeType,trashed"
        ).execute()
        if (
            drive_principal.get("mimeType")
            != "application/vnd.google-apps.folder"
            or drive_principal.get("trashed")
        ):
            resultado["motivo"] = (
                "El enlace fijado no corresponde "
                "a una carpeta válida de Google Drive."
            )
            return resultado
    except Exception as e:
        resultado["motivo"] = (
            f"No pude acceder al Drive principal: {e}"
        )
        return resultado
    # 5. BUSCAR READY
    try:
        elementos = listar_elementos_drive(
            service,
            drive_id
        )

    except Exception as e:
        resultado["motivo"] = (
            f"No pude revisar el contenido del Drive: {e}"
        )
        return resultado

    carpetas_ready = [
        item
        for item in elementos
        if (
            item["mimeType"]
            == "application/vnd.google-apps.folder"
            and re.fullmatch(
                r"\s*ready(?:\s*\([^)]*\))?\s*",
                item["name"],
                re.IGNORECASE
            )
        )
    ]             
    # 6. EVITAR AMBIGÜEDADES
    if len(carpetas_ready) > 1:
        resultado["motivo"] = (
            f"Encontré {len(carpetas_ready)} carpetas Ready. "
            "No puedo determinar cuál utilizar."
        )
        return resultado
    # 7. UTILIZAR READY EXISTENTE
    if len(carpetas_ready) == 1:
        ready = carpetas_ready[0]
        ready_id = ready["id"]
        ready_nombre = ready["name"]
    # 8. CREAR READY SI NO EXISTE
    else:
        try:
            ready = service.files().create(
                body={
                    "name": "Ready",
                    "mimeType": "application/vnd.google-apps.folder",
                    "parents": [drive_id]
                },
                fields="id,name,mimeType,parents"
            ).execute()
            ready_id = ready["id"]
            ready_nombre = ready["name"]
            # Verificar que la carpeta creada sea correcta
            if (
                ready.get("mimeType")
                != "application/vnd.google-apps.folder"
                or drive_id not in ready.get("parents", [])
            ):
                resultado["motivo"] = (
                    "Google Drive respondió a la creación, "
                    "pero no pude verificar la carpeta Ready."
                )
                return resultado
        except Exception as e:
            resultado["motivo"] = (
                f"No pude crear la carpeta Ready: {e}"
            )
            return resultado
    # 9. RESULTADO CORRECTO
    resultado["ok"] = True
    resultado["service"] = service
    resultado["drive_id"] = drive_id
    resultado["ready_id"] = ready_id
    resultado["ready_nombre"] = ready_nombre
    print(
        f"✅ COVER → Carpeta Ready localizada\n"
        f"   Drive: {drive_principal['name']}\n"
        f"   Carpeta: {ready_nombre}\n"
        f"   ID: {ready_id}"
    )
    return resultado
async def subir_cover_drive(service, ready_id, attachment, nombre):
    """
    Sube una imagen a la carpeta Ready de Google Drive.
    Conserva la extensión original y verifica:
        - ID del archivo.
        - Nombre.
        - Carpeta de destino.
        - Tamaño del archivo.
    No sobrescribe archivos existentes.
    """
    resultado = {
        "ok": False,
        "motivo": None,
        "file_id": None,
        "file_name": None,
        "file_size": None
    }
    # 1. VALIDAR NOMBRE
    if not nombre or not nombre.strip():
        resultado["motivo"] = "El nombre del archivo está vacío."
        return resultado
    # 2. COMPROBAR QUE READY EXISTA
    try:
        carpeta = service.files().get(
            fileId=ready_id,
            fields="id,name,mimeType,trashed"
        ).execute()
        if (
            carpeta.get("mimeType")
            != "application/vnd.google-apps.folder"
            or carpeta.get("trashed")
        ):
            resultado["motivo"] = (
                "La carpeta Ready no es válida."
            )
            return resultado
    except Exception as e:
        resultado["motivo"] = (
            f"No pude verificar la carpeta Ready: {e}"
        )
        return resultado
    # 3. COMPROBAR SI EL NOMBRE YA EXISTE
    try:
        existentes = service.files().list(
            q=(
                f"'{ready_id}' in parents "
                f"and trashed=false "
                f"and name='{nombre.replace(chr(39), chr(92) + chr(39))}'"
            ),
            fields="files(id,name,mimeType)",
            pageSize=100
        ).execute()
        if existentes.get("files"):
            resultado["motivo"] = (
                f"Ya existe un archivo llamado {nombre} "
                "en la carpeta Ready."
            )
            return resultado
    except Exception as e:
        resultado["motivo"] = (
            f"No pude comprobar si el archivo ya existe: {e}"
        )
        return resultado
    # 4. DESCARGAR ADJUNTO DESDE DISCORD
    try:
        contenido = await attachment.read()
    except Exception as e:
        resultado["motivo"] = (
            f"No pude leer el archivo adjunto: {e}"
        )
        return resultado
    # 5. PREPARAR SUBIDA
    try:
        archivo_memoria = BytesIO(contenido)
        media = MediaIoBaseUpload(
            archivo_memoria,
            mimetype=attachment.content_type or "application/octet-stream",
            resumable=True
        )
        metadata = {
            "name": nombre,
            "parents": [ready_id]
        }
        # 6. SUBIR ARCHIVO
        archivo = service.files().create(
            body=metadata,
            media_body=media,
            fields="id,name,mimeType,size,parents"
        ).execute()
    except Exception as e:
        resultado["motivo"] = (
            f"Error durante la subida a Google Drive: {e}"
        )
        return resultado
    # 7. VERIFICAR ARCHIVO SUBIDO
    try:
        verificacion = service.files().get(
            fileId=archivo["id"],
            fields="id,name,mimeType,size,parents,trashed"
        ).execute()
        if verificacion.get("trashed"):
            resultado["motivo"] = (
                "El archivo aparece en la papelera de Drive."
            )
            return resultado
        if verificacion.get("name") != nombre:
            resultado["motivo"] = (
                "El nombre del archivo no coincide."
            )
            return resultado
        if ready_id not in verificacion.get("parents", []):
            resultado["motivo"] = (
                "El archivo no quedó dentro de Ready."
            )
            return resultado
        if int(verificacion.get("size", -1)) != len(contenido):
            resultado["motivo"] = (
                "El tamaño del archivo no coincide con "
                "el adjunto original."
            )
            return resultado
    except Exception as e:
        resultado["motivo"] = (
            f"No pude verificar el archivo subido: {e}"
        )
        return resultado
    # 8. RESULTADO CORRECTO
    resultado["ok"] = True
    resultado["file_id"] = archivo["id"]
    resultado["file_name"] = nombre
    resultado["file_size"] = len(contenido)
    print(
        f"✅ COVER → Archivo subido correctamente\n"
        f"   Nombre: {nombre}\n"
        f"   Tamaño: {len(contenido)} bytes\n"
        f"   Carpeta: Ready"
    )
    return resultado

# Eventos de Discord
@bot.event
async def on_ready():
    revisar_asignaciones_atrasadas.start()
    if not calendario_window.is_running():
        calendario_window.start()
    print(f"✨ Bot en línea como {bot.user}")
# Bloqueo global para registros
registro_lock = asyncio.Lock()
@bot.event
async def on_message(message):
    if message.author.bot:
        await bot.process_commands(message)
        return
    # detectar canal registro
    tipo_registro = None
    for tipo, canales in CANALES_REGISTRO.items():
        if message.channel.id in canales:
            tipo_registro = tipo
            break
    if not tipo_registro:
        await bot.process_commands(message)
        return
    # debe mencionar canal
    if not message.channel_mentions:
        return
    canal_proyecto = message.channel_mentions[0]

    # detectar número capítulo
    match = re.search(r"\b(\d{1,3})\b", message.content)
    if not match:
        return
    cap = int(match.group(1))
    if cap > 99:
        return

    # nombre del hilo según tipo de registro
    if tipo_registro == "regis-clean":
        nombre_hilo = "LIMPIEZA"
    elif tipo_registro == "regis-type":
        nombre_hilo = "EDICIÓN"
    elif tipo_registro == "regis-trad":
        nombre_hilo = "TRADUCCIÓN"
    elif tipo_registro == "regis-tyclean":
        nombre_hilo = "CL/ED"

    # obtener hilo
    hilo = await obtener_o_crear_hilo(canal_proyecto, nombre_hilo)
    # obtener mensaje registro
    registro = await obtener_registro(hilo)
    fecha = datetime.now().strftime("%d-%b-%Y")

    async with registro_lock:
        lineas = registro.content.split("\n")
        indice = cap + 2  # porque hay encabezado
        # detectar si ya hay mención
        if "<@" in lineas[indice]:
            # formato duplicado
            duplicado = f"⚠️ {cap:02d} -- {message.author.mention} *({fecha})* **(DUPLICADO)**"
            if tipo_registro == "regis-trad":
                idioma = re.search(r"\b[A-Z]{2,4}\b", message.content.upper())
                if idioma:
                    duplicado = f"⚠️ {cap:02d} -{idioma.group(0)}- {message.author.mention} *({fecha})* **(DUPLICADO)**"
            # insertar duplicado justo debajo de la línea original
            lineas.insert(indice + 1, duplicado)
        else:
            # registro normal
            if tipo_registro == "regis-trad":
                idioma = re.search(r"\b[A-Z]{2,4}\b", message.content.upper())
                if idioma:
                    lineas[indice] = f"- {cap:02d} -{idioma.group(0)}- {message.author.mention} *({fecha})*"
                else:
                    lineas[indice] = f"- {cap:02d} -- {message.author.mention} *({fecha})*"
            else:
                lineas[indice] = f"- {cap:02d} -- {message.author.mention} *({fecha})*"
        # actualizar mensaje
        await registro.edit(content="\n".join(lineas))
    await bot.process_commands(message)

async def enviar_recordatorio(
    guild,
    proyecto,
    asign_channel_id,
    mention,
    capitulo,
    msg_id,
    proceso="TRAD",
    emoji="🟡"
):
    nombre_canal = proyecto.lstrip("#")
    canal = discord.utils.get(guild.channels, name=nombre_canal)

    if not canal:
        print(f"⚠ No se encontró el canal del proyecto: {nombre_canal}")
        return

    mensaje_link = f"https://discord.com/channels/{guild.id}/{asign_channel_id}/{msg_id}"
    embed = discord.Embed(
        title="⋆ ˖ ⏱︎.ᐟ ",
        description=(
            f"## Hola {mention},\n\n"
            f"Se te consulta sobre el capítulo **{capitulo}** -- *({proceso}).*"
        ),
        color=0xFFB6C1  # rosita 🌸
    )
    embed.add_field(
        name="Mensaje de asignación:",
        value=f"╰┈➤ {mensaje_link}",
        inline=False
    )
    embed.add_field(
        name="Acción requerida:",
        value=(
            f"*Si ya lo completaste, reacciona con {emoji}.*\n"
            f"*Si no lo has comenzado, has alcanzado el plazo límite y el capítulo podrá ser reasignado.*"
        ),
        inline=False
    )
    embed.set_footer(text="SAKU_BOT 🌸 ૮₍˶ᵔ ᵕ ᵔ˶ ₎ა")
    await canal.send(
        content=f" (╭ರ_•́) ||{mention}||",  # espacio con spoiler
        embed=embed
    )

# Comando !drive
@bot.command()
async def drive(ctx):
    global last_drive_time
    if not await check_drive_cooldown(ctx):
        return
    last_drive_time = time.time()
    if ctx.guild.id not in GUILD_IDS:
        return await ctx.send("❌ Este comando no está autorizado en este servidor.")

    await ctx.send("🔍 Buscando enlaces de Drive en los mensajes fijados...")

    creds = authenticate()
    service = build("drive", "v3", credentials=creds)
    pinned_messages = await ctx.channel.pins()

    found_any = False  # 🌸 Bandera para saber si hubo enlaces

    for msg in pinned_messages:
        links = extract_drive_links(msg.content)
        if not links:
            continue

        found_any = True  # Sí hubo al menos un enlace

        for link in links:
            folder_id = extract_id(link)
            if not folder_id:
                continue

            try:
                items = service.files().list(
                    q=f"'{folder_id}' in parents and trashed=false",
                    fields="files(id,name,mimeType)"
                ).execute().get("files", [])
                raw_caps = []
                trad_caps = []
                clean_caps = []
                type_caps = []
                qc_caps = []
                cover_caps = []
                for item in items:
                    if item["mimeType"] != "application/vnd.google-apps.folder":
                        continue
                    name_lower = item["name"].lower()
                    if "raw" in name_lower:
                        raw_caps = traverse_folder(service, item["id"])
                    elif "trad" in name_lower or "traducción" in name_lower:
                        trad_caps = traverse_trad(service, item["id"])
                    elif "clean" in name_lower or "limpieza" in name_lower:
                        clean_caps = traverse_folder(service, item["id"])
                    elif "type" in name_lower or "edi" in name_lower:
                        type_caps = traverse_folder(service, item["id"])
                    elif "qc" in name_lower or "ready" in name_lower:
                        qc_caps = traverse_folder(service, item["id"])
                        cover_caps = traverse_cover(service, item["id"])

                # --- 💖 Embed bonito con color sakura ---
                embed = discord.Embed(
                    title="🌸 Saku — Revisión de Drive",
                    description=f"**📁 Carpeta revisada:**\n{link}",
                    color=0xFFB6C1
                )
                embed.add_field(name="💫 RAW", value=join_ranges(raw_caps), inline=True)
                embed.add_field(name="💬 TRAD", value=join_ranges(trad_caps), inline=True)
                embed.add_field(name="🧼 CLEAN", value=join_ranges(clean_caps), inline=True)
                embed.add_field(name="🖋 TYPE", value=join_ranges(type_caps), inline=True)
                embed.add_field(name="🎨 COVER", value=join_ranges(cover_caps), inline=True)
                embed.add_field(name="⬆️ CHECKED", value=join_ranges(qc_caps), inline=True)
                embed.set_footer(text="Revisión completada con éxito 🌸")

                await ctx.send(embed=embed)

            except Exception as e:
                embed_error = discord.Embed(
                    title="⚠️ Saku — Error de acceso",
                    description="No se pudo acceder a la API. Verifica permisos de Drive.\n"
                                "Debe permitir acceso a **soulferre1995@gmail.com**",
                    color=0xFFD1DC
                )
                embed_error.set_footer(text=str(e))
                await ctx.send(embed=embed_error)

    # 🌸 Si no se encontró ningún enlace Drive
    if not found_any:
        embed_no_links = discord.Embed(
            title="🌸 Saku_Drive — *Sin enlaces fijados*",
            description="No encontré ningún enlace de Google Drive en los mensajes fijados.\n"
                        "Fíjalo primero y vuelve a intentarlo 💖",
            color=0xFFB6C1
        )
        embed_no_links.set_footer(text="Asegúrate de fijar el enlace DRIVE apropiadamente 💖")
        await ctx.send(embed=embed_no_links)

# Comando !sitio
@bot.command()
async def sitio(ctx):
    if ctx.guild.id not in GUILD_IDS:
        return await ctx.send("❌ Este comando no está autorizado en este servidor.")
    await ctx.send("🔍 Buscando enlaces de proyecto en los mensajes fijados...")
    pins_data = await read_channel_pins(ctx.channel)
    tasks = []
    task_map = {}  # para saber qué resultado pertenece a qué sitio
    # --- CATHARSIS ---
    if pins_data["LINK_CATH"]:
        loop = asyncio.get_running_loop()
        tasks.append(loop.run_in_executor(CATH_EXECUTOR,evento_cath,pins_data["LINK_CATH"], pins_data.get("PRE_CATH", False)))
        task_map[len(tasks)-1] = "catharsis"
    else:
        task_map["catharsis"] = "ND"
    # --- ETERNAL ---
    if pins_data["LINK_ETER"]:
        tasks.append(asyncio.to_thread(evento_eter, pins_data["LINK_ETER"], pins_data.get("PRE_ETER", False)))
        task_map[len(tasks)-1] = "eternal"
    else:
        task_map["eternal"] = "ND"
    # --- LECTOR ---
    if pins_data["LINK_LEC"]:
        tasks.append(asyncio.to_thread(evento_lec, pins_data["LINK_LEC"], pins_data.get("PRE_LEC", False)))
        task_map[len(tasks)-1] = "lector"
    else:
        task_map["lector"] = "ND"
    # --- CAPIBARA ---
    if pins_data["LINK_COL"]:
        tasks.append(asyncio.to_thread(evento_capi, pins_data["LINK_COL"],pins_data.get("PRE_COL", False)))
        task_map[len(tasks)-1] = "capi"
    else:
        task_map["capi"] = "ND"
    # --- MANGATION ---
    if pins_data["LINK_MANGA"]:
        tasks.append(asyncio.to_thread(evento_manga,pins_data["LINK_MANGA"],pins_data.get("PRE_MANGA", False)))
        task_map[len(tasks) - 1] = "manga"
    else:
        task_map["manga"] = "ND"
    if not tasks:
        embed = discord.Embed(
            title="🌸 Saku_Search — *Sin enlaces encontrados*",
            description="No hay enlaces válidos en los mensajes fijados.",
            color=0xF8C8DC
        )
        embed.set_footer(text="Asegúrate de fijar mensajes con los enlaces correctos 💖")
        return await ctx.send(embed=embed)
    resultados = await asyncio.gather(*tasks, return_exceptions=True)
    resultado_dict = {
        "catharsis_cap": "N/D",
        "catharsis_date": "N/D",
        "eternal_cap": "N/D",
        "eternal_date": "N/D",
        "lector_cap": "N/D",
        "lector_date": "N/D",
        "col_cap": "N/D",
         "col_date": "N/D",
        "manga_cap": "N/D",
        "manga_date": "N/D"
    }
    # --- Procesar resultados reales ---
    for i, res in enumerate(resultados):
        sitio = task_map.get(i)
        if not sitio:
            continue
        if isinstance(res, Exception):
            continue
        if isinstance(res, str) and res.startswith("❌"):
            if sitio == "catharsis":
                resultado_dict["catharsis_cap"] = "N/A"
                resultado_dict["catharsis_date"] = "N/A"
            elif sitio == "eternal":
                resultado_dict["eternal_cap"] = "N/A"
                resultado_dict["eternal_date"] = "N/A"
            elif sitio == "lector":
                resultado_dict["lector_cap"] = "N/A"
                resultado_dict["lector_date"] = "N/A"
            elif sitio == "capi":
                resultado_dict["col_cap"] = "N/A"
                resultado_dict["col_date"] = "N/A"
            elif sitio == "manga":
                resultado_dict["manga_cap"] = "N/A"
                resultado_dict["manga_date"] = "N/A"
            continue
        cap_match = re.search(r'Capítulo: ([^\n]+)', res)
        act_match = re.search(r'Actualizado: ([^\n]+)', res)
        cap_texto = cap_match.group(1) if cap_match else "N/D"
        dias_texto = act_match.group(1) if act_match else "N/D"
        if sitio == "catharsis":
            resultado_dict["catharsis_cap"] = cap_texto
            resultado_dict["catharsis_date"] = dias_texto
            sitio_nombre = "CATHARSIS"
        elif sitio == "eternal":
            resultado_dict["eternal_cap"] = cap_texto
            resultado_dict["eternal_date"] = dias_texto
            sitio_nombre = "ETERNAL"
        elif sitio == "lector":
            resultado_dict["lector_cap"] = cap_texto
            resultado_dict["lector_date"] = dias_texto
            sitio_nombre = "LECTORJPG"
        elif sitio == "capi":
            resultado_dict["col_cap"] = cap_texto
            resultado_dict["col_date"] = dias_texto
            sitio_nombre = "CAPIBARA"
        elif sitio == "manga":
            resultado_dict["manga_cap"] = cap_texto
            resultado_dict["manga_date"] = dias_texto
            sitio_nombre = "MANGATION"
        # ✅ SOLO mostrar embed si hay link (o sea, si entró aquí)
        sitio_icono = {"CATHARSIS": "❤️", "ETERNAL": "🌟", "LECTORJPG": "📚", "CAPIBARA": "🐑", "MANGATION": "🧧"}[sitio_nombre]
        embed = discord.Embed(
            title=f"{sitio_icono} {sitio_nombre}",
            description=f"Capítulo: {cap_texto}\nActualizado: {dias_texto}",
            color=obtener_color(dias_texto, sitio_nombre)
        )
        await ctx.send(embed=embed)
    canal = ctx.channel.name
    categoria = ctx.channel.category.name if ctx.channel.category else "Sin categoría"
    escribir_a_hoja(canal, categoria,resultado_dict)
def escribir_a_hoja(canal, categoria, resultados):
    try:
        range_name = f"{SHEET_NAME}!A2:M"  # <-- empieza en fila 2
        resp = sheet.values().get(spreadsheetId=SPREADSHEET_ID, range=range_name).execute()
        values = resp.get("values", [])

        fila_existente = None
        ultimo_item = 0

        for i, row in enumerate(values, start=2):  # <-- offset de fila 2
            if len(row) > 0 and row[0].isdigit():
                ultimo_item = max(ultimo_item, int(row[0]))
            if len(row) > 1 and row[1].strip().lower() == canal.lower():
                fila_existente = i

        item_val = fila_existente - 1 if fila_existente else (ultimo_item + 1)
        fila = [
            str(item_val),
            canal,
            categoria,
            resultados.get("catharsis_cap", "N/D"),
            resultados.get("catharsis_date", "N/D"),
            resultados.get("eternal_cap", "N/D"),
            resultados.get("eternal_date", "N/D"),
            resultados.get("lector_cap", "N/D"),
            resultados.get("lector_date", "N/D"),
            resultados.get("col_cap", "N/D"),
            resultados.get("col_date", "N/D"),      
            resultados.get("manga_cap", "N/D"),
            resultados.get("manga_date", "N/D")    
        ]

        body = {"values": [fila]}

        if fila_existente:
            rango_actualizar = f"{SHEET_NAME}!A{fila_existente}:M{fila_existente}"
            sheet.values().update(
                spreadsheetId=SPREADSHEET_ID,
                range=rango_actualizar,
                valueInputOption="RAW",
                body=body
            ).execute()
        else:
            sheet.values().append(
                spreadsheetId=SPREADSHEET_ID,
                range=range_name,
                valueInputOption="RAW",
                insertDataOption="INSERT_ROWS",
                body=body
            ).execute()

    except Exception as e:
        print(f"❌ Error al escribir en la hoja: {e}")
        
# Comando !table
@bot.command()
@rol_permitido("table")
async def table(ctx):
    if ctx.guild.id not in GUILD_IDS:
        return await ctx.send("❌ Este comando no está autorizado en este servidor.")

    await ctx.send("🔍 Analizando lista...")

    def extraer_dias(texto):
        if not texto or texto.lower() in ["n/a", "no disponible"]:
            return None
        if "mes" in texto:
            m = re.search(r"(\d+)\s*mes", texto)
            return int(m.group(1)) * 30 if m else 30
        m = re.search(r"(\d+)\s*día", texto)
        return int(m.group(1)) if m else None

    def obtener_icono(sitio, dias):
        if dias is None:
            return "⚪"
        if sitio == "CATHARSIS":
            if dias > 14:
                return "🔴"
            elif dias > 7:
                return "🟡"
            else:
                return "🟢"
        else:  # ETERNAL o LECTOR
            if dias > 60:
                return "🔴"
            elif dias > 45:
                return "🟡"
            else:
                return "🟢"

    try:
        range_name = f"{SHEET_NAME}!A2:K"
        resp = sheet.values().get(spreadsheetId=SPREADSHEET_ID, range=range_name).execute()
        values = resp.get("values", [])

        if not values:
            return await ctx.send("❌ No hay datos registrados en la hoja.")

        proyectos = []
        for row in values:
            if len(row) < 10:
                continue
            canal_nombre = row[1]
            categoria = row[2] if len(row) > 2 else "Sin categoría"
            cath_date = row[4]
            eter_date = row[6]
            lec_date = row[8]
            col_date = row[10]

            urg_total = sum(
                d for d in [
                    extraer_dias(cath_date),
                    extraer_dias(eter_date),
                    extraer_dias(lec_date),
                    extraer_dias(col_date)
                ] if d is not None
            )

            proyectos.append({
                "canal": canal_nombre,
                "categoria": categoria,
                "cath_cap": row[3], "cath_date": cath_date,
                "eter_cap": row[5], "eter_date": eter_date,
                "lec_cap": row[7], "lec_date": lec_date,
                "col_cap": row[9], "col_date": col_date,
                "urg": urg_total
            })

        proyectos.sort(key=lambda x: x["urg"], reverse=True)

        total = len(proyectos)
        por_bloque = 10
        grupos = [proyectos[i:i+por_bloque] for i in range(0, total, por_bloque)]

        for i, grupo in enumerate(grupos, start=1):
            texto = ""
            for p in grupo:
                canal_obj = discord.utils.get(ctx.guild.channels, name=p["canal"])
                canal_mencion = f"<#{canal_obj.id}>" if canal_obj else f"#{p['canal']}"

                # convertir fechas a días
                d_cath = extraer_dias(p["cath_date"])
                d_eter = extraer_dias(p["eter_date"])
                d_lec = extraer_dias(p["lec_date"])
                d_col = extraer_dias(p["col_date"])

                # obtener iconos
                i_cath = obtener_icono("CATHARSIS", d_cath)
                i_eter = obtener_icono("ETERNAL", d_eter)
                i_lec = obtener_icono("LECTOR", d_lec)
                i_col = obtener_icono("COLOR", d_col)

                texto += (
                    f"**{canal_mencion} — {p['categoria']}**\n"
                    f"{i_cath} **CATHARSIS**: {p['cath_cap']} - *({p['cath_date']})*\n"
                    f"{i_eter} **ETERNAL**: {p['eter_cap']} - *({p['eter_date']})*\n"
                    f"{i_lec} **LECTORJPG**: {p['lec_cap']} - *({p['lec_date']})*\n"
                    f"{i_col} **COLORCITO**: {p['col_cap']} - *({p['col_date']})*\n\n"
                )

            embed = discord.Embed(
                title=f"📋 Resumen de proyectos ({min(i*por_bloque, total)}/{total})",
                description=texto,
                color=0xF8C8DC
            )
            await ctx.send(embed=embed)

    except Exception as e:
        await ctx.send(f"❌ Error al obtener los datos: {e}")
        print(f"❌ Error en !table: {e}")
# Comando !acceso
@bot.command()
@commands.has_any_role(
    1357527939226533920,  # ADMIN
    1463686138689622250,  # QC
    1489027695307260006,  # HARINA
    1476769715006341323,  # MANTEQUILLA
    1489027850349576352   # AZÚCAR
)
async def acceso(ctx, user: discord.Member = None):
    """
    Otorga acceso de editor a un usuario según la lista USUARIOS.

    Además:
    - Lee USUARIOS!B:E.
    - B = Discord ID
    - C = Email
    - D = VPN (ignorada)
    - E = ACCESO
    - Si el canal comienza con NNN-, registra ese código en E.
    - Evita códigos duplicados.
    - Si el usuario ya tenía acceso en Drive, mantiene el mensaje público
      pero sincroniza igualmente la columna E.
    - Si el canal no tiene código (ej. fuerza-del-destino), no modifica E.
    """

    if user is None:
        embed = discord.Embed(
            title="🌸 Saku — Acceso",
            description=(
                "Debes mencionar a un usuario. "
                "Ejemplo: `!acceso @usuario`"
            ),
            color=0xFFB6C1
        )
        await ctx.send(embed=embed)
        return

    try:
        # ==========================================================
        # 1. IDENTIFICAR EL PROYECTO DESDE EL NOMBRE DEL CANAL
        # ==========================================================

        canal_nombre = ctx.channel.name.strip()

        # Esperamos algo como:
        # 025-fuerza-del-destino
        #
        # Si es simplemente:
        # fuerza-del-destino
        #
        # no habrá código de proyecto.

        match_proyecto = re.match(
            r"^(\d+)-",
            canal_nombre
        )

        if match_proyecto:
            codigo_proyecto = match_proyecto.group(1)

            print(
                f"🔎 acceso → "
                f"Proyecto detectado en canal: {codigo_proyecto}"
            )
        else:
            codigo_proyecto = None

            print(
                f"ℹ️ acceso → "
                f"Canal '{canal_nombre}' no tiene código de proyecto. "
                f"No se modificará USUARIOS!E."
            )

        # ==========================================================
        # 2. OBTENER ENLACE DRIVE FIJADO
        # ==========================================================

        drive_link = None

        # Leer mensajes fijados
        pinned = await ctx.channel.pins()
        for message in pinned:
            contenido = message.content or ""
            if "drive.google.com" in contenido:
                drive_link = contenido
                break

        if not drive_link:
            embed = discord.Embed(
                title="🌸 Saku — Acceso",
                description=(
                    "⚠️ No hay enlaces de Google Drive "
                    "fijados en este canal."
                ),
                color=0xFFB6C1
            )
            await ctx.send(embed=embed)
            return

        # ==========================================================
        # 3. EXTRAER ID DEL ARCHIVO/CARPETA
        # ==========================================================

        match = re.search(
            r"/(?:folders|file)/([a-zA-Z0-9_-]+)",
            drive_link
        )

        if not match:
            embed = discord.Embed(
                title="🌸 Saku — Acceso",
                description=(
                    "❌ No se pudo identificar el ID "
                    "de archivo o carpeta de Google Drive."
                ),
                color=0xFFB6C1
            )
            await ctx.send(embed=embed)
            return

        file_id = match.group(1)

        # ==========================================================
        # 4. LEER USUARIOS B:E
        # ==========================================================

        USERS_SHEET_NAME = os.getenv("USERS_SHEET_NAME")

        data = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{USERS_SHEET_NAME}!B2:E"
        ).execute().get("values", [])

        # ==========================================================
        # 5. BUSCAR USUARIO
        #
        # B = Discord ID
        # C = Email
        # D = VPN       ← IGNORADA
        # E = ACCESO
        # ==========================================================

        discord_id = str(user.id)

        matched = None
        matched_sheet_row = None

        for index, row in enumerate(data, start=2):

            if len(row) >= 2 and str(row[0]).strip() == discord_id:
                matched = row
                matched_sheet_row = index
                break

        if not matched:
            embed = discord.Embed(
                title="🌸 Saku — Acceso",
                description=(
                    f"❌ Usuario {user.mention} "
                    f"no encontrado en la lista USUARIOS."
                ),
                color=0xFFB6C1
            )
            await ctx.send(embed=embed)
            return

        email = matched[1].strip()

        # E puede no existir todavía si la fila está incompleta.
        acceso_actual = ""

        if len(matched) >= 4:
            acceso_actual = str(matched[3]).strip()

        print(
            f"👤 acceso → Usuario: {user} | "
            f"Discord ID: {discord_id} | "
            f"Email: {email}"
        )

        print(
            f"📋 acceso → Acceso actual: "
            f"{acceso_actual or '(vacío)'}"
        )

        # ==========================================================
        # 6. CREAR CLIENTE DRIVE
        # ==========================================================

        drive_service = build(
            "drive",
            "v3",
            credentials=creds
        )

        # ==========================================================
        # 7. VERIFICAR SI YA TIENE ACCESO
        # ==========================================================

        existing = None

        try:
            permissions = drive_service.permissions().list(
                fileId=file_id,
                fields="permissions(emailAddress,role)"
            ).execute()

            existing = next(
                (
                    p for p in permissions.get("permissions", [])
                    if p.get("emailAddress", "").lower() == email.lower()
                ),
                None
            )

        except Exception as e:
            print(
                f"⚠️ acceso → "
                f"No se pudieron consultar los permisos existentes: {e}"
            )

        # ==========================================================
        # 8. SI YA TENÍA ACCESO
        #
        # IMPORTANTE:
        # NO hacemos return.
        #
        # El mensaje público se mantiene igual,
        # pero continuamos para sincronizar USUARIOS!E.
        # ==========================================================

        if existing:

            embed = discord.Embed(
                title="🌸 Saku — Acceso",
                description=(
                    f"⚠️ {user.mention} ya tenía acceso "
                    f"como **{existing.get('role', 'desconocido')}**."
                ),
                color=0xFFB6C1
            )

            await ctx.send(embed=embed)

            print(
                f"ℹ️ acceso → "
                f"{email} ya tenía acceso como "
                f"{existing.get('role', 'desconocido')}."
            )

        else:

            # ======================================================
            # 9. OTORGAR ACCESO DE EDITOR
            # ======================================================

            try:

                drive_service.permissions().create(
                    fileId=file_id,
                    body={
                        "type": "user",
                        "role": "writer",
                        "emailAddress": email
                    },
                    fields="id"
                ).execute()

                embed = discord.Embed(
                    title="🌸 Saku — Acceso",
                    description=(
                        f"✅ Acceso concedido a {user.mention}."
                    ),
                    color=0xFFB6C1
                )

                await ctx.send(embed=embed)

                print(
                    f"✅ acceso → "
                    f"Acceso writer concedido a {email}."
                )

            except Exception as e:

                err_text = str(e)

                # Caso especial:
                # correo propietario / permiso no aplicable
                if (
                    "invalid or not applicable for the given permission type"
                    in err_text
                ):

                    embed = discord.Embed(
                        title="🌸 Saku — Acceso",
                        description=(
                            f"⚠️ No se pudo otorgar acceso a "
                            f"{user.mention}.\n"
                            f"Posiblemente ya es propietario o el "
                            f"correo no acepta permisos directos.\n\n"
                            f"🔔 <@&1357527939226533920>, "
                            f"revise manualmente el acceso al Drive."
                        ),
                        color=0xFFC0CB
                    )

                    await ctx.send(embed=embed)

                else:

                    embed = discord.Embed(
                        title="🌸 Saku — Acceso",
                        description=(
                            "❌ API no conectada, asegúrese de que "
                            "SAKU_BOT tenga acceso al Drive solicitado."
                        ),
                        color=0xFFB6C1
                    )

                    await ctx.send(embed=embed)

                print(f"[ERROR acceso] {e}")

                # Si Drive no pudo conceder acceso,
                # no sincronizamos el proyecto como si todo hubiera salido bien.
                return

        # ==========================================================
        # 10. SINCRONIZAR USUARIOS!E
        #
        # Solo si el canal tiene formato:
        #
        # NNN-nombre
        #
        # Ejemplo:
        # 025-fuerza-del-destino
        #
        # Si no hay código, no tocamos E.
        # ==========================================================

        if codigo_proyecto:

            accesos = [
                x.strip()
                for x in acceso_actual.split(",")
                if x.strip()
            ]

            # ======================================================
            # 11. EVITAR DUPLICADOS
            # ======================================================

            if codigo_proyecto in accesos:

                print(
                    f"ℹ️ acceso → "
                    f"Proyecto {codigo_proyecto} "
                    f"ya estaba registrado en USUARIOS!E."
                )

            else:

                # Agregar siempre al final.
                accesos.append(codigo_proyecto)

                nuevo_acceso = ",".join(accesos)

                # ==================================================
                # 12. ACTUALIZAR COLUMNA E
                # ==================================================

                sheet.values().update(
                    spreadsheetId=SPREADSHEET_ID,
                    range=f"{USERS_SHEET_NAME}!E{matched_sheet_row}",
                    valueInputOption="RAW",
                    body={
                        "values": [
                            [nuevo_acceso]
                        ]
                    }
                ).execute()

                print(
                    f"✅ acceso → "
                    f"USUARIOS!E{matched_sheet_row} actualizado: "
                    f"{nuevo_acceso}"
                )

        else:

            print(
                f"⏭️ acceso → "
                f"No se sincronizó USUARIOS!E porque "
                f"'{canal_nombre}' no tiene código de proyecto."
            )

    # ==============================================================
    # ERROR GENERAL
    # ==============================================================

    except Exception as e:

        embed = discord.Embed(
            title="🌸 Saku — Acceso",
            description=(
                "⚠️ Ocurrió un error inesperado "
                "al procesar el comando."
            ),
            color=0xFFB6C1
        )

        await ctx.send(embed=embed)

        print(
            f"[ERROR acceso general] {e}"
        )

# Comando !gen
@bot.command()
@rol_permitido("gen")
async def gen(ctx):
    if ctx.guild.id not in GUILD_IDS:
        return await ctx.send("❌ Este comando no está autorizado en este servidor.")
    await ctx.send("🔍 Procesando, porfavor espere...")
    try:
        # 1️⃣ Leer la columna B de la hoja LISTA (canales)
        range_name = f"{SHEET_NAME}!B2:B"  # columna B desde fila 2
        resp = sheet.values().get(spreadsheetId=SPREADSHEET_ID, range=range_name).execute()
        canales = [row[0].strip() for row in resp.get("values", []) if row]
        if not canales:
            return await ctx.send("❌ No se encontraron canales en la columna B.")
        # 2️⃣ Enviar mensaje de progreso inicial
        progress_msg = await ctx.send(f"🔄 Autollamado de sitios, revisando canales 0/{len(canales)}")
        # 3️⃣ Recorrer cada canal y ejecutar !sitio
        for i, canal_nombre in enumerate(canales, start=1):
            canal_obj = discord.utils.get(ctx.guild.channels, name=canal_nombre)
            if not canal_obj:
                await progress_msg.edit(content=f"⚠ Canal **{canal_nombre}** no encontrado. {i}/{len(canales)}")
                await asyncio.sleep(1)
                continue
            # Actualizar mensaje de progreso
            await progress_msg.edit(content=f"⏳ Procesando canal {i}/{len(canales)}: **{canal_nombre}**")
            # DummyCtx para invocar !sitio en el canal correcto
            class DummyMessage:
                def __init__(self, author, channel):
                    self.author = author
                    self.channel = channel
                    self.attachments = []
            class DummyCtx:
                def __init__(self, bot, channel, guild, author, send):
                    self.bot = bot
                    self.channel = channel
                    self.guild = guild
                    self.author = author
                    self.send = send
                    self.message = DummyMessage(author, channel)
                    self.view = None
            dummy_ctx = DummyCtx(
                bot=ctx.bot,
                channel=canal_obj,
                guild=ctx.guild,
                author=ctx.author,
                send=canal_obj.send  # ⚡ enviará embeds en el canal correcto
            )
            await sitio.invoke(dummy_ctx)
            await asyncio.sleep(10)  # espera de 8 segundos antes del siguiente canal
        # 4️⃣ Finalizar mensaje de progreso
        await progress_msg.edit(content=f"✅ Actualización completada: revisados {len(canales)}/{len(canales)} canales")
        # 5️⃣ Llamar !table en el canal de invocación
        await table.invoke(ctx)
    except Exception as e:
        await ctx.send(f"❌ Error durante !gen: {e}")
        print(f"❌ Error en comando !gen: {e}")
# Comando !update
@bot.command(name="update")
@canal_permitido("update")
@commands.has_guild_permissions(send_messages=True)
async def updater_cmd(ctx: commands.Context):
    author = ctx.author
    timeout = 120  # segundos para que responda en cada paso
    try:
        # 1) pedir canal
        await ctx.send(
            "Menciona el canal del que deseas plantilla de actualización con #"
        )
        msg1 = await bot.wait_for(
            "message",
            timeout=timeout,
            check=lambda m: m.author == author and m.channel == ctx.channel,
        )
        channel_input = msg1.content.strip()
        # 2) pedir singular/plural
        await ctx.send("`1` para **CAPÍTULO**\n`2` para **CAPÍTULOS**.")
        msg2 = await bot.wait_for(
            "message",
            timeout=timeout,
            check=lambda m: m.author == author and m.channel == ctx.channel,
        )
        choice = msg2.content.strip()
        if choice not in ("1", "2"):
            await ctx.send("Entrada no válida. Se asumirá *CAPÍTULO* (singular).")
            choice = "1"
        if choice == "1":
            palabra_caps = "𝓒𝓪𝓹𝓲𝓽𝓾𝓵𝓸"
            palabra_banner = "Capítulo"
        else:
            palabra_caps = "𝓒𝓪𝓹𝓲𝓽𝓾𝓵𝓸𝓼"
            palabra_banner = "Capítulos"
        # 3) pedir el texto del capítulo/rango
        await ctx.send(
            "Escribe el número o texto del capítulo (ej: `23`, `10 al 15`, `Especial 1`, `12 y 13`):"
        )
        msg3 = await bot.wait_for(
            "message",
            timeout=timeout,
            check=lambda m: m.author == author and m.channel == ctx.channel,
        )
        cap_text = msg3.content.strip()
        # 3.1) consulta de enlaces
        await ctx.send("¿Desea compartir enlaces directos?\n`1` Sí\n`2` No")
        msg_links = await bot.wait_for(
            "message",
            timeout=timeout,
            check=lambda m: m.author == author and m.channel == ctx.channel,
        )
        choice_links = msg_links.content.strip()
        use_links = True if choice_links == "1" else False
        # 4) construir variables
        await ctx.send("🔎 Buscando datos en la hoja y pins del canal...")
        try:
            vars_dict = await build_variables_for_channel(ctx, channel_input)
        except ValueError as e:
            if str(e) == "CANAL_NO_ENCONTRADO":
                await ctx.send(
                    "❌ No fue posible encontrar el canal indicado en los servidores del bot. Revisa que el canal exista y que esté en el mismo servidor."
                )
                return
            else:
                await ctx.send(f"❌ Error inesperado localizando el canal: {e}")
                return
        # 4.1 — Resolver link Catharsis con dominios alternativos si el fijado falla
        if vars_dict.get("LINK_CATH"):
            resolved_cath = await resolve_cath_domain(vars_dict["LINK_CATH"])
            vars_dict["LINK_CATH"] = resolved_cath
        # 4.2 — Resolver link Lector
        if vars_dict.get("LINK_LEC"):
            resolved_lec = await resolve_lec_domain(vars_dict["LINK_LEC"])
            vars_dict["LINK_LEC"] = resolved_lec
        # 5) render de plantillas
        texto = render_plantilla_fb(vars_dict, cap_text, palabra_caps, use_links)
        texto_dis = render_plantilla_dis(vars_dict, cap_text, palabra_caps, use_links)
        texto_tel = render_plantilla_tel(vars_dict, cap_text, palabra_caps, choice, use_links)
        texto_cath = render_plantilla_cath(vars_dict, cap_text)
        texto_eter = render_plantilla_eter(vars_dict, cap_text, palabra_caps)
        texto_lec = render_plantilla_lec(vars_dict, cap_text, palabra_caps)
        texto_col = render_plantilla_col(vars_dict, cap_text, palabra_caps)
        texto_manga = render_plantilla_manga(vars_dict, cap_text, palabra_caps)
        # 6) reportar estado de variables clave para depuración
        status_lines = []
        status_lines.append(f"Canal detectado: `{vars_dict.get('CHANNEL_NAME')}`")
        # sheet presence
        if vars_dict.get("TITULO") and vars_dict.get("SINOPSIS"):
            status_lines.append(
                "✅ Datos encontrados en Google Sheets (TÍTULO y SINOPSIS)."
            )
        else:
            status_lines.append(
                "⚠ Datos incompletos en Google Sheets (TÍTULO/SINOPSIS faltantes)."
            )
        # pins presence
        pins_info = []
        for k in ("LINK_CATH", "LINK_ETER", "LINK_LEC", "LINK_COL", "LINK_MANGA"):
            pins_info.append(f"{k}: {vars_dict.get(k) if vars_dict.get(k) else '[NO]'}")
        status_text = "\n".join(status_lines + ["Pins encontrados:"] + pins_info)
        canal_real = vars_dict.get("CHANNEL_OBJ")  # este es el canal real ya encontrado
        pins = await read_channel_pins(canal_real)
        portada = await buscar_portada(vars_dict["CHANNEL_OBJ"])
        if portada:
            await portada.save("temp.jpg")
            numeros = extraer_numeros(cap_text)
            cover_temp_path = None
            try:
                cover_url = await buscar_cover_global(
                    guild=vars_dict["CHANNEL_OBJ"].guild,
                    project_channel=vars_dict["CHANNEL_OBJ"],
                    numeros=numeros
                )
                if cover_url:
                    cover_temp_path = await descargar_cover(cover_url)
            except Exception as e:
                print(f"Error buscando cover: {e}")
            banner = generate_update_banner("temp.jpg", cap_text, palabra_caps, palabra_banner, cover_temp_path)
            file = discord.File(fp=banner, filename="update.png")
            await ctx.send("🖼️ Aquí tienes el banner:", file=file)
        else:
            print("❌ No se encontró portada.")
        LINK_CATH = pins.get("LINK_CATH")
        if LINK_CATH:
            LINK_CATH = await resolve_cath_domain(LINK_CATH)
        # 7) enviar preview y status
        await ctx.send("👇 **Previsualización FACEBOOK**\n\n" + "```" + texto + "```") #siempre
        await ctx.send("👇 **Previsualización TELEGRAM**\n\n" + "```" + texto_tel + "```") #siempre
        await ctx.send("👇 **Previsualización DISCORD**\n\n" + "```" + texto_dis + "```") #siempre
        if vars_dict.get("LINK_CATH"):
            await ctx.send("👇 **Previsualización CATHARSIS**\n\n" + "```" + texto_cath + "```") #esta sólo es cuando existe un link de catharsis
        if vars_dict.get("LINK_ETER"):
            await ctx.send("👇 **Previsualización ETERNAL**\n\n" + "```" + texto_eter + "```") #esta sólo es cuando existe un link de eternal
        if vars_dict.get("LINK_LEC"):
            await ctx.send("👇 **Previsualización LECTOR**\n\n" + "```" + texto_lec + "```") #esta sólo es cuando existe un link de lector
#        if vars_dict.get("LINK_COL"):
#            await ctx.send("👇 **Previsualización CAPIBARA**\n\n" + "```" + texto_col + "```") #esta sólo es cuando existe un link de capibara
        if vars_dict.get("LINK_MANGA"):
            await ctx.send("👇 **Previsualización MANGATION**\n\n" + "```" + texto_manga + "```") #esta sólo es cuando existe un link de mangation
        canal_real = vars_dict.get("CHANNEL_OBJ")
        # 8) Anuncio automático en el canal del proyecto
        try:
            if canal_real:
                embed = discord.Embed(
                    title="(◡◕⏖◕)ᑐ🝐 ⠁⭒*.✩.*⭒⠁",
                    description=(
                        f"## 🌸 ¡Este proyecto ha sido actualizado!\nSe anuncia que se han subido los capítulos:\n"
                        f"## **{cap_text}**\n\n"
                        f"Los enlaces de lectura directos se encuentran en los **mensajes fijados del canal**.\n*Muchas gracias a todos los roles que participaron para culminar esta actualización.*"
                    ),
                    color=0xFFB6C1,
                )
                embed.set_footer(text="ଘ(˵╹-╹)━☆⋆ ˚｡⋆୨୧˚ 🌸SAKU_BOT🌸 ˚୨୧⋆｡˚ ⋆")
                await canal_real.send("### ¡Habemus actualización!", embed=embed)
        except Exception as e:
            print("⚠ Error enviando anuncio al canal:", e)
    except asyncio.TimeoutError:
        await ctx.send(
            f"{author.mention} — tiempo excedido. Si quieres intentamos de nuevo con `!update`."
        )
    except Exception as e:
        print("Error en comando !update:", e)
        await ctx.send(f"❌ Ocurrió un error inesperado: {e}")
# Comando !upraw
@bot.command()
@rol_permitido("upraw")
async def upraw(ctx):
    await ctx.send("💬 ¿Cuál es el canal/proyecto?")

    def check(m):
        return m.author == ctx.author and m.channel == ctx.channel

    # 1️⃣ — PEDIR CANAL/PROYECTO
    try:
        msg = await bot.wait_for("message", check=check, timeout=30)
    except asyncio.TimeoutError:
        return await ctx.send("⏳ Se acabó el tiempo, mi amor. El proceso ha sido cancelado 💔")

#    proyecto = msg.content.strip()
    content = msg.content.strip()

    # Si envió una mención de canal como <#123123123123>
    if len(msg.channel_mentions) > 0:
        ch = msg.channel_mentions[0]
        proyecto = f"#{ch.name}"
    else:
        # Si lo escribió a mano (texto normal)
        proyecto = content


    # 2️⃣ — PEDIR LISTA DE CAPÍTULOS
    await ctx.send(
        "📄 **Escribe los capítulos de RAW subidos (separados por espacio)**, Ejemplo: `12 13 14 15 16`"
    )

    try:
        msg2 = await bot.wait_for("message", check=check, timeout=180)
    except asyncio.TimeoutError:
        return await ctx.send("⏳ Se acabó el tiempo, corazón. El proceso ha sido cancelado 🥺")

    # Convertir a lista de capítulos
    caps_text = msg2.content.strip()
    try:
        capitulos = [float(x) for x in caps_text.split()]
    except:
        return await ctx.send("❌ **Formato inválido.** Usa números como `12 13  / 31.1 31.2` 💔")

    if len(capitulos) == 0:
        return await ctx.send("❌ No enviaste capítulos, amor.")

    # Ordenarlos (por si acaso)
    capitulos.sort()

    # 3️⃣ — PREGUNTAR IDIOMA
    await ctx.send(
        "🌐 **¿En qué idioma están estas raws?**\n"
        " ⤷ １ ► Coreano ⁽ ᴷᴿ ⁾\n"
        " ⤷ ２ ► Inglés ⁽ ᴵᴺᴳ ⁾\n"
        " ⤷ ３ ► Bahasa Indonesia ⁽ ᴵᴺᴰᴼ ⁾\n"
        " ⤷ ４ ► Japonés ⁽ ᴶᴬᴾ ⁾\n\n"
        "*Escribe solo el número.*" 
    )

    try:
        msg3 = await bot.wait_for("message", check=check, timeout=120)
    except asyncio.TimeoutError:
        return await ctx.send("⏳ Se acabó el tiempo, vida. El proceso se ha cancelado 💞")

    try:
        idioma = int(msg3.content.strip())
        if idioma not in [1, 2, 3, 4]:
            raise ValueError
    except:
        return await ctx.send("❌ Número inválido. Debe ser 1,2,3 o 4. El proceso se ha cancelado 💔")

    # Mapeo de idioma → columna
    idioma_cols = {
        1: ["1","0","0","0"], # KR
        2: ["0","1","0","0"], # ING
        3: ["0","0","1","0"], # INDO
        4: ["0","0","0","1"], # CHIN
    }

    idioma_values = idioma_cols[idioma]

    # 4 — PREGUNTAR SI VA A SEPARAR ROLES
    await ctx.send(
        "🔒 **¿Vas a separar roles?**\n"
        "`1` para SÍ\n"
        "`0` para NO\n"
    )

    try:
        msg_sep = await bot.wait_for("message", check=check, timeout=10)
    except asyncio.TimeoutError:
        return await ctx.send("⏳ Se acabó el tiempo, mi cielo.")

    separar_roles = msg_sep.content.strip()
    if separar_roles not in ["0", "1"]:
        return await ctx.send("❌ Debes escribir `1` o `0`.")

    trad_apartado = ""
    clean_apartado = ""
    type_apartado = ""

    # SI SEPARA ROLES
    if separar_roles == "1":

        await ctx.send(
            "✏️ **Escribe en orden qué roles deseas separar:**\n"
            "### UN ROL\n"
            "`1 0 0` -- Si quieres reservar sólo TRAD\n"
            "`0 1 0` -- Si quieres reservar sólo CLEAN\n"
            "`0 0 1` -- Si quieres reservar sólo TYPE\n"
            "### DOS ROLES\n"
            "`1 1 0` -- Si quieres reservar TRAD y CLEAN\n"
            "`1 0 1` -- Si quieres reservar TRAD y TYPE\n"
            "`0 1 1` -- Si quieres reservar CLEAN y TYPE\n"
            "No puede ser `0 0 0` ni `1 1 1`.\n"
        )
        while True:
            try:
                msg_roles = await bot.wait_for("message", check=check, timeout=120)
                partes = msg_roles.content.strip().split()

                if len(partes) != 3:
                    raise ValueError

                r_trad, r_clean, r_type = partes

                if r_trad not in ["0","1"] or r_clean not in ["0","1"] or r_type not in ["0","1"]:
                    raise ValueError

                total_bloqueados = int(r_trad) + int(r_clean) + int(r_type)

                if total_bloqueados == 0 or total_bloqueados == 3:
                    await ctx.send(
                        "⚠️ Debes bloquear al menos 1 rol y máximo 2.\n"
                        "No puede ser `0 0 0` ni `1 1 1`.\n"
                        "Intenta nuevamente:"
                    )
                    continue

                break  # todo válido

            except asyncio.TimeoutError:
                await ctx.send("⏳ Se acabó el tiempo para elegir roles. El proceso ha sido cancelado 💔")
                return  # 🔥 IMPORTANTE: salir del comando

            except ValueError:
                await ctx.send("❌ Formato inválido. Escribe algo como: `1 0 0`")

        # Marcar como APARTADO
        trad_apartado = "APARTADO" if r_trad == "1" else ""
        clean_apartado = "APARTADO" if r_clean == "1" else ""
        type_apartado = "APARTADO" if r_type == "1" else ""

        prioridad = "1"  # Automático

        # Construir texto de roles bloqueados
        roles_bloqueados_lista = []

        if r_trad == "1":
            roles_bloqueados_lista.append("TRAD")
        if r_clean == "1":
            roles_bloqueados_lista.append("CLEAN")
        if r_type == "1":
            roles_bloqueados_lista.append("TYPE")

        roles_bloqueados_texto = " | ".join(roles_bloqueados_lista)

    # SI NO SEPARA ROLES
    else:

        await ctx.send(
            "⚠️ **¿Tiene prioridad?**\n"
            "`1` para SÍ\n"
            "`0` para NO\n"
        )

        try:
            msg4 = await bot.wait_for("message", check=check, timeout=120)
        except asyncio.TimeoutError:
            return await ctx.send("⏳ Se acabó el tiempo mi amorcito 😿")

        resp = msg4.content.strip()

        if resp not in ["0", "1"]:
            return await ctx.send("❌ Debes escribir `1` o `0`. El proceso ha sido cancelado 💔")

        prioridad = resp

    # 5 — LEER HOJA PARA SABER EL SIGUIENTE ÍTEM
    hoja = SHEET_NAME3
    existing = sheet.values().get(
        spreadsheetId=SPREADSHEET_ID,
        range=f"{hoja}!A:A"
    ).execute()

    existing_vals = existing.get("values", [])
    next_item = len(existing_vals)  # porque A1 es la cabecera si existe

    # 6 — PREPARAR FILAS A AÑADIR
    nuevas_filas = []

    for idx, cap in enumerate(capitulos):
        item_num = next_item + idx  # secuencial

        fila = [
            str(item_num),      # A — Item
            proyecto,           # B — Proyecto
            format_cap(cap),    # C — Capítulo
            "1",                # D — RAW
            trad_apartado,    # E — TRAD
            clean_apartado,   # F — CLEAN
            type_apartado,    # G — TYPE
            idioma_values[0],   # H — KR
            idioma_values[1],   # I — ING
            idioma_values[2],   # J — INDO
            idioma_values[3],   # K — CHIN
            "", "", "","", "", "",  # L, M, N — Roles / O, P, Q — IDs
            prioridad           # R — PRIORIDAD
        ]

        nuevas_filas.append(fila)

    # 7 — ESCRIBIR EN GOOGLE SHEETS
    try:
        sheet.values().append(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!A:R",
            valueInputOption="RAW",
            insertDataOption="INSERT_ROWS",
            body={"values": nuevas_filas}
        ).execute()
    except Exception as e:
        return await ctx.send(f"❌ Error al escribir en la hoja:\n```\n{e}\n```")

    if proyecto.startswith("#"):
        nombre_canal = proyecto[1:]
        canal_discord = discord.utils.get(ctx.guild.channels, name=nombre_canal)
        if canal_discord:
            proyecto = canal_discord.mention

    # 8 Mensaje bonito final UwU
    mensaje_final = (
        f"✅ **Se han registrado {len(capitulos)} capítulos como RAW para {proyecto}**\n"
    )
    if separar_roles == "1":
        mensaje_final += f"📝 Nota: Roles bloqueados: **{roles_bloqueados_texto}**\n"
    mensaje_final += "Todo quedó guardado en la hoja **ASIGNACIONES** 💖✨"
    await ctx.send(mensaje_final)

# Comando !liquidar
@bot.command()
@rol_permitido("acmin")
async def liquidar(ctx):
    def check(m):
        return m.author == ctx.author and m.channel == ctx.channel
    if len(ctx.message.channel_mentions) > 0:
        ch = ctx.message.channel_mentions[0]
        proyecto = f"#{ch.name}"
    else:
        # También permite escribir el nombre manualmente
        partes = ctx.message.content.split(maxsplit=1)
        if len(partes) < 2:
            return await ctx.send(
                "❌ Debes indicar el canal/proyecto.\n"
                "Ejemplo: `!liquidar #canal-del-proyecto`"
            )
        proyecto = partes[1].strip()
        # Si por alguna razón vienen varios argumentos,
        # nos quedamos con el primero.
        proyecto = proyecto.split()[0]
    hoja = SHEET_NAME3
    try:
        data = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!A:Y"
        ).execute()
    except Exception as e:
        return await ctx.send(
            f"❌ **Error al leer la hoja ASIGNACIONES:**\n"
            f"```text\n{e}\n```"
        )
    rows = data.get("values", [])
    filas_proyecto = []
    for indice, row in enumerate(rows):
        # Saltar cabecera
        if indice == 0:
            continue
        # A:Y = 25 columnas
        row = row + [""] * (25 - len(row))
        proyecto_fila = str(row[1]).strip()
        if proyecto_fila == proyecto:
            filas_proyecto.append(
                (indice + 1, row)
            )
    # Si no existe ninguna fila para ese proyecto
    if not filas_proyecto:
        return await ctx.send(
            "📭 **Este proyecto no tiene capítulos en cola.**"
        )
    liquidaciones = []
    for numero_fila, row in filas_proyecto:
        capitulo = str(row[2]).strip()
        trad = str(row[4]).strip()
        clean = str(row[5]).strip()
        type_ = str(row[6]).strip()
        roles_vacios = []
        if trad == "":
            roles_vacios.append("TRAD")
        if clean == "":
            roles_vacios.append("CLEAN")
        if type_ == "":
            roles_vacios.append("TYPE")
        if roles_vacios:
            liquidaciones.append(
                {
                    "fila": numero_fila,
                    "capitulo": capitulo,
                    "roles": roles_vacios
                }
            )
    if not liquidaciones:
        return await ctx.send(
            "📋 **No hay roles en capítulos pendientes para liquidar "
            "en este proyecto.**\n\n"
            "Todos los roles revisados ya tienen algún estado "
            "o asignación."
        )
    filas_tabla = []
    for numero_fila, row in filas_proyecto:
        capitulo = str(row[2]).strip()
        trad = str(row[4]).strip()
        clean = str(row[5]).strip()
        type_ = str(row[6]).strip()
        # Si tiene cualquier valor, significa que está ocupado.
        # Si está vacío, será liquidado.
        traduccion = "RESERVA" if trad else ""
        limpieza = "RESERVA" if clean else ""
        edicion = "RESERVA" if type_ else ""
        filas_tabla.append(
            f"| {capitulo:^8} | "
            f"{traduccion:^10} | "
            f"{limpieza:^8} | "
            f"{edicion:^7} |"
        )
    encabezado_tabla = (
        "+----------+------------+----------+---------+\n"
        "| CAPÍTULO | TRADUCCIÓN | LIMPIEZA | EDICIÓN |\n"
        "+----------+------------+----------+---------+"
    )
    cierre_tabla = (
        "+----------+------------+----------+---------+"
    )
    LIMITE_TABLA = 1500
    secciones = []
    seccion_actual = []
    for fila in filas_tabla:
        prueba = (
            encabezado_tabla
            + "\n"
            + "\n".join(seccion_actual + [fila])
            + "\n"
            + cierre_tabla
        )
        if len(prueba) > LIMITE_TABLA and seccion_actual:
            secciones.append(seccion_actual)
            seccion_actual = [fila]
        else:
            seccion_actual.append(fila)
    # Agregar la última sección
    if seccion_actual:
        secciones.append(seccion_actual)
    total_secciones = len(secciones)
    admin_marcador = f"@{ctx.author.display_name}"
    for indice_seccion, filas in enumerate(secciones, start=1):
        tabla = (
            encabezado_tabla
            + "\n"
            + "\n".join(filas)
            + "\n"
            + cierre_tabla
        )
        mensaje = (
            f"📄 **Previsualización — "
            f"{indice_seccion}/{total_secciones}**\n"
            f"```text\n{tabla}\n```"
        )
        # Solo agregar información adicional al último mensaje.
        if indice_seccion == total_secciones:
            mensaje += (
                "\n"
                "━━━━━━━━━━━━━━━━━━━━\n"
                "⚠️ Los roles que que ya tienen estado de ASIGNACIÓN/COMPLETADO **NO serán modificados.**\n"
                f"Los roles vacíos se cerrarán a nombre de "
                f"**{admin_marcador}**.\n\n"
                "🟢 `1` → Confirmar liquidación\n"
                "🔴 `0` → Cancelar"
            )
        await ctx.send(mensaje)
    try:
        confirmacion = await bot.wait_for(
            "message",
            check=check,
            timeout=60
        )
    except asyncio.TimeoutError:
        return await ctx.send(
            "⏳ Se acabó el tiempo para confirmar.\n"
            "La liquidación ha sido cancelada y no se realizó "
            "ningún cambio."
        )
    respuesta = confirmacion.content.strip()
    if respuesta == "0":
        return await ctx.send(
            "❌ **Liquidación cancelada.**\n"
            "No se realizó ningún cambio."
        )
    if respuesta != "1":
        return await ctx.send(
            "❌ Respuesta inválida.\n"
            "Debes escribir `1` para confirmar o `0` para cancelar.\n"
            "No se realizó ningún cambio."
        )
    updates = []
    metadatos = {
        "TRAD": ["L", "O", "S", "V", "Y"],
        "CLEAN": ["M", "P", "T", "W", "Y"],
        "TYPE": ["N", "Q", "U", "X", "Y"],
    }
    columna_estado = {
        "TRAD": "E",
        "CLEAN": "F",
        "TYPE": "G",
    }
    for item in liquidaciones:
        fila = item["fila"]
        for rol in item["roles"]:
            # Limpiar metadatos del proceso
            for columna in metadatos[rol]:
                updates.append(
                    {
                        "range": f"{hoja}!{columna}{fila}",
                        "values": [[""]]
                    }
                )
            # Colocar marcador administrativo
            updates.append(
                {
                    "range": (
                        f"{hoja}!"
                        f"{columna_estado[rol]}"
                        f"{fila}"
                    ),
                    "values": [[admin_marcador]]
                }
            )
    try:
        sheet.values().batchUpdate(
            spreadsheetId=SPREADSHEET_ID,
            body={
                "valueInputOption": "RAW",
                "data": updates
            }
        ).execute()
    except Exception as e:
        return await ctx.send(
            f"❌ **Ocurrió un error durante la liquidación.**\n"
            f"```text\n{e}\n```"
        )
    total_labores = sum(
        len(item["roles"])
        for item in liquidaciones
    )
    await ctx.send(
        "💧 **LIQUIDACIÓN COMPLETADA**\n\n"
        f"📚 Capítulos afectados: **{len(liquidaciones)}**\n"
        f"🔒 Roles liquidados: **{total_labores}**\n"
        f"👤 Responsable: **{admin_marcador}**\n\n"
        "✨ *Los roles liquidados quedaron cerrados por manejo de ADMINISTRADOR.*"
    )

# Comando !trad
@bot.command()
@canal_permitido("trad")
async def trad(ctx):
    global last_assign_time
    if not await check_assign_cooldown(ctx):
        return
    if await verificar_bloqueo_largo(ctx):
        return
    async with assign_lock:
        last_assign_time = time.time()

        print(f"[ASSIGN] TRAD solicitado por {ctx.author.id}")
        es_newbie = any(role.id == ROL_NEWBIE for role in ctx.author.roles)
        progreso_actual = 0

        if es_newbie:
            progreso_actual = await contar_caps_usuario(ctx.author.id, "TRAD")

            if progreso_actual >= 5:
                return await ctx.send(
                    f"🚫 <@{ctx.author.id}> ¡Más despacio, velocista!\n"
                    f"Has completado las asignaciones adaptativas.\n"
                    f"👉 Llama a un **QC** o **HARINA** para que revise tu progreso antes de continuar 💖"
                )
        await ctx.send(
            "🌐 *¿Qué idioma vas a trabajar?*\n"
            "> ### ✨ MANHWA | MANHUA ✨\n"
            " ⤷ １ ► Coreano ⁽ ᴷᴿ ⁾\n"
            " ⤷ ２ ► Inglés ⁽ ᴵᴺᴳ ⁾\n"
            " ⤷ ３ ► Bahasa Indonesia ⁽ ᴵᴺᴰᴼ ⁾\n"
            "> ### ✨ MANGA ✨\n"
            " ⤷ ４ ► Inglés ⁽ ᴵᴺᴳ ⁾\n"
            " ⤷ ５ ► Japonés ⁽ ᴶᴬᴾ ⁾\n\n"
            "*Escribe solo el número.*"
        )

        def check(m):
            return m.author == ctx.author and m.channel == ctx.channel        
        try:
            msg = await bot.wait_for("message", check=check, timeout=120)
            idioma = int(msg.content.strip())
            if idioma not in [1,2,3,4,5]:
                raise ValueError
        except:
            return await ctx.send("❌ Número inválido, amor.")
            
        # Validar roles según idioma
        if idioma == 1 and not tiene_rol(ctx, ["tr_kr_"]):
            return await ctx.send("🚫 No tienes el rol **TR-KR**, amor.")

        elif idioma == 2 and not tiene_rol(ctx, ["tr_ing_"]):
            return await ctx.send("🚫 No tienes el rol **TR-ING**, cielito.")

        elif idioma == 3 and not tiene_rol(ctx, ["tr_indo_"]):
            return await ctx.send("🚫 No tienes el rol **TR-INDO**, cosita.")

        elif idioma == 4 and not tiene_rol(ctx, ["tr_ing_manga_"]):
            return await ctx.send("🚫 No tienes el rol **TR-ING-MANGA**, quesito.")

        elif idioma == 5 and not tiene_rol(ctx, ["tr_jap_"]):
            return await ctx.send("🚫 No tienes el rol **TR-JAP**, osito de felpa.")
        
        # Definir columna de idioma
        if idioma == 1:      # Coreano
            idioma_index = 8
        elif idioma == 2:    # Inglés
            idioma_index = 9
        elif idioma == 3:    # Indo
            idioma_index = 10
        elif idioma == 4:    # Inglés pero SOLO manga
            idioma_index = 9
        elif idioma == 5:    # Japonés
            idioma_index = 11
        hoja = SHEET_NAME3
        # Leer hoja
        data = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!A:X"
        ).execute()
        rows = data.get("values", [])
        # Asegurarse de que todas las filas tengan al menos 24 columnas
        for i in range(len(rows)):
            rows[i] += [""] * (24 - len(rows[i]))
        # Buscar fila
        fila_prioritaria = None
        fila_normal = None
        for i in range(1, len(rows)):
            row = rows[i]

            raw = str(row[3]).strip()
            trad_status = str(row[4]).strip()
            idioma_flag = str(row[idioma_index - 1]).strip()
            prioridad = str(row[17]).strip() if len(row) > 17 else "0"
            proyecto_nombre = str(row[1]).lower()

            # Filtro especial para manga en opción 4
            if idioma == 4 and "manga" not in proyecto_nombre:
                continue

            if raw == "1" and trad_status == "" and idioma_flag == "1":
                if prioridad == "1" and fila_prioritaria is None:
                    fila_prioritaria = i
                elif prioridad != "1" and fila_normal is None:
                    fila_normal = i

        fila_index = fila_prioritaria if fila_prioritaria is not None else fila_normal

        if fila_index is None:
            return await ctx.send("(っ˘̩╭╮˘̩)っ  No hay capítulos disponibles según tu especificación, dulzura.")

        proyecto = rows[fila_index][1]
        capitulo = rows[fila_index][2]

        # Mención del canal si empieza con #
        if proyecto.startswith("#"):
            nombre_canal = proyecto[1:]
            canal_discord = discord.utils.get(ctx.guild.channels, name=nombre_canal)
            if canal_discord:
                proyecto = canal_discord.mention

        es_newbie = any(role.id == ROL_NEWBIE for role in ctx.author.roles)
        extra_msg = ""

        if es_newbie:
            progreso = min(progreso_actual + 1, 5)
            mensaje_extra = obtener_mensaje_newbie(progreso)

            extra_msg = (
                f"\n✨ Esta es tu asignación adaptativa (**{progreso}/5**).\n"
                f"{mensaje_extra}\n"
            )
        # Enviar la asignación
        asignacion_msg = await ctx.send(
            f"✏️ <@{ctx.author.id}>, **TRAD** — **Capítulo {capitulo}**.\n"
            f"📁 **Proyecto** — {proyecto}\n"
            f"{extra_msg}\n"
            f"**➳ Antes de empezar ⤵︎**```1. Si no tienes acceso al canal, solicítalo a QC | ADMIN.\n"
            f"2. !sitio — Confirma que el capítulo NO esté publicado. Si ya está en línea, notifícalo.\n"
            f"3. !drive — Verifica que exista la RAW. Si ya tiene TRAD, notifícalo y no reacciones a esta asignación.```**➳ Durante tu proceso ⤵︎**\n"
            f"```4. Revisa las tiras tengan secuencia ({capitulo}_01, {capitulo}_02, etc).\n"
            f"   ⤷ Reporta de inmediato cualquier error de RAW.\n"
            f"5. Usa el programa BREAK COMANDOS 1.2.2.html. Si necesitas ayuda, notifícalo.\n"
            f"   ⤷ Recomendable uso de PC.\n"
            f"6. Desarolla el capítulo asignado, de tener dudas, consulta la guía adjunta al programa.```**➳ Al terminar ⤵︎**\n"
            f"```7. Sube tu traducción a la carpeta correspondiente.\n"
            f"8. Reacciona para marcar la asignación como completada.```"
        )
        await asyncio.sleep(0.1)
        await asignacion_msg.add_reaction("🟡")
        # Marcar como ASIGNADO
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!E{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [["ASIGNADO"]]}
        ).execute()
        timestamp = datetime.utcnow().isoformat()
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!S{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [[timestamp]]}
        ).execute()
        # Guardar usuario solicitante
        usuario_guardado = f"{ctx.author.name} / {ctx.author.id}"
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!L{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [[usuario_guardado]]}
        ).execute()
        # Guardar ID del mensaje en columna O
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!O{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [[str(asignacion_msg.id)]]}
        ).execute()
        # Guardar el canal
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!V{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [[str(ctx.channel.id)]]}
        ).execute()
        # Guardar en memoria temporal
        assignments[asignacion_msg.id] = {
            "fila": fila_index + 1,
            "proceso": "TRAD",
            "hoja": SHEET_NAME3,
            "timestamp": datetime.utcnow().timestamp()
        }

# Comando !clean
@bot.command()
@canal_permitido("clean")
async def clean(ctx):
    global last_assign_time
    if not await check_assign_cooldown(ctx):
        return
    if await verificar_bloqueo_largo(ctx):
        return
    async with assign_lock:
        last_assign_time = time.time()
        print(f"[ASSIGN] CLEAN solicitado por {ctx.author.id}")
        es_newbie = any(role.id == ROL_NEWBIE for role in ctx.author.roles)
        progreso_actual = 0

        if es_newbie:
            progreso_actual = await contar_caps_usuario(ctx.author.id, "CLEAN")

            if progreso_actual >= 5:
                return await ctx.send(
                    f"🚫 <@{ctx.author.id}> ¡Más despacio, velocista!\n"
                    f"Has completado las asignaciones adaptativas.\n"
                    f"👉 Llama a un **QC** O **MANTEQUILLA** para que revise tu progreso antes de continuar 💖"
                )
        await ctx.send(
            "🌐 *¿Qué tipo de proyecto vas a limpiar?*\n"
            "  ⤷ １ ► Manhwa | Manhua\n"
            "  ⤷ ２ ► Manga\n\n"
            "*Escribe solo el número.*"
        )
            
        def check(m):
            return m.author == ctx.author and m.channel == ctx.channel
        try:
            msg = await bot.wait_for("message", check=check, timeout=120)
            tipo = int(msg.content.strip())
            if tipo not in [1,2]:
                raise ValueError
        except:
            return await ctx.send("❌ Número inválido, amor.")

        # Validar roles CLEAN
        if tipo == 1 and not tiene_rol(ctx, ["cl_"]):
            return await ctx.send("🚫 No tienes el rol **CL**, cariño.")

        elif tipo == 2 and not tiene_rol(ctx, ["cl_manga_"]):
            return await ctx.send("🚫 No tienes el rol **CL-MANGA**, meloncito.")
            
        data = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME3}!A:X"
        ).execute()
        rows = data.get("values", [])

        fila_prioritaria = None
        fila_normal = None

        for i in range(1, len(rows)):
            row = rows[i] + [""] * 24

            raw = row[3]          # D
            clean_status = row[5] # F
            prioridad = row[17] if len(row) > 17 else "0"  # R
            proyecto_nombre = str(row[1]).lower()

            # Filtros por tipo
            if tipo == 1 and "manga" in proyecto_nombre:
                continue

            if tipo == 2 and "manga" not in proyecto_nombre:
                continue

            if raw == "1" and clean_status == "":
                if prioridad == "1" and fila_prioritaria is None:
                    fila_prioritaria = i
                elif prioridad != "1" and fila_normal is None:
                    fila_normal = i

        fila_index = fila_prioritaria if fila_prioritaria is not None else fila_normal
        if fila_index is None:
            return await ctx.send("(｡•́︿•̀｡) No hay capítulos disponibles según tu especificación, mi cielito.")
        proyecto = rows[fila_index][1]
        capitulo = rows[fila_index][2]
        # Mención del canal si aplica
        if proyecto.startswith("#"):
            nombre_canal = proyecto[1:]
            canal_discord = discord.utils.get(ctx.guild.channels, name=nombre_canal)
            if canal_discord:
                proyecto = canal_discord.mention
        es_newbie = any(role.id == ROL_NEWBIE for role in ctx.author.roles)
        extra_msg = ""
        if es_newbie:
            progreso = min(progreso_actual + 1, 5)
            mensaje_extra = obtener_mensaje_newbie(progreso)

            extra_msg = (
                f"\n✨ Esta es tu asignación adaptativa (**{progreso}/5**).\n"
                f"{mensaje_extra}\n"
            )
        # Enviar la asignación
        asignacion_msg = await ctx.send(
            f"🧹 <@{ctx.author.id}>, **CLEAN** — **Capítulo {capitulo}**.\n"
            f"📁 **Proyecto** — {proyecto}\n"
            f"{extra_msg}\n"
            f"**➳ Antes de empezar ⤵︎**```1. Si no tienes acceso al canal, solicítalo a QC | ADMIN.\n"
            f"2. !sitio — Confirma que el capítulo NO esté publicado. Si ya está en línea, notifícalo.\n"
            f"3. !drive — Verifica que exista la RAW. Si ya tiene CLEAN, notifícalo y no reacciones a esta asignación.```**➳ Durante tu proceso ⤵︎**\n"
            f"```4. Revisa las tiras tengan secuencia ({capitulo}_01, {capitulo}_02, etc).\n"
            f"   ⤷ Reporta de inmediato cualquier error de RAW.\n"
            f"5. Usa el programa BREAKMARKS para la colocación de marcas. Si necesitas ayuda, notifícalo.\n"
            f"6. Desarolla el capítulo asignado, incluyendo redibujo de ser necesario.```**➳ Al terminar ⤵︎**\n"
            f"```7. Sube las tiras en formato .JPG y máxima calidad (12) a la carpeta correspondiente.\n"
            f"   ⤷ Recuerda usar la opción 'Guardar como...' en Photoshop.\n"
            f"8. Reacciona para marcar la asignación como completada.```"
        )
        await asyncio.sleep(0.1)
        await asignacion_msg.add_reaction("🔵")
        # Marcar como ASIGNADO (F)
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME3}!F{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [["ASIGNADO"]]}
        ).execute()
        # Timestamp (T)
        timestamp = datetime.utcnow().isoformat()
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME3}!T{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [[timestamp]]}
        ).execute()
        # Usuario (M)
        usuario_guardado = f"{ctx.author.name} / {ctx.author.id}"
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME3}!M{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [[usuario_guardado]]}
        ).execute()
        # ID del mensaje (P)
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME3}!P{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [[str(asignacion_msg.id)]]}
        ).execute()
        # Canal de asignación (W)
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME3}!W{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [[str(ctx.channel.id)]]}
        ).execute()
        # Guardar en memoria temporal
        assignments[asignacion_msg.id] = {
            "fila": fila_index + 1,
            "proceso": "CLEAN",
            "hoja": SHEET_NAME3,
            "timestamp": datetime.utcnow().timestamp()
        }


# Comando !type
@bot.command()
@canal_permitido("type")
async def type(ctx):
    global last_assign_time
    if not await check_assign_cooldown(ctx):
        return
    if await verificar_bloqueo_largo(ctx):
        return
    async with assign_lock:
        last_assign_time = time.time()
        print(f"[ASSIGN] TYPE solicitado por {ctx.author.id}")
        es_newbie = any(role.id == ROL_NEWBIE for role in ctx.author.roles)
        progreso_actual = 0

        if es_newbie:
            progreso_actual = await contar_caps_usuario(ctx.author.id, "TYPE")

            if progreso_actual >= 5:
                return await ctx.send(
                    f"🚫 <@{ctx.author.id}> ¡Más despacio, velocista!\n"
                    f"Has completado las asignaciones adaptativas.\n"
                    f"👉 Llama a un **QC** o **AZÚCAR** para que revise tu progreso antes de continuar 💖"
                )
        await ctx.send(
            "🌐 *¿Qué tipo de proyecto vas a editar?*\n"
            "  ⤷ １ ► Manhwa | Manhua\n"
            "  ⤷ ２ ► Manga\n\n"
            "*Escribe solo el número.*"
        )

        def check(m):
            return m.author == ctx.author and m.channel == ctx.channel
        try:
            msg = await bot.wait_for("message", check=check, timeout=120)
            tipo = int(msg.content.strip())
            if tipo not in [1,2]:
                raise ValueError
        except:
            return await ctx.send("❌ Número inválido, amor.")

        if tipo == 1 and not tiene_rol(ctx, ["ed_"]):
            return await ctx.send("🚫 No tienes rol **ED**, cariño.")

        elif tipo == 2 and not tiene_rol(ctx, ["ed_manga_"]):
            return await ctx.send("🚫 No tienes rol **ED-MANGA**, caramelito.")
            
        hoja = SHEET_NAME3
        data = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!A:Y"
        ).execute()
        rows = data.get("values", [])
        fila_prioritaria = None
        fila_normal = None
        def esta_completado(valor):
            return valor.startswith("COMPLETADO")
            
        for i in range(1, len(rows)):
            row = rows[i] + [""] * 24

            raw = row[3]           # D
            trad_status = row[4]   # E
            clean_status = row[5]  # F
            type_status = row[6]   # G
            prioridad = row[17] if len(row) > 17 else "0"
            proyecto_nombre = str(row[1]).lower()

            # Filtro por tipo
            if tipo == 1 and "manga" in proyecto_nombre:
                continue

            if tipo == 2 and "manga" not in proyecto_nombre:
                continue
                
            if raw == "1" and esta_completado(trad_status) and esta_completado(clean_status) and not type_status:
                if prioridad == "1" and fila_prioritaria is None:
                    fila_prioritaria = i
                elif prioridad != "1" and fila_normal is None:
                    fila_normal = i

        fila_index = fila_prioritaria if fila_prioritaria is not None else fila_normal
        if fila_index is None:
            return await ctx.send("o(TヘTo)  No hay capítulos disponibles según tu especificación, terroncito.")
        proyecto = rows[fila_index][1]
        capitulo = rows[fila_index][2]
        # Mención del canal
        if proyecto.startswith("#"):
            nombre_canal = proyecto[1:]
            canal_discord = discord.utils.get(ctx.guild.channels, name=nombre_canal)
            if canal_discord:
                proyecto = canal_discord.mention
        es_newbie = any(role.id == ROL_NEWBIE for role in ctx.author.roles)            
        ROL_TYPE_QC = 1463686138689622250
        tiene_doble_rol = any(role.id == ROL_TYPE_QC for role in ctx.author.roles)


        extra_msg = ""
        if es_newbie and not tiene_doble_rol:
            progreso = min(progreso_actual + 1, 5)
            mensaje_extra = obtener_mensaje_newbie(progreso)

            extra_msg = (
                f"\n✨ Esta es tu asignación adaptativa (**{progreso}/5**).\n"
                f"{mensaje_extra}\n"
            )
        if tiene_doble_rol:
            asignacion_msg = await ctx.send(
                f"🎨|👁️ <@{ctx.author.id}>, **TYPE | QC** — **Capítulo {capitulo}**.\n"
                f"📁 **Proyecto** — {proyecto}\n\n"
                f"**➳ Antes de empezar ⤵︎**```1. Si no tienes acceso al canal, solicítalo.\n"
                f"2. !sitio — Confirma que el capítulo NO esté publicado. Si ya está en línea, notifícalo.\n"
                f"3. !drive — Verifica que existan RAW, TR y CL. Si ya tiene TYPE, sólo desarrolla el QC/WEBP.```**➳ Durante tu proceso ⤵︎**\n"
                f"```4. Revisa las tiras tengan secuencia ({capitulo}_01, {capitulo}_02, etc).\n"
                f"   ⤷ Reporta de inmediato cualquier error de RAW o CLEAN.\n"
                f"5. Desarrolla el capítulo asignado con el paquete de comandos más actual, no olvides colocar la estampa de revisado por QC.\n```**➳ Al terminar ⤵︎**\n"
                f"```6. Usa NANIPOSTING para subir el capítulo.\n"
                f"7. Convierte a WEBP con el programa QC_WEBP+BANNER_V3_9K.exe y sube la carpeta a 'Ready'.\n"
                f"8. Crea el cover y publícalo en:\n"
                f"   ⤷ Hilo correspondiente en #cover.\n"
                f"   ⤷ Carpeta 'Ready' de drive.\n"
                f"9. Reacciona para marcar la asignación como completada.```"
            )
        else:
            # Enviar la asignación
            asignacion_msg = await ctx.send(
                f"🎨 <@{ctx.author.id}>, **TYPE** — **Capítulo {capitulo}**.\n"
                f"📁 **Proyecto** — {proyecto}\n"
                f"{extra_msg}\n"
                f"**➳ Antes de empezar ⤵︎**```1. Si no tienes acceso al canal, solicítalo a QC | ADMIN.\n"
                f"2. !sitio — Confirma que el capítulo NO esté publicado. Si ya está en línea, notifícalo.\n"
                f"3. !drive — Verifica que existan RAW, TR y CL. Si ya tiene TYPE, notifícalo y no reacciones a esta asignación.```**➳ Durante tu proceso ⤵︎**\n"
                f"```4. Revisa las tiras tengan secuencia ({capitulo}_01, {capitulo}_02, etc).\n"
                f"   ⤷ Reporta de inmediato cualquier error de RAW.\n"
                f"5. Desarolla el capítulo asignado con el paquete de comandos más actual.`\n```**➳ Al terminar ⤵︎**\n"
                f"```6. Usa NANIPOSTING para subir el capítulo. Si necesitas ayuda, notifícalo.\n"
                f"7. Crea el cover y publícalo en:\n"
                f"   ⤷ Hilo correspondiente en #cover.\n"
                f"   ⤷ Carpeta 'Ready' de drive.\n"
                f"8. Reacciona para marcar la asignación como completada.```"
            )
        await asyncio.sleep(0.1)
        await asignacion_msg.add_reaction("🟣")
        # Marcar TYPE = ASIGNADO (G)
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!G{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [["ASIGNADO"]]}
        ).execute()
        # Guardar timestamp (U)
        timestamp = datetime.utcnow().isoformat()
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!U{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [[timestamp]]}
        ).execute()
        # Guardar usuario (N)
        usuario_guardado = f"{ctx.author.name} / {ctx.author.id}"
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!N{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [[usuario_guardado]]}
        ).execute()
        # Guardar ID del mensaje (Q)
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!Q{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [[str(asignacion_msg.id)]]}
        ).execute()
        # Guardar canal (X)
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!X{fila_index+1}",
            valueInputOption="RAW",
            body={"values": [[str(ctx.channel.id)]]}
        ).execute()
        # Guardar QC automático si el usuario tiene doble rol
        if tiene_doble_rol:
            nombre_visible = f"@{ctx.author.display_name}"
            sheet.values().update(
                spreadsheetId=SPREADSHEET_ID,
                range=f"{hoja}!Y{fila_index+1}",
                valueInputOption="USER_ENTERED",
                body={"values": [[nombre_visible]]}
            ).execute()
        # Guardar en memoria temporal
        assignments[asignacion_msg.id] = {
            "fila": fila_index + 1,
            "proceso": "TYPE",
            "hoja": SHEET_NAME3,
            "timestamp": datetime.utcnow().timestamp()
        }
        
# Comando !tyclean
@bot.command()
@canal_permitido("tyclean")
async def tyclean(ctx):
    global last_assign_time
    # 1. VALIDACIONES INICIALES
    if not await check_assign_cooldown(ctx):
        return
    if await verificar_bloqueo_largo(ctx):
        return
    async with assign_lock:
        last_assign_time = time.time()
        print(f"[ASSIGN] TYCLEAN solicitado por {ctx.author.id}")
        # 2. CONTROL NEWBIE
        es_newbie = any(
            role.id == ROL_NEWBIE
            for role in ctx.author.roles
        )
        progreso_actual = 0
        if es_newbie:
            progreso_actual = await contar_caps_usuario(
                ctx.author.id,
                "TYCLEAN"
            )
            if progreso_actual >= 5:
                return await ctx.send(
                    f"🚫 <@{ctx.author.id}> ¡Más despacio, velocista!\n"
                    f"Has completado las asignaciones adaptativas.\n"
                    f"👉 Llama a un **QC** o **MANTEQUILLA** "
                    f"para que revise tu progreso antes de continuar 💖"
                )
        # 3. SELECCIÓN DEL TIPO DE PROYECTO
        await ctx.send(
            "🌐 **¿Qué tipo de proyecto vas a trabajar?**\n"
            "  ⤷ １ ► Manhwa | Manhua\n"
            "  ⤷ ２ ► Manga\n\n"
            "*Escribe solo el número.*"
        )
        def check(m):
            return (
                m.author == ctx.author
                and m.channel == ctx.channel
            )
        try:
            respuesta = await bot.wait_for(
                "message",
                check=check,
                timeout=120
            )
            tipo = int(respuesta.content.strip())
            if tipo not in [1, 2]:
                raise ValueError
        except (asyncio.TimeoutError, ValueError):
            return await ctx.send(
                "❌ Número inválido o tiempo agotado, amor."
            )
        # 4. VALIDAR EL ROL CORRESPONDIENTE
        if tipo == 1:
            if not tiene_rol(ctx, ["tc-manhwa"]):
                return await ctx.send(
                    "🚫 No tienes el rol **TC-MANHWA**, cariño."
                )
        elif tipo == 2:
            if not tiene_rol(ctx, ["tc-manga"]):
                return await ctx.send(
                    "🚫 No tienes el rol **TC-MANGA**, meloncito."
                )
        # 4.5 DETECTAR QC Y NEWBIE
        es_newbie = any(role.id == ROL_NEWBIE for role in ctx.author.roles)
        tiene_doble_rol = any(
            role.id == 1463686138689622250
            for role in ctx.author.roles
        )
        # 5. CONSULTAR GOOGLE SHEETS
        try:
            data = sheet.values().get(
                spreadsheetId=SPREADSHEET_ID,
                range=f"{SHEET_NAME3}!A:Y"
            ).execute()
            rows = data.get("values", [])
        except Exception as e:
            print(f"[TYCLEAN] Error consultando Sheets: {e}")
            return await ctx.send(
                "❌ No fue posible consultar las asignaciones."
            )
        if len(rows) <= 1:
            return await ctx.send(
                "(｡•́︿•̀｡) No hay capítulos disponibles "
                "según tu especificación, mi cielito."
            )
        # 6. BUSCAR CAPÍTULOS DISPONIBLES
        fila_prioritaria = None
        fila_normal = None
        for i in range(1, len(rows)):
            row = rows[i] + [""] * max(0, 25 - len(rows[i]))
            proyecto_nombre = str(row[1]).strip()
            capitulo = str(row[2]).strip()
            raw = str(row[3]).strip()          # D
            trad_status = str(row[4]).strip()  # E
            clean_status = str(row[5]).strip() # F
            type_status = str(row[6]).strip()  # G
            prioridad = str(row[17]).strip()   # R
            # CONDICIONES OBLIGATORIAS
            if raw != "1":
                continue
            if not trad_status.startswith("COMPLETADO"):
                continue
            if clean_status != "" or type_status != "":
                continue
            # FILTROS POR TIPO DE PROYECTO
            proyecto_es_manga = "manga" in proyecto_nombre.lower()
            if tipo == 1 and proyecto_es_manga:
                continue
            if tipo == 2 and not proyecto_es_manga:
                continue
            # SELECCIÓN POR PRIORIDAD
            if prioridad == "1" and fila_prioritaria is None:
                fila_prioritaria = i
            elif prioridad != "1" and fila_normal is None:
                fila_normal = i
        # 7. ELEGIR FILA
        fila_index = (
            fila_prioritaria
            if fila_prioritaria is not None
            else fila_normal
        )
        if fila_index is None:
            return await ctx.send(
                "(｡•́︿•̀｡) No hay capítulos disponibles "
                "según tu especificación, mi cielito."
            )
        # Fila real de Google Sheets (comienza en 1).
        fila = fila_index + 1
        proyecto = rows[fila_index][1]
        capitulo = rows[fila_index][2]
        # 8. MENCIÓN DEL CANAL SI APLICA
        if proyecto.startswith("#"):
            nombre_canal = proyecto[1:]
            canal_discord = discord.utils.get(
                ctx.guild.channels,
                name=nombre_canal
            )
            if canal_discord:
                proyecto = canal_discord.mention
        # 9. MENSAJE NEWBIE
        extra_msg = ""
        if es_newbie and not tiene_doble_rol:
            progreso = min(progreso_actual + 1, 5)
            mensaje_extra = obtener_mensaje_newbie(progreso)
            extra_msg = (
                f"\n✨ Esta es tu asignación adaptativa "
                f"(**{progreso}/5**).\n"
                f"{mensaje_extra}\n"
            )

        # 10. MENSAJE DE ASIGNACIÓN
        if tiene_doble_rol:
            mensaje = (
                f"🧹+ 🎨|👁️ <@{ctx.author.id}>, **TYCLEAN | QC** — **Capítulo {capitulo}**.\n"
                f"📁 **Proyecto** — {proyecto}\n"
                f"{extra_msg}\n"
                f"**➳ Antes de empezar ⤵︎**```1. Si no tienes acceso al canal, solicítalo a QC | ADMIN.\n"
                f"2. !sitio — Confirma que el capítulo NO esté publicado. Si ya está en línea, notifícalo.\n"
                f"3. !drive — Verifica que exista la RAW y su traducción correspondiente.\n"
                f"   ⤷ Si ya existe TYPE del capítulo, sólo desarrolla el QC/WEBP.```**➳ Durante tu proceso ⤵︎**\n"
                f"```4. Revisa las tiras tengan secuencia ({capitulo}_01, {capitulo}_02, etc).\n"
                f"   ⤷ Reporta de inmediato cualquier error de RAW.\n"
                f"5. !assist — Llama al asistente de limpieza semi-automática, siga las instrucciones.\n"
                f"6. Una vez terminado, descargue la carpeta de imágenes _PR y crea las tiras editables por capas.\n"
                f"7. Usa el programa BREAKMARKS para la colocación de marcas. Si necesitas ayuda, notifícalo.\n"
                f"8. Una vez terminada la revisión/corrección de limpieza y colocación de marcas, procede con el TYPE.\n"
                f"9. Desarolla el capítulo asignado con el paquete de comandos más actual, no olvides colocar la estampa de revisado por QC.\n```**➳ Al terminar ⤵︎**\n"
                f"```10. Usa NANIPOSTING para subir el capítulo.\n"
                f"11. Convierte a WEBP con el programa QC_WEBP+BANNER_V3_9K.exe y sube la carpeta a 'Ready'.\n"
                f"12. Usa el programa Captura750 y pega la imagen en su hilo correspondiente en #cover usando !cover {capitulo}, revisa que se suba en la carpeta 'Ready' drive.\n"
                f"13. Reacciona para marcar la asignación como completada.```"
        )
        else:
            # Enviar la asignación
            mensaje = (
                f"🧹+ 🎨 <@{ctx.author.id}>, **TYCLEAN** — **Capítulo {capitulo}**.\n"
                f"📁 **Proyecto** — {proyecto}\n"
                f"{extra_msg}\n"
                f"**➳ Antes de empezar ⤵︎**```1. Si no tienes acceso al canal, solicítalo a QC | ADMIN.\n"
                f"2. !sitio — Confirma que el capítulo NO esté publicado. Si ya está en línea, notifícalo.\n"
                f"3. !drive — Verifica que exista la RAW y su traducción correspondiente.\n"
                f"   ⤷ Reporta de inmediato cualquier error de RAW.```**➳ Durante tu proceso ⤵︎**\n"
                f"```4. Revisa las tiras tengan secuencia ({capitulo}_01, {capitulo}_02, etc).\n"
                f"   ⤷ Reporta de inmediato cualquier error de RAW.\n"
                f"5. !assist — Llama al asistente de limpieza semi-automática, siga las instrucciones.\n"
                f"6. Una vez terminado, descargue la carpeta de imágenes _PR y crea las tiras editables por capas.\n"
                f"7. Usa el programa BREAKMARKS para la colocación de marcas. Si necesitas ayuda, notifícalo.\n"
                f"8. Una vez terminada la revisión/corrección de limpieza y colocación de marcas, procede con el TYPE.\n"
                f"9. Desarolla el capítulo asignado con el paquete de comandos más actual.\n```**➳ Al terminar ⤵︎**\n"
                f"```10. Usa NANIPOSTING para subir el capítulo. Si necesitas ayuda, notifícalo.\n"
                f"11. Usa el programa Captura750 y pega la imagen en su hilo correspondiente en #cover usando !cover {capitulo}, revisa que se suba en la carpeta 'Ready' drive.\n"
                f"12. Reacciona para marcar la asignación como completada.```"
            )

        # 11. ENVIAR Y REGISTRAR ASIGNACIÓN
        try:
            msg = await ctx.send(mensaje)
        except Exception as e:
            print(f"[TYCLEAN] Error enviando mensaje: {e}")
            return

        # Timestamp (ISO 8601, igual que CLEAN)
        timestamp = datetime.utcnow().isoformat()
        usuario_guardado = (
            f"{ctx.author.name} / {ctx.author.id}"
        )
        mensaje_id = str(msg.id)
        canal_id = str(ctx.channel.id)

        # Preparar registros de Google Sheets
        datos_registro = [
            {
                "range": f"{SHEET_NAME3}!F{fila}:G{fila}",
                "values": [["ASIGNADO", "ASIGNADO"]]
            },
            {
                "range": f"{SHEET_NAME3}!M{fila}:N{fila}",
                "values": [[usuario_guardado, usuario_guardado]]
            },
            {
                "range": f"{SHEET_NAME3}!P{fila}:Q{fila}",
                "values": [[mensaje_id, mensaje_id]]
            },
            {
                "range": f"{SHEET_NAME3}!T{fila}:U{fila}",
                "values": [[timestamp, timestamp]]
            },
            {
                "range": f"{SHEET_NAME3}!W{fila}:X{fila}",
                "values": [[canal_id, canal_id]]
            }
        ]

        # Guardar QC automático si tiene el rol correspondiente
        if tiene_doble_rol:
            datos_registro.append({
                "range": f"{SHEET_NAME3}!Y{fila}",
                "values": [[f"@{ctx.author.display_name}"]]
            })

        # Registrar todo en Google Sheets
        try:
            sheet.values().batchUpdate(
                spreadsheetId=SPREADSHEET_ID,
                body={
                    "valueInputOption": "RAW",
                    "data": datos_registro
                }
            ).execute()

        except Exception as e:
            print(f"[TYCLEAN] Error registrando en Sheets: {e}")
            await msg.edit(
                content=(
                    "❌ **ERROR DE REGISTRO**\n"
                    "No se pudo guardar esta asignación en Google Sheets. "
                    "Por favor, contacta a QC | ADMIN."
                )
            )
            return
        # 12. REGISTRAR EN MEMORIA
        assignments[msg.id] = {
            "fila": fila,
            "proceso": "TYCLEAN",
            "hoja": SHEET_NAME3,
            "timestamp": time.time()
        }
        # 13. AÑADIR REACCIÓN
        try:
            await msg.add_reaction("🟠")
        except Exception as e:
            print(f"[TYCLEAN] No se pudo añadir la reacción: {e}")
            await msg.edit(
                content=(
                    mensaje
                    + "\n\n⚠️ No se pudo añadir la reacción automáticamente. "
                    "Contacta a QC | ADMIN."
                )
            )
            return
        print(
            f"[ASSIGN] TYCLEAN asignado: "
            f"{proyecto} — Cap. {capitulo} "
            f"(fila {fila}) a {ctx.author.id}"
        )
# Comando !check
@bot.command()
@canal_permitido("check")
async def check(ctx):
    global last_assign_time
    if not await check_assign_cooldown(ctx):
        return

    async with assign_lock:
        last_assign_time = time.time()
        print(f"[ASSIGN] QC solicitado por {ctx.author.id}")
        await ctx.send(
            "🌐 *¿Qué tipo de proyectos vas a revisar?*\n"
            "  ⤷ １ ► Manhwa | Manhua\n"
            "  ⤷ ２ ► Manga\n\n"
            "*Escribe solo el número.*"
        )

        def check_tipo(m):
            return m.author == ctx.author and m.channel == ctx.channel

        try:
            msg_tipo = await bot.wait_for("message", timeout=60.0, check=check_tipo)
            tipo = int(msg_tipo.content.strip())
            if tipo not in [1, 2]:
                raise ValueError
        except:
            return await ctx.send("❌ Número inválido, amor.")
        
        await ctx.send("📚 ¿Cuántos capítulos deseas revisar? (máximo 15)")

        def check_msg(m):
            return m.author == ctx.author and m.channel == ctx.channel

        try:
            msg = await bot.wait_for("message", timeout=30.0, check=check_msg)
            cantidad = int(msg.content)
            if cantidad < 1 or cantidad > 15:
                return await ctx.send("⚠️ Debes elegir un número entre 1 y 15.")
        except:
            return await ctx.send("⏳ Tiempo agotado o número inválido.")

        # Leer hoja de asignaciones
        data = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME3}!A2:Y"  # desde A hasta Y
        ).execute()
        rows = data.get("values", [])

        disponibles = []
        updates = []
        def esta_completado(valor):
            return str(valor).startswith("COMPLETADO")

        # Buscar capítulos disponibles para QC
        for i, row in enumerate(rows):
            row += [""] * 25  # asegurar al menos 25 columnas
            proyecto = row[1]  # columna B
            capitulo = row[2]  # columna C
            proyecto_nombre = str(proyecto).lower()
            # Filtro por tipo (igual que !type)
            if tipo == 1 and "manga" in proyecto_nombre:
                continue

            if tipo == 2 and "manga" not in proyecto_nombre:
                continue
            status_trad = str(row[4]).strip()
            status_clean = str(row[5]).strip()
            status_type = str(row[6]).strip()
            check_col = str(row[24]).strip()

            # Solo tomar capítulos que aún no estén completados y sin CHECKER
            if esta_completado(status_trad) and esta_completado(status_clean) and esta_completado(status_type) and not check_col:
                disponibles.append((i, proyecto, capitulo))
                if len(disponibles) >= cantidad:
                    break

        if not disponibles:
            return await ctx.send("😔 No hay capítulos disponibles para QC en este momento.")

        # Guardar @usuario en columna Y
        fecha_actual = datetime.now().strftime("%m/%d/%Y")
        nombre_visible = f"@{ctx.author.display_name} - {fecha_actual}"
        for fila_index, _, _ in disponibles:
            sheet_row_number = fila_index + 2
            updates.append({
                "range": f"{SHEET_NAME3}!Y{sheet_row_number}",
                "values": [[nombre_visible]]
            })

        sheet.values().batchUpdate(
            spreadsheetId=SPREADSHEET_ID,
            body={
                "valueInputOption": "USER_ENTERED",
                "data": updates
            }
        ).execute()

        # Construir mensaje final con mención de canal si aplica
        mensaje_final = f"👁️ {ctx.author.mention}, tus asignaciones para QC son las siguientes:\n"
        for idx, (_, proyecto, capitulo) in enumerate(disponibles):
            letra = chr(65 + idx)  # 65 = 'A', 66 = 'B', etc.
            if proyecto.startswith("#"):
                nombre_canal = proyecto[1:]
                canal_discord = discord.utils.get(ctx.guild.channels, name=nombre_canal)
                if canal_discord:
                    proyecto = canal_discord.mention
            mensaje_final += f" *{letra}.* **CH. {capitulo}** -- {proyecto}\n"

        mensaje_final += f" > Total de capítulos a revisar: **{len(disponibles)}**"
        mensaje_final += "\n > *Cuando termines, reacciona a esta asignación con un  💖*"
        await ctx.send(mensaje_final)

# Comando !status
@bot.command()
@rol_permitido("status")
async def status(ctx):
    if ctx.guild.id not in GUILD_IDS:
        return await ctx.send("❌ Este comando no está autorizado en este servidor.")
    try:
        rango = f"{SHEET_NAME4}!A2:C"
        resp = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=rango
        ).execute()
        rows = resp.get("values", [])
        if not rows:
            return await ctx.send("❌ No hay datos en la hoja.")
        proyectos = []
        actual = None
        for row in rows:
            col_a = row[0] if len(row) > 0 else ""
            col_b = row[1] if len(row) > 1 else ""
            col_c = row[2] if len(row) > 2 else "N/A"
            # Fila de encabezado de proyecto (#hashtag)
            if col_b.startswith("#"):
                if actual:
                    proyectos.append(actual)
                actual = {
                    "hashtag": col_b,
                    "categoria": col_a,
                    "TYPE": col_c,
                    "CATH": "N/A",
                    "ETER": "N/A",
                    "LEC": "N/A",
                    "COL": "N/A"
                }
                continue
            # Fila de plataforma
            if actual:
                for key in ["CATH", "ETER", "LEC", "COL"]:
                    if key in col_b:
                        actual[key] = col_c
        if actual:
            proyectos.append(actual)

        # — Paginación
        por_embed = 1
        grupos = [proyectos[i:i+por_embed] for i in range(0, len(proyectos), por_embed)]

        for idx, grupo in enumerate(grupos, start=1):
            texto1 = f"\n\n**({idx}/{len(grupos)})**   "  # título simple
            #texto1 = f""  # título simple
            texto2 = f""  # título simple
            for p in grupo:
                slug = p["hashtag"].replace("#", "")
                canal = discord.utils.get(ctx.guild.channels, name=slug)
                canal_mencion = f"<#{canal.id}>" if canal else p["hashtag"]

                texto1 += (
                    f"{canal_mencion} — {p['categoria']}\n"
                )
                texto2 += (
                    f"TYPE - {p['TYPE']:<3} {barra(p['TYPE'])}\n"
                    f"CATH - {p['CATH']:<3} {barra(p['CATH'])}\n"
                    f"ETER - {p['ETER']:<3} {barra(p['ETER'])}\n"
                    f"LEC  - {p['LEC']:<3} {barra(p['LEC'])}\n"
                    f"COL  - {p['COL']:<3} {barra(p['COL'])}\n"
                )

            # enviamos en bloque de código para mantener alineación
            await ctx.send(
                f"{texto1}"
                f"```{texto2}```"
                f"ʚɞ\n\n"
            )

    except Exception as e:
        await ctx.send("❌ Error al generar status.")
        print("❌ Error en !status")
        traceback.print_exc()

# Comando !create
@bot.command()
@commands.has_role(1357527939226533920)  # Rol ADMIN
async def create(ctx):
    try:
        drive_service = build("drive", "v3", credentials=creds)
        parent_folder_id = "1dhw0WVEF6itoevYdZ__YwoTosQgudZwm"

        # Buscar carpetas disponibles
        results = drive_service.files().list(
            q=f"'{parent_folder_id}' in parents and trashed=false",
            fields="files(id,name)"
        ).execute().get("files", [])
        disponibles = [f for f in results if f['name'].startswith("Z")]
        if not disponibles:
            return await ctx.send("❌ No hay carpetas numeradas disponibles.")

        # Elegir la de número más chico
        def extraer_num(nombre):
            try:
                return int(nombre[1:12])
            except:
                return float('inf')
        carpeta_obj = min(disponibles, key=lambda f: extraer_num(f['name']))

        # Renombrar
        new_name = f"#{ctx.channel.name}"
        drive_service.files().update(fileId=carpeta_obj['id'], body={"name": new_name}).execute()

        # Link
        folder_link = f"https://drive.google.com/drive/folders/{carpeta_obj['id']}"

        # Enviar mensaje
        message = await ctx.send(
            f" > ***¡Espacio para proyecto creado!*** 📂\n"
            f" > Para acceder, se te comparte el enlace:\n*{folder_link}*"
        )
        # Fijar el mensaje
        try:
            await message.pin()
        except:
            await ctx.send("⚠️ No pude fijar el mensaje. Verifica permisos del bot.")

    except HttpError as e:
        await ctx.send("❌ Error al conectar con Google Drive.")
        print(f"[ERROR CREATE] {e}")

    except Exception as e:
        await ctx.send("⚠️ Ocurrió un error inesperado al crear la carpeta.")
        print(f"[ERROR CREATE GENERAL] {e}")

# Comando !ficha
@bot.command(name="ficha")
@rol_permitido("ficha")
@commands.has_guild_permissions(manage_channels=True)
async def ficha_cmd(ctx: commands.Context):
    author = ctx.author
    timeout = 250
    try:
        canal_actual = ctx.channel.name.lower()
        await ctx.send(
            "*🔎 Revisando si el canal ya tiene ficha...*"
        )
        rows = get_sheet_rows()
        # VERIFICAR DUPLICADO EN COLUMNA B ----------
        for row in rows:
            if len(row) > 1:
                if row[1].strip().lower() == canal_actual:
                    await ctx.send(
                        "❌ *Este canal ya tiene una ficha registrada. "
                        "Proceso cancelado.*"
                    )
                    return
        # OBTENER SIGUIENTE NÚMERO DE ITEM ----------
        numeros = []
        fila_reutilizable = None
        fila_index_real = None
        for i, row in enumerate(rows):
            fila_real = i + 2
            col_a = (
                row[0].strip()
                if len(row) > 0 and row[0]
                else ""
            )
            col_b = (
                row[1].strip()
                if len(row) > 1 and row[1]
                else ""
            )
            # Guardar números válidos
            if col_a.isdigit():
                numeros.append(int(col_a))
                # Detectar fila reutilizable
                if (
                    col_b == ""
                    and fila_reutilizable is None
                ):
                    fila_reutilizable = int(col_a)
                    fila_index_real = fila_real
        # DECIDIR NÚMERO A USAR ----------
        if fila_reutilizable:
            nuevo_item = fila_reutilizable
            fila_objetivo = fila_index_real
        else:
            nuevo_item = (
                max(numeros) + 1
                if numeros
                else 1
            )
            fila_objetivo = len(rows) + 2
        nuevo_nombre = (
            f"{nuevo_item}-{canal_actual}"
        )
        # ESCRIBIR A:F ----------
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME2}!A{fila_objetivo}:F{fila_objetivo}",
            valueInputOption="USER_ENTERED",
            body={
                "values": [[
                    str(nuevo_item),
                    nuevo_nombre,
                    "",
                    "",
                    "",
                    ""
                ]]
            }
        ).execute()
        # RENOMBRAR CANAL ----------
        try:
            await ctx.channel.edit(
                name=nuevo_nombre
            )
            await ctx.send(
                f"*✅ Canal renombrado automáticamente a* "
                f"**{nuevo_nombre}**"
            )
        except:
            await ctx.send(
                f"⚠️ *No pude renombrar el canal automáticamente.\n"
                f"Se recomienda cambiarlo a {nuevo_nombre}*"
            )
        # PEDIR TÍTULO ----------
        await ctx.send(
            "> Escriba el título del proyecto:"
        )
        msg = await bot.wait_for(
            "message",
            timeout=timeout,
            check=lambda m:
                m.author == author
                and m.channel == ctx.channel
        )
        titulo = msg.content.strip()
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME2}!C{fila_objetivo}",
            valueInputOption="USER_ENTERED",
            body={
                "values": [[titulo]]
            }
        ).execute()
        # SINOPSIS ----------
        await ctx.send(
            "> Escriba la sinopsis del proyecto:"
        )
        msg = await bot.wait_for(
            "message",
            timeout=timeout,
            check=lambda m:
                m.author == author
                and m.channel == ctx.channel
        )
        sinopsis = msg.content.strip()
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME2}!D{fila_objetivo}",
            valueInputOption="USER_ENTERED",
            body={
                "values": [[sinopsis]]
            }
        ).execute()
        # GÉNEROS ----------
        await ctx.send(
            "> Inserte los géneros separados por coma y espacio "
            "*(Ej: Acción, Drama, BL)*:"
        )
        msg = await bot.wait_for(
            "message",
            timeout=timeout,
            check=lambda m:
                m.author == author
                and m.channel == ctx.channel
        )
        generos = msg.content.strip()
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME2}!E{fila_objetivo}",
            valueInputOption="USER_ENTERED",
            body={
                "values": [[generos]]
            }
        ).execute()
        # TIPO ----------
        await ctx.send(
            "> Escribe el número correspondiente al tipo:\n"
            "`1` - Manhwa\n"
            "`2` - Manga\n"
            "`3` - Manhua\n"
            "`4` - Novela\n"
            "`5` - Webtoon"
        )
        msg = await bot.wait_for(
            "message",
            timeout=timeout,
            check=lambda m:
                m.author == author
                and m.channel == ctx.channel
        )
        tipos = {
            "1": "Manhwa",
            "2": "Manga",
            "3": "Manhua",
            "4": "Novela",
            "5": "Webtoon"
        }
        tipo = tipos.get(
            msg.content.strip(),
            "Manhwa"
        )
        sheet.values().update(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME2}!F{fila_objetivo}",
            valueInputOption="USER_ENTERED",
            body={
                "values": [[tipo]]
            }
        ).execute()
        # TELEGRAM — CREAR TOPIC Y GUARDAR LINK EN COLUMNA M ----------
        try:
            link_topic = await crear_topic_telegram(
                nuevo_nombre
            )
            sheet.values().update(
                spreadsheetId=SPREADSHEET_ID,
                range=f"{SHEET_NAME2}!M{fila_objetivo}",
                valueInputOption="USER_ENTERED",
                body={
                    "values": [[link_topic]]
                }
            ).execute()
            print(
                f"✅ Ficha → Link de Telegram guardado "
                f"en M{fila_objetivo}: {link_topic}"
            )
        except Exception as e:
            print(
                f"❌ Ficha → No se pudo crear/guardar "
                f"el topic de Telegram: {e}"
            )
            await ctx.send(
                "⚠️ La ficha se completó, pero no pude crear "
                "el topic de Telegram automáticamente."
            )
        # DRIVE — BUSCAR TYPE Y GUARDAR EN COLUMNA N ----------
        try:
            link_type = await encontrar_drive_type(
                ctx.channel
            )
            if link_type:
                sheet.values().update(
                    spreadsheetId=SPREADSHEET_ID,
                    range=f"{SHEET_NAME2}!N{fila_objetivo}",
                    valueInputOption="USER_ENTERED",
                    body={
                        "values": [[link_type]]
                    }
                ).execute()
                print(
                    f"✅ Ficha → Link de Drive TYPE guardado "
                    f"en N{fila_objetivo}: {link_type}"
                )
            else:
                await ctx.send(
                    "⚠️ La ficha se completó, pero no pude "
                    "encontrar la carpeta **Type/Edición/Typeset** "
                    "en Drive."
                )
        except Exception as e:
            print(
                f"❌ Ficha → No se pudo obtener/guardar "
                f"la carpeta TYPE de Drive: {e}"
            )
            await ctx.send(
                "⚠️ La ficha se completó, pero ocurrió un error "
                "al buscar la carpeta TYPE en Drive."
            )
        # COVER — CREAR MENSAJE + HILO ----------
        try:
            link_cover = await crear_hilo_cover(
                ctx.guild,
                ctx.channel
            )
            print(
                f"✅ Ficha → Hilo de Cover creado: "
                f"{link_cover}"
            )
        except Exception as e:
            print(
                f"❌ Ficha → No se pudo crear "
                f"el hilo de Cover: {e}"
            )
            await ctx.send(
                "⚠️ La ficha se completó, pero no pude "
                "crear el hilo correspondiente en **#cover**."
            )
        # FINAL ----------
        await ctx.send(
            f"*🎉 ¡Ficha completada!*\n"
            f"## El código único del proyecto es: "
            f"**{nuevo_item}**"
        )
    # TIMEOUT ----------
    except asyncio.TimeoutError:
        await ctx.send(
            "*⏰ Tiempo agotado. Proceso cancelado.*"
        )
    # ERROR GENERAL ----------
    except Exception as e:
        print(
            "Error en !ficha:",
            e
        )
        await ctx.send(
            f"*❌ Ocurrió un error inesperado: {e}*"
        )
# Comando !scan
@bot.command()
@rol_permitido("status")
async def scan(ctx):
    await ctx.send("🔍 Escaneando asignaciones activas...")

    hoja = SHEET_NAME3
    try:
        data = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!A:Y"
        ).execute()
    except Exception as e:
        return await ctx.send(f"❌ Error leyendo la hoja:\n{e}")

    rows = data.get("values", [])

    for i in range(len(rows)):
        rows[i] += [""] * (24 - len(rows[i]))

    tabla = []
    largos = {}

    headers = ["COOR", "USER", "ROL", "PROYECTO", "CAP"]

    for i in range(1, len(rows)):
        row = rows[i]

        proyecto = recortar_proyecto(row[1])[:15]
        capitulo = row[2]

        trad = str(row[4]).strip().upper()
        clean = str(row[5]).strip().upper()
        type_ = str(row[6]).strip().upper()

        user_trad = row[11].split("/")[0] if row[11] else ""
        user_clean = row[12].split("/")[0] if row[12] else ""
        user_type = row[13].split("/")[0] if row[13] else ""

        user_trad = user_trad[:10]
        user_clean = user_clean[:10]
        user_type = user_type[:10]

        cap_num = parse_cap(capitulo)
        if cap_num is None:
            continue

        # 🟡 TRAD
        if trad.startswith("ASIGNADO"):
            es_largo = "LARGO" in trad

            if es_largo:
                key = (user_trad, "TRAD", proyecto)

                if key not in largos:
                    largos[key] = {"caps": [], "coors": []}

                largos[key]["caps"].append(cap_num)
                largos[key]["coors"].append(f"{i+1}E")

            else:
                tabla.append([
                    f"{i+1}E",
                    user_trad,
                    "TRAD",
                    proyecto,
                    capitulo
                ])

        # 🔵 CLEAN
        if clean.startswith("ASIGNADO"):
            es_largo = "LARGO" in clean

            if es_largo:
                key = (user_clean, "CLEAN", proyecto)

                if key not in largos:
                    largos[key] = {"caps": [], "coors": []}

                largos[key]["caps"].append(cap_num)
                largos[key]["coors"].append(f"{i+1}F")

            else:
                tabla.append([
                    f"{i+1}F",
                    user_clean,
                    "CLEAN",
                    proyecto,
                    capitulo
                ])

        # 🟣 TYPE
        if type_.startswith("ASIGNADO"):
            es_largo = "LARGO" in type_

            if es_largo:
                key = (user_type, "TYPE", proyecto)

                if key not in largos:
                    largos[key] = {
                        "caps": [],
                        "coors": []
                    }

                largos[key]["caps"].append(cap_num)
                largos[key]["coors"].append(f"{i+1}G")

            else:
                tabla.append([
                    f"{i+1}G",
                    user_type,
                    "TYPE",
                    proyecto,
                    capitulo
                ])

    if not tabla:
        return await ctx.send("✅ No hay asignaciones individuales activas 😌")

    # 🔥 ORDEN: TRAD → CLEAN → TYPE → CAP
    orden_rol = {"TRAD": 0, "CLEAN": 1, "TYPE": 2}
    def safe_float(v):
        try:
            return float(str(v).replace("'", "").strip())
        except:
            return 0
    tabla.sort(key=lambda x: (orden_rol[x[2].replace("**", "")], safe_float(x[4])))

    # calcular ancho columnas
    all_rows = [headers] + tabla
    col_widths = [max(len(str(row[i])) for row in all_rows) for i in range(len(headers))]

    def make_separator():
        return "+" + "+".join("-" * (w + 2) for w in col_widths) + "+"

    def make_row(row):
        return "| " + " | ".join(str(row[i]).ljust(col_widths[i]) for i in range(len(row))) + " |"

    lines = []
    lines.append(make_separator())
    lines.append(make_row(headers))
    lines.append(make_separator())

    for row in tabla:
        lines.append(make_row(row))
        lines.append(make_separator())
    texto = "\n".join(lines)

    chunks = [texto[i:i+1900] for i in range(0, len(texto), 1900)]

    for chunk in chunks:
        await ctx.send(f"```{chunk}```")

    def fmt_cap(c):
        try:
            c = float(c)
            return int(c) if c.is_integer() else c
        except:
            return c

    await ctx.send(f"✨ Total de asignaciones individuales encontrados: **{len(tabla)}**")

# Comando !scanlist
@bot.command()
@rol_permitido("status")
async def scanlist(ctx):
    await ctx.send("📋 Escaneando asignaciones largas...")

    hoja = SHEET_NAME3
    try:
        data = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{hoja}!A:Y"
        ).execute()
    except Exception as e:
        return await ctx.send(f"❌ Error leyendo la hoja:\n{e}")

    rows = data.get("values", [])

    for i in range(len(rows)):
        rows[i] += [""] * (24 - len(rows[i]))

    largos = {}

    for i in range(1, len(rows)):
        row = rows[i]

        proyecto = recortar_proyecto(row[1])[:15]
        capitulo = row[2]

        trad = str(row[4]).strip().upper()
        clean = str(row[5]).strip().upper()
        type_ = str(row[6]).strip().upper()

        user_trad = row[11].split("/")[0] if row[11] else ""
        user_clean = row[12].split("/")[0] if row[12] else ""
        user_type = row[13].split("/")[0] if row[13] else ""

        cap_num = parse_cap(capitulo)
        if cap_num is None:
            continue

        # TRAD
        if trad.startswith("ASIGNADO") and "LARGO" in trad:
            key = (user_trad[:10], "TRAD", proyecto)
            coor = f"{i+1}E"

            largos.setdefault(key, {"caps": [], "coors": []})
            largos[key]["caps"].append(cap_num)
            largos[key]["coors"].append(coor)

        # CLEAN
        if clean.startswith("ASIGNADO") and "LARGO" in clean:
            key = (user_clean[:10], "CLEAN", proyecto)
            coor = f"{i+1}F"

            largos.setdefault(key, {"caps": [], "coors": []})
            largos[key]["caps"].append(cap_num)
            largos[key]["coors"].append(coor)

        # TYPE
        if type_.startswith("ASIGNADO") and "LARGO" in type_:
            key = (user_type[:10], "TYPE", proyecto)
            coor = f"{i+1}G"

            largos.setdefault(key, {"caps": [], "coors": []})
            largos[key]["caps"].append(cap_num)
            largos[key]["coors"].append(coor)

    if not largos:
        return await ctx.send("✅ No hay asignaciones largas activas 😌")

    def fmt_cap(c):
        return int(c) if float(c).is_integer() else c

    # 🧱 Construir tabla
    headers = ["USER", "ROL", "PROYECTO", "RANGO"]

    tabla = []

    for (user, rol, proyecto), data in largos.items():
        caps = sorted(data["caps"])
        caps_fmt = [fmt_cap(c) for c in caps]

        rango = (
            f"{caps_fmt[0]}-{caps_fmt[-1]}"
            if len(caps_fmt) > 1
            else str(caps_fmt[0])
        )

        coors = " - ".join(data["coors"])
        coors_line = coors        

        tabla.append({
            "main": [user, rol, proyecto, rango],
            "coors": coors_line
        })

    # ordenar igual que scan
    orden_rol = {"TRAD": 0, "CLEAN": 1, "TYPE": 2}
    tabla.sort(key=lambda x: (orden_rol[x["main"][1]], x["main"][3]))

    # 📏 formato bonito
    all_rows = [headers] + [item["main"] for item in tabla]
    col_widths = [max(len(str(row[i])) for row in all_rows) for i in range(len(headers))]

    def make_separator():
        return "+" + "+".join("-" * (w + 2) for w in col_widths) + "+"

    def make_row(row):
        return "| " + " | ".join(str(row[i]).ljust(col_widths[i]) for i in range(len(row))) + " |"

    lines = []
    lines.append(make_separator())
    lines.append(make_row(headers))
    lines.append(make_separator())

    for item in tabla:
        main_row = item["main"]
        coors_text = item["coors"]

        # fila principal
        lines.append(make_row(main_row))

        # fila de coords (ocupa toda la tabla)
        total_width = sum(col_widths) + (3 * len(col_widths)) + 1
        coor_line = "| " + coors_text.center(total_width - 4) + " |"

        lines.append(coor_line)
        lines.append(make_separator())

    texto = "\n".join(lines)
    chunks = [texto[i:i+1900] for i in range(0, len(texto), 1900)]

    for chunk in chunks:
        await ctx.send(f"```{chunk}```")

    await ctx.send(f"⚡ Total de asignaciones largas: **{len(tabla)}**")
    
# Comando !editar  
@bot.command()
@rol_permitido("status")
async def editar(ctx, *coordenadas):
    if not coordenadas:
        return await ctx.send("❌ Debes enviar al menos una coordenada. Ej: `!editar 577G 602G`")

    hoja = SHEET_NAME3

    proceso_map = {
        "E": "TRAD",
        "F": "CLEAN",
        "G": "TYPE"
    }

    coords = []
    # 🔍 PARSEO DE COORDENADAS
    for c in coordenadas:
        c = c.upper().strip()

        match = re.match(r"(\d+)([A-Z])", c)
        if not match:
            return await ctx.send(f"❌ Formato inválido: `{c}` (usa ej: 630E)")

        fila = int(match.group(1))
        col = match.group(2)

        if col not in proceso_map:
            return await ctx.send(f"❌ Solo se permite E, F o G: `{c}`")

        coords.append((fila, col, proceso_map[col]))

    proceso = coords[0][2]

    # evitar mezclar procesos
    if any(p != proceso for _, _, p in coords):
        return await ctx.send("❌ No puedes mezclar TRAD / CLEAN / TYPE en el mismo batch.")

    # 📩 MENÚ
    await ctx.send(
        f"⚙️ **Editar asignación correspondiente a ({len(coords)} filas - {proceso})**\n"
        " ⤷ １ ► Completar asignación *(detiene a SAKU_REMINDER)*\n"
        " ⤷ ２ ► Limpiar asignación *(libera la asignación para alguien más la tome)*\n"
        " ⤷ ３ ► Suspender capítulo de la plantilla por MALA RAW\n"
        " ⤷ ４ ► Cerrar asignación como completada de forma manual *(se solicitó con método manual)*\n"
        "Responde con `1`, `2`, `3` o `4`"
    )

    def check(m):
        return m.author == ctx.author and m.channel == ctx.channel

    try:
        msg = await bot.wait_for("message", check=check, timeout=60)
    except asyncio.TimeoutError:
        return await ctx.send("⏳ Tiempo agotado.")

    opcion = msg.content.strip()
    # ✔ COMPLETAR
    if opcion == "1":
        try:
            for fila, col, _ in coords:
                sheet.values().update(
                    spreadsheetId=SPREADSHEET_ID,
                    range=f"{hoja}!{col}{fila}",
                    valueInputOption="RAW",
                    body={"values": [["COMPLETADO"]]}
                ).execute()

            await ctx.send(f"✅ Asignación COMPLETADA correspondiente a *({len(coords)} filas)*")

        except Exception as e:
            await ctx.send(f"❌ Error:\n{e}")
    # 🧹 LIMPIAR
    elif opcion == "2":

        limpiar_map = {
            "TRAD": ["E", "L", "O", "S", "V", "Y"],
            "CLEAN": ["F", "M", "P", "T", "W", "Y"],
            "TYPE": ["G", "N", "Q", "U", "X", "Y"]
        }

        columnas = limpiar_map[proceso]

        try:
            for fila, _, _ in coords:
                for col in columnas:
                    sheet.values().update(
                        spreadsheetId=SPREADSHEET_ID,
                        range=f"{hoja}!{col}{fila}",
                        valueInputOption="RAW",
                        body={"values": [[""]]}
                    ).execute()

            await ctx.send(f"🧹 Asignación LIBERADA correspondiente a *({len(coords)} filas)*")

        except Exception as e:
            await ctx.send(f"❌ Error:\n{e}")
    # ⛔ SUSPENDER
    elif opcion == "3":

        try:
            limpiar_map = {
                "TRAD": ["E", "L", "O", "S", "V", "Y"],
                "CLEAN": ["F", "M", "P", "T", "W", "Y"],
                "TYPE": ["G", "N", "Q", "U", "X", "Y"]
            }

            columnas = limpiar_map[proceso]

            for fila, col, _ in coords:

                # marcar RAW mala
                sheet.values().update(
                    spreadsheetId=SPREADSHEET_ID,
                    range=f"{hoja}!D{fila}",
                    valueInputOption="RAW",
                    body={"values": [["0 - MALA RAW"]]}
                ).execute()

                # limpiar todo
                for c in columnas:
                    sheet.values().update(
                        spreadsheetId=SPREADSHEET_ID,
                        range=f"{hoja}!{c}{fila}",
                        valueInputOption="RAW",
                        body={"values": [[""]]}
                    ).execute()

            await ctx.send(f"⛔ RAW SUSPENDIDA por errores correspondiente a *({len(coords)} filas)*")
            

        except Exception as e:
            await ctx.send(f"❌ Error:\n{e}")
    # 🛠 MANUAL
    elif opcion == "4":

        try:
            for fila, col, _ in coords:
                sheet.values().update(
                    spreadsheetId=SPREADSHEET_ID,
                    range=f"{hoja}!{col}{fila}",
                    valueInputOption="RAW",
                    body={"values": [["COMPLETADO (MANUAL)"]]}
                ).execute()

            await ctx.send(f"🛠 Asignación COMPLETADA MANUALMENTE correspondiente a *({len(coords)} filas)*")

        except Exception as e:
            await ctx.send(f"❌ Error:\n{e}")

    else:
        await ctx.send("❌ Opción inválida.")

# Comando !asset
@bot.command()
@canal_permitido("asset")
async def asset(ctx):
    global last_assign_time
    if not await check_assign_cooldown(ctx):
        return
    if await verificar_bloqueo_largo(ctx):
        return
    async with assign_lock:
        last_assign_time = time.time()
        print(f"[ASSET] solicitado por {ctx.author.id}")
        # 🎯 DETECTAR OPCIONES POR ROL
        opciones = []
        # TRAD
        if tiene_rol(ctx, ["tr_kr_"]):
            opciones.append(("**TR-KR**", "TRAD", 1))
        if tiene_rol(ctx, ["tr_ing_"]):
            opciones.append(("**TR-ING**", "TRAD", 2))
        if tiene_rol(ctx, ["tr_indo_"]):
            opciones.append(("**TR-INDO**", "TRAD", 3))
        if tiene_rol(ctx, ["tr_ing_manga_"]):
            opciones.append(("**TR-ING-MANGA**", "TRAD", 4))
        if tiene_rol(ctx, ["tr_jap_"]):
            opciones.append(("**TR-JAP**", "TRAD", 5))
        # CLEAN
        if tiene_rol(ctx, ["cl_"]):
            opciones.append(("**CL**", "CLEAN", 1))
        if tiene_rol(ctx, ["cl_manga_"]):
            opciones.append(("**CL-MANGA**", "CLEAN", 2))
        # TYPE
        if tiene_rol(ctx, ["ed_"]):
            opciones.append(("**ED**", "TYPE", 1))
        if tiene_rol(ctx, ["ed_manga_"]):
            opciones.append(("**ED-MANGA**", "TYPE", 2))
        # TYCLEAN
        if tiene_rol(ctx, ["tc-manhwa"]):
            opciones.append(("**TC-MANHWA**", "TYCLEAN", 1))
        if tiene_rol(ctx, ["tc-manga"]):
            opciones.append(("**TC-MANGA**", "TYCLEAN", 2))
        if not opciones:
            return await ctx.send(
                "🚫 No tienes roles válidos para asignaciones largas, amor."
            )
        # 📩 MENÚ
        texto = "🌸 **Tus roles disponibles para asignaciones largas:**\n"
        for i, op in enumerate(opciones, start=1):
            texto += f"{i} - {op[0]}\n"
        texto += "\nResponde con el número de la opción:"
        await ctx.send(texto)
        def check(m):
            return m.author == ctx.author and m.channel == ctx.channel
        try:
            msg = await bot.wait_for(
                "message",
                check=check,
                timeout=60
            )
            seleccion = int(msg.content.strip())
            if seleccion < 1 or seleccion > len(opciones):
                raise ValueError
        except:
            return await ctx.send("❌ Opción inválida, cielito.")
        opcion = opciones[seleccion - 1]
        tipo_op, proceso, variante = opcion
        hoja = SHEET_NAME3
        # 📥 LEER SHEET
        try:
            data = sheet.values().get(
                spreadsheetId=SPREADSHEET_ID,
                range=f"{hoja}!A:Y"
            ).execute()
            rows = data.get("values", [])
        except Exception as e:
            print(f"[ASSET] Error leyendo Sheets: {e}")
            return await ctx.send(
                "❌ No fue posible consultar las asignaciones."
            )
        for i in range(len(rows)):
            rows[i] += [""] * max(0, 25 - len(rows[i]))
        # 🔍 FILTRAR POR PROYECTO
        proyectos = {}
        for i in range(1, len(rows)):
            row = rows[i]
            proyecto = row[1]
            capitulo = row[2]
            raw = str(row[3]).strip()
            trad = str(row[4]).strip()
            clean = str(row[5]).strip()
            type_ = str(row[6]).strip()
            proyecto_nombre = str(proyecto).lower()
            cumple = False
            # TRAD
            if proceso == "TRAD":
                idioma_map = {
                    1: 8,
                    2: 9,
                    3: 10,
                    4: 9,
                    5: 11
                }
                idioma_index = idioma_map.get(variante)
                idioma_flag = str(
                    row[idioma_index - 1]
                ).strip()
                if variante == 4 and "manga" not in proyecto_nombre:
                    continue
                if raw == "1" and trad == "" and idioma_flag == "1":
                    cumple = True
            # CLEAN
            elif proceso == "CLEAN":
                if variante == 1 and "manga" in proyecto_nombre:
                    continue
                if variante == 2 and "manga" not in proyecto_nombre:
                    continue
                if raw == "1" and clean == "":
                    cumple = True
            # TYPE
            elif proceso == "TYPE":
                def completo(v):
                    return str(v).startswith("COMPLETADO")
                if variante == 1 and "manga" in proyecto_nombre:
                    continue
                if variante == 2 and "manga" not in proyecto_nombre:
                    continue
                if (
                    raw == "1"
                    and completo(trad)
                    and completo(clean)
                    and not type_
                ):
                    cumple = True
            # TYCLEAN
            elif proceso == "TYCLEAN":
                if variante == 1 and "manga" in proyecto_nombre:
                    continue
                if variante == 2 and "manga" not in proyecto_nombre:
                    continue
                if (
                    raw == "1"
                    and trad.startswith("COMPLETADO")
                    and clean == ""
                    and type_ == ""
                ):
                    cumple = True
            # AGRUPAR CAPÍTULOS
            if cumple:
                if proyecto not in proyectos:
                    proyectos[proyecto] = []
                proyectos[proyecto].append((i, row))
        # 🎯 BUSCAR PROYECTO CON 5+
        proyecto_valido = None
        for nombre, caps in proyectos.items():
            if len(caps) >= 5:
                proyecto_valido = nombre
                break
        if not proyecto_valido:
            return await ctx.send(
                "😔 No hay proyectos con al menos "
                "5 capítulos disponibles, amor."
            )
        seleccion_caps = proyectos[proyecto_valido][:5]
        # 🔗 CONVERTIR A MENCIÓN SI ES CANAL
        proyecto_mostrar = proyecto_valido
        if proyecto_valido.startswith("#"):
            nombre_canal = proyecto_valido[1:]
            canal_discord = discord.utils.get(
                ctx.guild.channels,
                name=nombre_canal
            )
            if canal_discord:
                proyecto_mostrar = canal_discord.mention
        # 🧾 MENSAJE FINAL
        mensaje = (
            f"📦 <@{ctx.author.id}>, tu **asignación larga** "
            f"({tipo_op}) es:\n"
        )
        for idx, (_, row) in enumerate(seleccion_caps):
            letra = chr(65 + idx)
            cap = row[2]
            mensaje += (
                f" *{letra}.* **CH. {cap}** -- {proyecto_mostrar}\n"
            )
        mensaje += (
            f" > ⏳ Tienes **4 días** para completar esta asignación."
        )
        await ctx.send(mensaje)
        # 📝 ESCRIBIR EN SHEET
        batch_id = str(ctx.author.id)
        valor = f"ASIGNADO LARGO | {batch_id}"
        usuario_guardado = (
            f"{ctx.author.name} / {ctx.author.id}"
        )
        # Columnas por proceso
        col_map = {
            "TRAD": ("E", "L"),
            "CLEAN": ("F", "M"),
            "TYPE": ("G", "N"),
        }
        if proceso == "TYCLEAN":
            # TYCLEAN ocupa ambas columnas.
            for fila_index, row in seleccion_caps:
                fila_real = fila_index + 1
                sheet.values().update(
                    spreadsheetId=SPREADSHEET_ID,
                    range=f"{hoja}!F{fila_real}:G{fila_real}",
                    valueInputOption="RAW",
                    body={
                        "values": [[valor, valor]]
                    }
                ).execute()
                sheet.values().update(
                    spreadsheetId=SPREADSHEET_ID,
                    range=f"{hoja}!M{fila_real}:N{fila_real}",
                    valueInputOption="RAW",
                    body={
                        "values": [
                            [usuario_guardado, usuario_guardado]
                        ]
                    }
                ).execute()
        else:
            col_estado, col_user = col_map[proceso]
            for fila_index, row in seleccion_caps:
                fila_real = fila_index + 1
                # Estado
                sheet.values().update(
                    spreadsheetId=SPREADSHEET_ID,
                    range=f"{hoja}!{col_estado}{fila_real}",
                    valueInputOption="RAW",
                    body={
                        "values": [[valor]]
                    }
                ).execute()
                # Usuario
                sheet.values().update(
                    spreadsheetId=SPREADSHEET_ID,
                    range=f"{hoja}!{col_user}{fila_real}",
                    valueInputOption="RAW",
                    body={
                        "values": [[usuario_guardado]]
                    }
                ).execute()
        print(
            f"[ASSET] {proceso} ({tipo_op}) asignado a "
            f"{ctx.author.id}: {proyecto_valido} "
            f"({len(seleccion_caps)} capítulos)."
        )

# Comando !calendar    
@bot.command(name="calendar")
async def calendar_cmd(ctx):

    await revisar_calendario()
    await ctx.send("### 🌸 Revisión de calendario completada.")

async def revisar_calendario():

    try:
        result = sheet.values().get(
            spreadsheetId=SPREADSHEET_ID,
            range=f"{SHEET_NAME2}!B:H"
        ).execute()

        rows = result.get("values", [])

    except Exception as e:
        print(f"❌ Error leyendo calendario: {e}")
        return

    canal_alertas = bot.get_channel(1504718483148116039)

    if not canal_alertas:
        print("❌ No se encontró el canal de alertas.")
        return

    hoy = datetime.now().date()

    print("📅 Revisando calendario de RAWs...")

    mensajes = []

    for idx, row in enumerate(rows, start=1):

        try:
            row += [""] * 10

            nombre_proyecto = row[0].strip()
            fecha_base_str = row[5].strip()
            ciclo_str = row[6].strip()

            if not nombre_proyecto or not fecha_base_str or not ciclo_str:
                continue

            fecha_base = datetime.strptime(
                fecha_base_str,
                "%d/%m/%Y"
            ).date()

            ciclo_m = int(ciclo_str)
            ciclo = int(ciclo_str)
            
            dias_pasados = (hoy - fecha_base).days

            if dias_pasados < 0:
                continue

            if dias_pasados % ciclo == 0:

                canal_proyecto = discord.utils.get(
                    bot.get_all_channels(),
                    name=nombre_proyecto.replace("#", "").lower()
                )

                if canal_proyecto:
                    nombre = canal_proyecto.mention
                else:
                    nombre = f"#{nombre_proyecto}"

                mensajes.append(
                    f"📢 ¡El proyecto {nombre} ha sido actualizado en su RAW original!\n"
                    f"> 🗓️ *Actualiza cada {ciclo_m} días.*\n"
                    "━━━━━━━━━━━━━━━━━"
                )

        except Exception as e:
            print(f"❌ Error en fila {idx}: {e}")

    # 🔥 ENVIAR TODO JUNTO
    if mensajes:

        final_msg = (
            "# **¡Actualización de RAWS!**\n\n"
            + "\n".join(mensajes)
        )

        await canal_alertas.send(final_msg)

# Comando !assist
@bot.command(name="assist")
async def assist(
    ctx,
    rol: str = None,
    canal: discord.TextChannel = None,
    capitulo: str = None,
    idioma: str = None
):
    # 1. RESTRICCIÓN DE CANAL
    if ctx.channel.id != NANI_ASSIST_CHANNEL_ID:
        return
    # 2. SIN ARGUMENTOS: MOSTRAR ASIGNACIONES
    argumentos = [canal, rol, capitulo, idioma]
    if all(arg is None for arg in argumentos):
        await ctx.send("🔍 *Consultando tus asignaciones...*")
        try:
            asignaciones = obtener_asignaciones_personales(
                ctx.author.id
            )
        except Exception as e:
            return await ctx.send(
                f"❌ Error consultando tus asignaciones:\n"
                f"```{str(e)[:1500]}```"
            )
        # OMITIR ASIGNACIONES TYPE
        asignaciones = [
            item for item in asignaciones
            if item.get("rol") != "TYPE"
        ]
        if not asignaciones:
            return await ctx.send(
                "🌸 No tienes asignaciones válidas para asistencia actualmente."
            )
        orden_roles = {
            "TRAD": 0,
            "CLEAN": 1,
            "TYPE": 2
        }
        asignaciones.sort(
            key=lambda x: (
                orden_roles[x["rol"]],
                x["cap_num"],
                x["proyecto"]
            )
        )
        datos = []
        for item in asignaciones:
            datos.append([
                item["rol"],
                item["proyecto"],
                formato_capitulo(item["capitulo"]),
                item["idioma"]
            ])
        tabla = construir_tabla(
            ["ROL", "PROYECTO", "CAP", "IDIOMA"],
            datos
        )
        await ctx.send("📌 **ASIGNACIONES VÁLIDAS PARA ASISTENCIA**")
        await enviar_tabla(ctx, tabla)
        await ctx.send(
            f"## *Formato de solicitud:*\n"
            f"!assist **`ROL`  `#proyecto`  `Capítulo`  `Idioma`**"
        )
        return
    # 3. VALIDAR ARGUMENTOS DEL COMANDO
    if rol is None or canal is None or capitulo is None:
        return await ctx.send(
            "❌ **Faltan argumentos.**\n\n"
            "**TRAD:**\n"
            "`!assist TRAD #proyecto 13 ING`\n\n"
            "**CLEAN:**\n"
            "`!assist CLEAN #proyecto 15`"
        )
    rol = rol.strip().upper()
    # 4. CREAR MENSAJE DE ESTADO
    mensaje_estado = await ctx.send(
        "🔍 *Validando solicitud...*"
    )
    # 5. PASO 1 — VALIDAR ASIGNACIÓN
    await mensaje_estado.edit(
        content="🔐 *Comprobando asignaciones...*"
    )
    try:
        validacion = validar_asignacion_assist(
            discord_id=ctx.author.id,
            canal=canal,
            rol=rol,
            capitulo=capitulo,
            idioma=idioma
        )
    except Exception as e:
        print(
            f"❌ ASSIST → **Error validando asignación:** {e}"
        )
        return await mensaje_estado.edit(
            content="❌ **Error al consultar las asignaciones.**"
        )
    if not validacion["ok"]:
        print(
            f"⛔ ASSIST → **Solicitud rechazada:** "
            f"```{validacion['motivo']}```"
        )
        return await mensaje_estado.edit(
            content=(
                "⛔ **Solicitud rechazada.**\n"
                f"```{validacion['motivo']}```"
            )
        )
    # 6. PASO 2 — VALIDAR GOOGLE DRIVE
    await mensaje_estado.edit(
        content="☁️ *Comprobando documentación en Google Drive...*"
    )
    resultado_drive = await encontrar_drive_raw(
        canal,
        validacion["capitulo"],
        rol=rol
    )
    if not resultado_drive["ok"]:
        print(
            f"⛔ ASSIST → **Error de Drive:** "
            f"```{resultado_drive['motivo']}```"
        )
        return await mensaje_estado.edit(
            content=(
                "⛔ **No se pudo validar la documentación.**\n"
                f"```{resultado_drive['motivo']}```"
            )
        )
    # 7. VALIDACIONES COMPLETADAS
    print(
        f"✨ ASSIST → VALIDACIONES COMPLETADAS\n"
        f"   Usuario: {ctx.author.id}\n"
        f"   Proyecto: {validacion['proyecto']}\n"
        f"   Rol: {rol}\n"
        f"   Capítulo: {validacion['capitulo']}\n"
        f"   Idioma: {validacion['idioma'] or 'N/A'}\n"
        f"   RAW: {resultado_drive['raw_nombre']}\n"
        f"   Carpeta: {resultado_drive['capitulo_nombre']}\n"
        f"   Archivos: {resultado_drive['total_archivos']}\n"
        f"   CLEAN: {resultado_drive['clean_nombre'] or 'N/A'}\n"
        f"   CLEAN ID: {resultado_drive['clean_id'] or 'N/A'}"
    )
    # --------------------------------------------------
    # 8. PREPARAR DESCARGA
    # --------------------------------------------------

    base_assist = (
        Path(__file__).resolve().parent
        / "NANI_ASSIST"
        / "working"
    )

    proyecto_carpeta = normalizar_nombre_drive(
        validacion["proyecto"]
    )

    capitulo_carpeta = formato_capitulo(
        validacion["capitulo"]
    )

    destino = (
        base_assist
        / rol
        / proyecto_carpeta
        / capitulo_carpeta
    )

    # Evitar sobrescribir una descarga anterior
    if destino.exists():
        return await mensaje_estado.edit(
            content=(
                "⛔ **La carpeta de trabajo ya existe.**\n"
                f"```{destino}```\n"
                "Si desea reanudar un proceso que ha quedado incompleto, pida a un ADMINISTRADOR limpieza de archivos temporales con **!borrar**."
            )
        )
    # 8.5. CONTROLAR EJECUCIONES SIMULTÁNEAS
    if ASSIST_PROCESS_LOCK.locked():
        return await mensaje_estado.edit(
            content=(
                "⛔ **Ya hay una solicitud en proceso.**\n"
                "Espera a que termine antes de iniciar otra."
            )
        )

    await ASSIST_PROCESS_LOCK.acquire()
    try:
        async with bloqueo_temporal_assist(ctx.channel):
            # Inicio del tiempo total del proceso
            inicio_proceso = time.perf_counter()
        
            # 9. DESCARGAR RAW
            await mensaje_estado.edit(
                content=(
                    "☁️ *Descargando imágenes desde Google Drive...*\n"
                )
            )
            try:
                resultado_descarga = await asyncio.to_thread(
                    ejecutar_descarga_assist,
                    resultado_drive,
                    destino
                )
            except Exception as e:
                print(
                    f"❌ ASSIST → **Error descargando RAW:** {e}"
                )
                return await mensaje_estado.edit(
                    content=(
                        "❌ **Ocurrió un error durante la descarga.**\n"
                        f"```{str(e)[:1200]}```"
                    )
                )
            if not resultado_descarga["ok"]:
                return await mensaje_estado.edit(
                    content=(
                        "⛔ **La descarga no pudo completarse.**\n"
                        f"Archivos descargados: "
                        f"`{resultado_descarga['total_archivos']}`\n"
                        f"Tamaño: `{resultado_descarga['total_mb']} MB`\n"
                        f"```{str(resultado_descarga['errores'])[:1200]}```"
                    )
                )
            # 10. CREAR REQUEST.JSON
            try:
                crear_request_assist(
                    rol=rol,
                    capitulo=validacion["capitulo"],
                    idioma=validacion["idioma"],
                    carpeta_destino=destino
                )
                if rol == "CLEAN":
                    crear_drive_upload(
                        rol=rol,
                        capitulo=validacion["capitulo"],
                        resultado_drive=resultado_drive,
                        carpeta_destino=destino
                    )
            except Exception as e:
                print(
                    f"❌ ASSIST → **Error creando request.json:** {e}"
                )
                return await mensaje_estado.edit(
                    content=(
                        "⚠️ **Las imágenes se descargaron, "
                        "pero no fue posible manejar la solicitud.**\n"
                        f"```{str(e)[:1200]}```"
                    )
                )
            # 11. DESCARGA RAW COMPLETADA
            print(
                f"✨ ASSIST → DESCARGA RAW COMPLETADA\n"
                f"   Proyecto: {validacion['proyecto']}\n"
                f"   Rol: {rol}\n"
                f"   Capítulo: {capitulo_carpeta}\n"
                f"   Archivos: {resultado_descarga['total_archivos']}\n"
                f"   Tamaño: {resultado_descarga['total_mb']} MB\n"
                f"   Tiempo: {resultado_descarga['duracion_segundos']} s\n"
                f"   Destino: {destino}"
            )
            # 12. PROCESAMIENTO AUTOMÁTICO CLEAN
            if rol == "CLEAN":
                # 12.1 EJECUTAR KAGGLE
                # Archivo temporal único para esta ejecución.
                archivo_estado = (
                    Path("/tmp") /
                    f"saku_clean_status_{ctx.message.id}.txt"
                )
                archivo_estado.unlink(missing_ok=True)
                prefijo_estado = (
                    "🧹 *¡Descarga RAW completada!*\n"
                    "🚀 ***Iniciando procesamiento de limpieza...***\n"
                )
                sufijo_estado = (
                    "__### -+-+- 🔒 S I S T E M A  B L O Q U E A D O 🔒 +-+-__"
                )
                await mensaje_estado.edit(
                    content=(
                        f"{prefijo_estado}"
                        "◉ **Estado:** *Preparando servidor...*\n"
                        f"{sufijo_estado}"
                    )
                )
                # Iniciar monitor de estado de Kaggle.
                monitor_estado = asyncio.create_task(
                    monitorear_estado_kaggle(
                        mensaje_estado,
                        archivo_estado,
                        prefijo_estado,
                        sufijo_estado,
                        descripcion_running="*Limpiando imágenes...*",
                        etiqueta_log="CLEAN"
                    )
                )
                try:
                    carpeta_resultados = await asyncio.to_thread(
                        ejecutar_kaggle_clean_assist,
                        destino,
                        archivo_estado
                    )
                except Exception as e:
                    print(
                        "❌ ASSIST → ERROR EN PROCESAMIENTO EN SERVIDOR:\n"
                        f"{traceback.format_exc()}"
                    )
                    return await mensaje_estado.edit(
                        content=(
                            "⚠️ *Las imágenes RAW se descargaron, "
                            "pero el proceso de limpieza no pudo completarse.*\n"
                            "❌ **Error de procesamiento:**\n"
                            f"```{str(e)[:1200]}```"
                        )
                    )
                finally:
                    # Detener el monitor cuando termine Kaggle.
                    monitor_estado.cancel()
                    try:
                        await monitor_estado
                    except asyncio.CancelledError:
                        pass
                    # Eliminar el archivo temporal.
                    archivo_estado.unlink(missing_ok=True)          
                # 12.2 SUBIR RESULTADOS A GOOGLE DRIVE
                await mensaje_estado.edit(
                    content=(
                        "✅ ***¡Proceso completado!***\n"
                        "☁️ *Subiendo resultados a Google Drive...*\n"
                        f"__### -+-+- 🔒 S I S T E M A  B L O Q U E A D O 🔒 +-+-__"
                    )
                )
                try:
                    resultado_subida = await asyncio.to_thread(
                        subir_resultados_clean_drive,
                        destino,
                        carpeta_resultados
                    )
                except Exception as e:
                    print(
                        "❌ ASSIST → **ERROR EN SUBIDA CLEAN:**\n"
                        f"{traceback.format_exc()}"
                    )
                    return await mensaje_estado.edit(
                        content=(
                            "⚠️ **NANI_CLEAN terminó correctamente, "
                            "pero no se pudieron subir los resultados a DRIVE.**\n"
                            "❌ **Error de subida:**\n"
                            f"```{str(e)[:1200]}```"
                        )
                    )
                # 12.2.1 LIMPIAR OUTPUT TRAS SUBIDA VERIFICADA
                if resultado_subida.get("ok") is True:
                    try:
                        resultado_limpieza = await asyncio.to_thread(
                            limpiar_output_clean_assist
                        )

                        if not resultado_limpieza["ok"]:
                            print(
                                "⚠️ ASSIST → La subida fue correcta, "
                                "pero quedaron carpetas sin eliminar."
                            )

                    except Exception:
                        print(
                            "⚠️ ASSIST → Error limpiando CLEAN/output:\n"
                            f"{traceback.format_exc()}"
                        )
                else:
                    print(
                        "⚠️ ASSIST → No se confirmó la subida. "
                        "Se conserva CLEAN/output."
                    )
                # 12.3 CLEAN COMPLETADO
                duracion_minutos = (
                    time.perf_counter() - inicio_proceso
                ) / 60
                enlace_drive = (
                    "https://drive.google.com/drive/folders/"
                    f"{resultado_subida['folder_id']}"
                )
                print(
                    f"🌸 ASSIST → CLEAN COMPLETADO\n"
                    f"   Proyecto: {validacion['proyecto']}\n"
                    f"   Capítulo: {capitulo_carpeta}\n"
                    f"   Carpeta Drive: {resultado_subida['folder_name']}\n"
                    f"   Archivos: {resultado_subida['total_archivos']}\n"
                    f"   ID: {resultado_subida['folder_id']}\n"
                    f"   Tiempo total: {duracion_minutos:.2f} minutos"
                )
                # Eliminar el mensaje temporal de estado
                await mensaje_estado.delete()
                # Mensaje 1: mencionar al usuario
                await ctx.send(
                    f"<@{ctx.author.id}> ⤵︎"
                )
                # Mensaje 2: resultado y enlace de Drive
                await ctx.send(
                    f"## *¡PROCESO CLEAN COMPLETADO!*\n"
                    f"⏱️ Realizado en **{duracion_minutos:.2f} minutos**\n"
                    f"**[CAPÍTULO PROCESADO - "
                    f"{resultado_subida['folder_name']}]"
                    f"({enlace_drive})**\n"
                    f"Descargue la carpeta para corregir manualmente.\n"
                    f"__### -+-+- 🔓 S I S T E M A  L I B E R A D O 🔓 +-+-__"
                )
                return
            # 13. PROCESAMIENTO AUTOMÁTICO TRAD
            if rol == "TRAD":
                # 13.1 INICIAR KAGGLE
                # Archivo temporal único para esta ejecución.
                archivo_estado = (
                    Path("/tmp") /
                    f"saku_trad_status_{ctx.message.id}.txt"
                )
                archivo_estado.unlink(missing_ok=True)
                prefijo_estado = (
                    "✅ *¡Descarga RAW completada!*\n"
                    "🌐 ***Iniciando reconocimiento de texto...***\n"
                )
                sufijo_estado = (
                    "__### -+-+- 🔒 S I S T E M A  B L O Q U E A D O 🔒 +-+-__"
                )
                await mensaje_estado.edit(
                    content=(
                        f"{prefijo_estado}"
                        "◉ **Estado:** *Preparando servidor...*\n"
                        f"{sufijo_estado}"
                    )
                )
                # Iniciar monitor de estado de Kaggle.
                monitor_estado = asyncio.create_task(
                    monitorear_estado_kaggle(
                        mensaje_estado,
                        archivo_estado,
                        prefijo_estado,
                        sufijo_estado,
                        descripcion_running="*Procesando...*",
                        etiqueta_log="TRAD"
                    )
                )
                try:
                    archivo_txt = await asyncio.to_thread(
                        ejecutar_kaggle_trad_assist,
                        destino,                
                        validacion["idioma"],
                        archivo_estado
                    )
                except Exception as e:
                    print(
                        "❌ ASSIST → ERROR EN PROCESAMIENTO TRAD:\n"
                        f"{traceback.format_exc()}"
                    )
                    return await mensaje_estado.edit(
                        content=(
                            "⚠️ **Las imágenes RAW se descargaron, "
                            "pero el reconocimiento de texto no pudo completarse.**\n"
                            "❌ **Error de procesamiento:**\n"
                            f"```{str(e)[:1200]}```"
                        )
                    )
                finally:
                    # Detener el monitor cuando termine Kaggle.
                    monitor_estado.cancel()
                    try:
                        await monitor_estado
                    except asyncio.CancelledError:
                        pass
                    # Eliminar el archivo temporal.
                    archivo_estado.unlink(missing_ok=True)
                # 13.2 CALCULAR TIEMPO TOTAL
                duracion_minutos = (
                    time.perf_counter() - inicio_proceso
                ) / 60

                print(
                    f"🌸 ASSIST → TRAD COMPLETADO\n"
                    f"   Proyecto: {validacion['proyecto']}\n"
                    f"   Capítulo: {capitulo_carpeta}\n"
                    f"   Idioma: {validacion['idioma']}\n"
                    f"   TXT: {archivo_txt}\n"
                    f"   Tiempo total: {duracion_minutos:.2f} minutos"
                )

                # 13.3 ELIMINAR MENSAJE TEMPORAL
                await mensaje_estado.delete()

                # 13.4 ENTREGAR TXT COMO ADJUNTO
                await ctx.send(
                    content=(
                        f"<@{ctx.author.id}> ⤵︎\n"
                        f"## *¡PROCESO OCR COMPLETADO!*\n"
                        f"⏱️ Realizado en **{duracion_minutos:.2f} minutos**\n"
                        f"```El reconocimiento no es perfecto. Este archivo es un apoyo adicional y puede contener errores; proceda con cuidado.```\n"
                        f"__### -+-+- 🔓 S I S T E M A  L I B E R A D O 🔓 +-+-__"
                    ),
                    file=discord.File(
                        archivo_txt,
                        filename=Path(archivo_txt).name
                    )
                )

                return

    finally:
        ASSIST_PROCESS_LOCK.release()


# Comando !Rush
@bot.command(name="rush")
@rol_permitido("acmin")
async def rush(ctx, *argumentos):
    # 1. RESTRICCIÓN DE CANAL
    if ctx.channel.id != SAKU_RUSH_CHANNEL_ID:
        return

    # 2. VALIDAR ARGUMENTOS
    if len(argumentos) == 1:
        operacion = "CLEAN"
        idioma = None
        enlace = argumentos[0]

    elif len(argumentos) == 2:
        operacion = "OCR"
        idioma = argumentos[0].strip().upper()
        enlace = argumentos[1]

        idiomas_validos = {
            "ING", "INDO", "CHIN", "KR", "RU"
        }

        if idioma not in idiomas_validos:
            return await ctx.send(
                "❌ **Idioma no válido.**\n"
                "Idiomas disponibles: `ING`, `INDO`, "
                "`CHIN`, `KR`, `RU`."
            )
    else:
        return await ctx.send(
            "❌ **Formato de solicitud incorrecto.**\n\n"
            "**CLEAN:**\n"
            "`!rush <enlace>`\n\n"
            "**OCR:**\n"
            "`!rush <idioma> <enlace>`"
        )

    # 3. EXTRAER ID DE GOOGLE DRIVE
    enlace = enlace.strip().strip("<>")
    folder_id = extract_id(enlace)

    if not folder_id:
        return await ctx.send(
            "❌ **Enlace de Google Drive no válido.**\n"
            "Debes proporcionar el enlace directo a una carpeta."
        )

    # 4. CREAR MENSAJE DE ESTADO
    mensaje_estado = await ctx.send(
        "🔍 *Validando solicitud RUSH...*"
    )

    # 5. AUTENTICAR GOOGLE DRIVE
    await mensaje_estado.edit(
        content="🔐 *Conectando con Google Drive...*"
    )

    try:
        creds = await asyncio.to_thread(
            authenticate_assist
        )

        service = await asyncio.to_thread(
            build,
            "drive",
            "v3",
            credentials=creds
        )

    except Exception as e:
        print(
            f"❌ RUSH → Error autenticando Google Drive: {e}"
        )

        return await mensaje_estado.edit(
            content=(
                "❌ **No fue posible conectar con Google Drive.**\n"
                f"```{str(e)[:1000]}```"
            )
        )

    # 6. VALIDAR CARPETA DE DRIVE
    await mensaje_estado.edit(
        content="☁️ *Comprobando carpeta de Google Drive...*"
    )

    try:
        resultado_drive = await asyncio.to_thread(
            validar_carpeta_rush,
            service,
            folder_id
        )

    except Exception as e:
        print(
            f"❌ RUSH → Error validando carpeta: {e}"
        )

        return await mensaje_estado.edit(
            content=(
                "❌ **Ocurrió un error al validar la carpeta.**\n"
                f"```{str(e)[:1000]}```"
            )
        )

    if not resultado_drive["ok"]:
        print(
            f"⛔ RUSH → Solicitud rechazada: "
            f"{resultado_drive['motivo']}"
        )

        return await mensaje_estado.edit(
            content=(
                "⛔ **Carpeta no válida.**\n"
                f"```{resultado_drive['motivo'][:1200]}```"
            )
        )

    # 7. VALIDACIONES COMPLETADAS
    chapter = resultado_drive["chapter"]

    print(
        f"✨ RUSH → VALIDACIONES COMPLETADAS\n"
        f"   Usuario: {ctx.author.id}\n"
        f"   Operación: {operacion}\n"
        f"   Idioma: {idioma or 'N/A'}\n"
        f"   Carpeta: {resultado_drive['folder_name']}\n"
        f"   ID Drive: {folder_id}\n"
        f"   Capítulo: {chapter}\n"
        f"   Imágenes: {resultado_drive['total_archivos']}"
    )

    # 8. COMPROBAR BLOQUEO RUSH
    if RUSH_PROCESS_LOCK.locked():
        return await mensaje_estado.edit(
            content=(
                "⛔ **RUSH está ocupado.**\n"
                "Ya existe otro proceso en ejecución. "
                "Inténtalo nuevamente cuando termine."
            )
        )

    # 9. DEFINIR RUTA DE TRABAJO
    if operacion == "CLEAN":
        directorio_trabajo = RUSH_CLEAN_WORKING_DIR
    else:
        directorio_trabajo = RUSH_OCR_WORKING_DIR

    destino = (
        directorio_trabajo
        / folder_id
        / chapter
    )

    # 10. COMPROBAR TRABAJO EXISTENTE
    if destino.exists():
        return await mensaje_estado.edit(
            content=(
                "⛔ **La carpeta de trabajo ya existe.**\n"
                "No se sobrescribirán archivos de una "
                "ejecución anterior."
            )
        )

    # 11. ADQUIRIR BLOQUEO RUSH
    await RUSH_PROCESS_LOCK.acquire()

    archivo_estado = None
    monitor_estado = None
    inicio_proceso = time.perf_counter()

    try:
        # --------------------------------------------------
        # 12. DESCARGAR IMÁGENES
        # --------------------------------------------------
        await mensaje_estado.edit(
            content=(
                "📥 **Descargando imágenes desde Drive...**\n"
                f"**Operación:** `{operacion}`\n"
                f"**Capítulo:** `{chapter}`"
            )
        )

        resultado_descarga = await ejecutar_thread_rush_seguro(
            descargar_carpeta_rush,
            service,
            resultado_drive["imagenes"],
            destino
        )

        if not resultado_descarga["ok"]:
            detalles = "\n".join(
                resultado_descarga["errores"][:8]
            )

            print(
                f"⛔ RUSH → Error durante la descarga:\n"
                f"{detalles}"
            )

            return await mensaje_estado.edit(
                content=(
                    "❌ **No se pudo completar la descarga.**\n"
                    f"```{detalles[:1200]}```"
                )
            )

        print(
            f"✨ RUSH → DESCARGA COMPLETADA\n"
            f"   Operación: {operacion}\n"
            f"   Capítulo: {chapter}\n"
            f"   Imágenes: {resultado_descarga['total_archivos']}\n"
            f"   Tamaño: {resultado_descarga['total_mb']} MB\n"
            f"   Tiempo: {resultado_descarga['duracion_segundos']} segundos\n"
            f"   Destino: {destino}"
        )

        # --------------------------------------------------
        # 13. PREPARAR MONITOR DE KAGGLE
        # --------------------------------------------------
        archivo_estado = (
            Path("/tmp")
            / f"saku_rush_{operacion.lower()}_status_{ctx.message.id}.txt"
        )

        archivo_estado.unlink(missing_ok=True)

        if operacion == "CLEAN":
            prefijo_estado = (
                "✅ *¡Descarga completada!*\n"
                "🧹 ***Iniciando procesamiento CLEAN...***\n"
            )
            descripcion_running = "*Limpiando imágenes...*"

        else:
            prefijo_estado = (
                "✅ *¡Descarga completada!*\n"
                f"🌐 ***Iniciando reconocimiento OCR ({idioma})...***\n"
            )
            descripcion_running = "*Reconociendo texto...*"

        sufijo_estado = (
            "__### -+-+- 🔒 S I S T E M A  B L O Q U E A D O 🔒 +-+-__"
        )

        await mensaje_estado.edit(
            content=(
                f"{prefijo_estado}"
                "◉ **Estado:** *Preparando servidor...*\n"
                f"{sufijo_estado}"
            )
        )

        # --------------------------------------------------
        # 14. INICIAR MONITOR Y EJECUTAR KAGGLE
        # --------------------------------------------------
        monitor_estado = asyncio.create_task(
            monitorear_estado_kaggle(
                mensaje_estado,
                archivo_estado,
                prefijo_estado,
                sufijo_estado,
                descripcion_running=descripcion_running,
                etiqueta_log=f"RUSH_{operacion}"
            )
        )

        try:
            ruta_resultado = await ejecutar_thread_rush_seguro(
                ejecutar_kaggle_rush,
                operacion,
                destino,
                archivo_estado,
                idioma
            )

        except Exception as e:
            print(
                f"❌ RUSH → ERROR EN PROCESAMIENTO:\n"
                f"{traceback.format_exc()}"
            )

            return await mensaje_estado.edit(
                content=(
                    "⚠️ **Las imágenes se descargaron, "
                    "pero el procesamiento no pudo completarse.**\n"
                    "Los archivos de trabajo se conservarán "
                    "para su revisión.\n"
                    f"```{str(e)[:1200]}```"
                )
            )

        finally:
            # Detener el monitor antes de cambiar el mensaje.
            if monitor_estado is not None:
                monitor_estado.cancel()

                await asyncio.gather(
                    monitor_estado,
                    return_exceptions=True
                )

                monitor_estado = None

        # --------------------------------------------------
        # 15. ENTREGA DE RESULTADOS CLEAN
        # --------------------------------------------------
        if operacion == "CLEAN":

            await mensaje_estado.edit(
                content=(
                    "✅ *¡Procesamiento CLEAN completado!*\n"
                    "☁️ ***Subiendo imágenes procesadas a Drive...***\n"
                    f"**Capítulo:** `{chapter}`"
                )
            )

            try:
                resultado_subida = await ejecutar_thread_rush_seguro(
                    subir_resultados_rush_drive,
                    service,
                    folder_id,
                    ruta_resultado,
                    resultado_drive["imagenes"]
                )

            except Exception as e:
                print(
                    f"❌ RUSH → ERROR SUBIENDO CLEAN:\n"
                    f"{traceback.format_exc()}"
                )

                return await mensaje_estado.edit(
                    content=(
                        "⚠️ **El procesamiento CLEAN terminó, "
                        "pero no se pudo confirmar la entrega en Drive.**\n"
                        "Los resultados locales se conservarán "
                        "para revisión.\n"
                        f"```{str(e)[:1200]}```"
                    )
                )

            # 15.1 LIMPIAR RESULTADO LOCAL TRAS VERIFICAR DRIVE
            try:
                await ejecutar_thread_rush_seguro(
                    limpiar_output_rush,
                    "CLEAN",
                    chapter
                )

            except Exception:
                print(
                    "⚠️ RUSH → Error limpiando CLEAN/output:\n"
                    f"{traceback.format_exc()}"
                )

            # 15.2 NOTIFICAR COMPLETADO
            duracion_minutos = (
                time.perf_counter() - inicio_proceso
            ) / 60

            enlace_drive = (
                "https://drive.google.com/drive/folders/"
                f"{resultado_subida['folder_id']}"
            )

            print(
                f"🌸 RUSH → CLEAN COMPLETADO\n"
                f"   Capítulo: {chapter}\n"
                f"   Archivos: {resultado_subida['total_archivos']}\n"
                f"   ID Drive: {resultado_subida['folder_id']}\n"
                f"   Tiempo total: {duracion_minutos:.2f} minutos"
            )

            await mensaje_estado.edit(
                content=(
                    f"<@{ctx.author.id}> ⤵︎\n"
                    "## *¡PROCESO CLEAN COMPLETADO!*\n"
                    f"⏱️ Realizado en **{duracion_minutos:.2f} minutos**\n"
                    f"**[CAPÍTULO PROCESADO - {chapter}]"
                    f"({enlace_drive})**\n"
                    f"🖼️ Imágenes verificadas: "
                    f"`{resultado_subida['total_archivos']}`\n"
                    "Los resultados se subieron directamente "
                    "a la carpeta original de Drive.\n"
                    "__### -+-+- 🔓 P R O C E S O  C O M P L E T A D O 🔓 +-+-__"
                )
            )

        # --------------------------------------------------
        # 16. ENTREGA DE RESULTADOS OCR
        # --------------------------------------------------
        else:
            await mensaje_estado.edit(
                content=(
                    "✅ *¡Procesamiento OCR completado!*\n"
                    "📄 ***Preparando archivo de reconocimiento...***"
                )
            )

            duracion_minutos = (
                time.perf_counter() - inicio_proceso
            ) / 60

            # 16.1 ENVIAR TXT A DISCORD
            await ctx.send(
                content=(
                    f"<@{ctx.author.id}> ⤵︎\n"
                    "## *¡PROCESO OCR COMPLETADO!*\n"
                    f"🌐 Idioma: `{idioma}`\n"
                    f"⏱️ Realizado en **{duracion_minutos:.2f} minutos**\n"
                    "```El reconocimiento no es perfecto. "
                    "Este archivo es un apoyo adicional y puede "
                    "contener errores; proceda con cuidado.```\n"
                    "__### -+-+- 🔓 P R O C E S O  C O M P L E T A D O 🔓 +-+-__"
                ),
                file=discord.File(
                    ruta_resultado,
                    filename=Path(ruta_resultado).name
                )
            )

            # 16.2 LIMPIAR TXT SOLO DESPUÉS DEL ENVÍO
            try:
                await ejecutar_thread_rush_seguro(
                    limpiar_output_rush,
                    "OCR",
                    chapter,
                    idioma
                )

            except Exception:
                print(
                    "⚠️ RUSH → Error limpiando OCR/output:\n"
                    f"{traceback.format_exc()}"
                )

            print(
                f"🌸 RUSH → OCR COMPLETADO\n"
                f"   Capítulo: {chapter}\n"
                f"   Idioma: {idioma}\n"
                f"   Tiempo total: {duracion_minutos:.2f} minutos"
            )

    except Exception as e:
        print(
            f"❌ RUSH → ERROR INESPERADO:\n"
            f"{traceback.format_exc()}"
        )

        try:
            await mensaje_estado.edit(
                content=(
                    "❌ **Ocurrió un error inesperado durante RUSH.**\n"
                    "Los resultados generados se conservarán "
                    "si todavía no se confirmó su entrega.\n"
                    f"```{str(e)[:1200]}```"
                )
            )
        except discord.HTTPException:
            pass

    finally:
        # --------------------------------------------------
        # 17. LIBERAR RECURSOS
        # --------------------------------------------------

        # Detener el monitor si todavía existe.
        if monitor_estado is not None:
            monitor_estado.cancel()

            await asyncio.gather(
                monitor_estado,
                return_exceptions=True
            )

        # Eliminar archivo temporal de estado.
        if archivo_estado is not None:
            try:
                archivo_estado.unlink(missing_ok=True)
            except OSError as e:
                print(
                    f"⚠️ RUSH → No se pudo eliminar "
                    f"el archivo de estado: {e}"
                )
        # Liberar bloqueo al terminar TODA la operación.
        if RUSH_PROCESS_LOCK.locked():
            RUSH_PROCESS_LOCK.release()


# Comando !Borrar
@bot.command(name="borrar")
@rol_permitido("acmin")
async def borrar(ctx):

    # ------------------------------------------------------
    # 1. IDENTIFICAR SISTEMA Y BLOQUEO
    # ------------------------------------------------------
    if ctx.channel.id == NANI_ASSIST_CHANNEL_ID:

        sistema = "ASSIST"
        lock = ASSIST_PROCESS_LOCK

        carpetas = [
            Path(__file__).resolve().parent
            / "NANI_ASSIST" / "working",

            Path(__file__).resolve().parent
            / "NANI_ASSIST" / "TRAD" / "output",

            Path(__file__).resolve().parent
            / "NANI_ASSIST" / "CLEAN" / "output"
        ]

        archivos_extra = []

    elif ctx.channel.id == SAKU_RUSH_CHANNEL_ID:

        sistema = "RUSH"
        lock = RUSH_PROCESS_LOCK

        carpetas = [
            RUSH_CLEAN_WORKING_DIR,
            RUSH_OCR_WORKING_DIR,

            RUSH_CLEAN_DIR / "output",
            RUSH_CLEAN_DIR / "temp",

            RUSH_OCR_DIR / "output",
            RUSH_OCR_DIR / "temp"
        ]

        # 💖 Editado por Rami
        # Estados temporales exclusivos de RUSH.
        archivos_extra = list(
            Path("/tmp").glob(
                "saku_rush_*_status_*.txt"
            )
        )

    else:
        return

    # ------------------------------------------------------
    # 2. EVITAR BORRAR DURANTE UN PROCESO
    # ------------------------------------------------------
    if lock.locked():
        return await ctx.send(
            f"⛔ **No se puede limpiar mientras "
            f"Saku-{sistema} tiene un proceso activo.**"
        )

    adquirido = await lock.acquire()

    if not adquirido:
        return await ctx.send(
            f"⛔ **Hay otro proceso utilizando Saku-{sistema}.**"
        )

    try:
        import shutil

        eliminados = 0

        # --------------------------------------------------
        # 3. LIMPIAR DIRECTORIOS
        # --------------------------------------------------
        for carpeta in carpetas:

            if not carpeta.is_dir():
                continue

            for elemento in list(carpeta.iterdir()):

                if elemento.is_symlink() or elemento.is_file():
                    elemento.unlink()

                elif elemento.is_dir():
                    shutil.rmtree(elemento)

                eliminados += 1

        # --------------------------------------------------
        # 4. LIMPIAR ARCHIVOS EXTRA
        # --------------------------------------------------
        for archivo in archivos_extra:

            if archivo.is_symlink() or archivo.is_file():
                archivo.unlink()
                eliminados += 1

        # --------------------------------------------------
        # 5. CONFIRMAR LIMPIEZA
        # --------------------------------------------------
        await ctx.send(
            f"🧹 **LIMPIEZA {sistema} COMPLETADA**\n"
            f"Elementos eliminados: **{eliminados}**\n"
            "*Se conservaron las carpetas principales.*"
        )

        print(
            f"🧹 SAKU-{sistema} → "
            f"Limpieza manual completada. "
            f"Elementos eliminados: {eliminados}"
        )

    except Exception as e:

        print(
            f"❌ SAKU-{sistema} → ERROR EN !borrar:\n"
            f"{traceback.format_exc()}"
        )

        await ctx.send(
            f"⚠️ **No se pudo completar la limpieza "
            f"de Saku-{sistema}:**\n"
            f"```{str(e)[:1000]}```"
        )

    finally:
        lock.release()

# Comando !cover
@bot.command()
async def cover(ctx, nombre: str = None):
    """
    Sube una imagen adjunta a Google Drive,
    dentro de la carpeta Ready del proyecto.
    Uso:
        !cover 33 + imagen adjunta
    """
    # 1. VALIDAR HILO
    if not isinstance(ctx.channel, discord.Thread):
        await ctx.reply(
            "⛔ Este comando debe utilizarse dentro de un hilo de Cover."
        )
        return
    # 2. VALIDAR CANAL PADRE
    if ctx.channel.parent_id != PROJECT_COVERS_CHANNEL_ID:
        await ctx.reply(
            "⛔ Este comando solo está disponible "
            "en los hilos del canal #cover."
        )
        return
    # 3. VALIDAR ARGUMENTO
    if not nombre or not re.fullmatch(r"[A-Za-z0-9_-]+", nombre):
        await ctx.reply(
            "⛔ Debes indicar un nombre válido.\n"
            "Ejemplo: `!cover 33`"
        )
        return
    # 4. VALIDAR ADJUNTOS
    adjuntos = ctx.message.attachments
    if len(adjuntos) != 1:
        await ctx.reply(
            "⛔ Debes adjuntar exactamente una imagen."
        )
        return
    attachment = adjuntos[0]
    # 5. VALIDAR EXTENSIÓN
    extension = os.path.splitext(attachment.filename)[1]
    if extension.lower() not in (".png", ".jpg", ".jpeg", ".webp"):
        await ctx.reply(
            "⛔ Formato no permitido.\n"
            "Se aceptan PNG, JPG, JPEG y WEBP."
        )
        return
    if (
        attachment.content_type
        and not attachment.content_type.startswith("image/")
    ):
        await ctx.reply(
            "⛔ El archivo adjunto no parece ser una imagen."
        )
        return
    nombre_final = f"{nombre}{extension}"
    # 6. IDENTIFICAR CANAL DEL PROYECTO
    resultado_canal = await buscar_canal_proyecto_cover(
        ctx.channel
    )
    if not resultado_canal["ok"]:
        await ctx.reply(
            f"⛔ No pude identificar el proyecto.\n"
            f"Motivo: {resultado_canal['motivo']}"
        )
        return
    canal_proyecto = resultado_canal["channel"]
    # 7. LOCALIZAR CARPETA READY
    resultado_ready = await obtener_carpeta_ready_cover(
        canal_proyecto
    )
    if not resultado_ready["ok"]:
        await ctx.reply(
            f"⛔ No pude localizar la carpeta Ready.\n"
            f"Motivo: {resultado_ready['motivo']}"
        )
        return
    # 8. SUBIR IMAGEN
    resultado_subida = await subir_cover_drive(
        resultado_ready["service"],
        resultado_ready["ready_id"],
        attachment,
        nombre_final
    )
    if not resultado_subida["ok"]:
        await ctx.reply(
            f"⛔ No se pudo completar la subida.\n"
            f"Motivo: {resultado_subida['motivo']}"
        )
        return
    # 9. CONFIRMAR EN EL MENSAJE DEL COMANDO
    try:
        await ctx.message.add_reaction("✅")
    except Exception as e:
        print(
            f"⚠️ COVER → Archivo subido, "
            f"pero no pude colocar la reacción: {e}"
        )
        await ctx.reply(
            "⚠️ La imagen se subió correctamente, "
            "pero no pude colocar la reacción de confirmación."
        )
        return
    print(
        f"🌸 COVER → Proceso completado\n"
        f"   Proyecto: {canal_proyecto.name}\n"
        f"   Hilo: {ctx.channel.name}\n"
        f"   Archivo: {nombre_final}"
    )
# Ejecutar bot
bot.run(TOKEN)
