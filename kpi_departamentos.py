import os
import requests
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo
from collections import defaultdict

CLIENT_ID = os.getenv("RINGCENTRAL_CLIENT_ID")
CLIENT_SECRET = os.getenv("RINGCENTRAL_CLIENT_SECRET")
JWT = os.getenv("RINGCENTRAL_JWT")
CHAT_ID = os.getenv("RINGCENTRAL_CHAT_ID")
SMS_FROM = os.getenv("RINGCENTRAL_SMS_FROM")
SMS_TO = os.getenv("RINGCENTRAL_SMS_TO")

###Obtener Access Token###
response = requests.post(
    "https://platform.ringcentral.com/restapi/oauth/token",
    auth=(CLIENT_ID, CLIENT_SECRET),
    headers={
        "Content-Type": "application/x-www-form-urlencoded"
    },
    data={
        "grant_type": "urn:ietf:params:oauth:grant-type:jwt-bearer",
        "assertion": JWT
    }
)
response.raise_for_status()
access_token = response.json()["access_token"]
print("✅ Access Token obtenido")
# Calcular ayer en horario CDMX
tz = ZoneInfo("America/Mexico_City")
hoy = datetime.now(tz)
ayer_inicio = (
    hoy - timedelta(days=1)
).replace(
    hour=0,
    minute=0,
    second=0,
    microsecond=0
)
ayer_fin = ayer_inicio + timedelta(days=1)
date_from = ayer_inicio.isoformat()
date_to = ayer_fin.isoformat()
print(f"📅 Consultando desde: {date_from}")
print(f"📅 Consultando hasta: {date_to}")
# Obtener extensiones
response = requests.get(
    "https://platform.ringcentral.com/restapi/v1.0/account/~/extension",
    headers={
        "Authorization": f"Bearer {access_token}"
    }
)
response.raise_for_status()
extensions = response.json()["records"]
print(f"✅ Extensiones encontradas: {len(extensions)}")
# Crear mapa ExtensionId -> Departamento o Nombre
ext_info = {}
for ext in extensions:
    ext_id = str(ext["id"])
    depto = (
        ext.get("contact", {}).get("department")
        or "Sin departamento"
    )
    site = (
        ext.get("site", {}).get("name")
        or "Sin sitio"
    )
    ext_info[ext_id] = {
        "departamento": depto,
        "site": site
    }
print(f"✅ Extensiones cargadas: {len(ext_info)}")
# Obtener Call Log
calls = []
page = 1
while True:
    response = requests.get(
        "https://platform.ringcentral.com/restapi/v1.0/account/~/call-log",
        headers={
            "Authorization": f"Bearer {access_token}"
        },
        params={
            "view": "Detailed",
            "dateFrom": date_from,
            "dateTo": date_to,
            "perPage": 1000,
            "page": page
        }
    )
    response.raise_for_status()
    data = response.json()
    registros = data.get("records", [])
    calls.extend(registros)
    print(f"📞 Página {page}: {len(registros)} llamadas")
    if len(registros) < 1000:
        break
    page += 1
print(f"✅ Total llamadas encontradas: {len(calls)}")
# KPI por departamento
stats = defaultdict(lambda: {
    "total": 0,
    "inbound": 0,
    "outbound": 0,
    "outbound_connected": 0,
    "connected": 0,
    "busy": 0,
    "no_answer": 0,
    "hang_up": 0,
    "wrong_number": 0,
    "call_failed": 0,
    "talk_time": 0,
    "site": ""
})
global_inbound = 0
global_outbound = 0
global_talk_time = 0
for call in calls:
    direccion = call.get("direction", "")
    if direccion == "Inbound":
        global_inbound += 1
    elif direccion == "Outbound":
        global_outbound += 1
    global_talk_time += (
        call.get("duration", 0) or 0
    )
    ext_id = call.get("from", {}).get("extensionId")
    if not ext_id:
        continue
    info = ext_info.get(
        str(ext_id),
        {
            "departamento": "Sin departamento",
            "site": "Sin sitio"
        }
    )
    depto = info["departamento"]
    site = info["site"]
    stats[depto]["site"] = site
    resultado = call.get("result", "")
    stats[depto]["total"] += 1
    if direccion == "Inbound":
        stats[depto]["inbound"] += 1
    elif direccion == "Outbound":
        stats[depto]["outbound"] += 1
    stats[depto]["talk_time"] += (
        call.get("duration", 0) or 0
    )
    if resultado == "Call connected":
        stats[depto]["connected"] += 1
        if direccion == "Outbound":
            stats[depto]["outbound_connected"] += 1
    elif resultado == "Busy":
        stats[depto]["busy"] += 1
    elif resultado == "No Answer":
        stats[depto]["no_answer"] += 1
    elif resultado == "Hang Up":
        stats[depto]["hang_up"] += 1
    elif resultado == "Wrong Number":
        stats[depto]["wrong_number"] += 1
    elif resultado in [
        "Call Failed",
        "Call Failure"
    ]:
        stats[depto]["call_failed"] += 1
# Crear mensaje
global_connected = 0
global_outbound_connected = 0
global_busy = 0
global_no_answer = 0
global_hang_up = 0
global_wrong_number = 0
global_call_failed = 0

for valores in stats.values():
    global_connected += valores["connected"]
    global_outbound_connected += valores["outbound_connected"]
    global_busy += valores["busy"]
    global_no_answer += valores["no_answer"]
    global_hang_up += valores["hang_up"]
    global_wrong_number += valores["wrong_number"]
    global_call_failed += valores["call_failed"]

contact_rate_global = (
    global_outbound_connected / global_outbound * 100
    if global_outbound > 0 else 0
)
mensaje = (
    "════════════════════\n"
    "📊 GRAN TOTAL RESUMEN\n\n"
    f"📞 Total Calls: {len(calls)}\n"
    f"⬅️ Inbound: {global_inbound}\n"
    f"➡️ Outbound: {global_outbound}\n"
    f"✅ Connected: {global_connected}\n"
    f"📴 Busy: {global_busy}\n"
    f"⏳ No Answer: {global_no_answer}\n"
    f"☎️ Hang Up: {global_hang_up}\n"
    f"❌ Wrong Number: {global_wrong_number}\n"
    f"🚨 Call Failed: {global_call_failed}\n"
    f"📲 Contact Rate Outbound Global: {contact_rate_global:.1f}%\n"
    f"🕒 Talk Time: {global_talk_time / 60:.1f} min\n\n"
    "════════════════════\n\n"
)
mensaje += f"📅 Desde: {date_from}\n"
mensaje += f"📅 Hasta: {date_to}\n\n"
print("\n📊 KPI POR DEPARTAMENTO\n")
for depto, valores in sorted(
    stats.items(),
    key=lambda x: x[1]["total"],
    reverse=True
):
    total = valores["total"]
    connected = valores["connected"]
    outbound_connected = valores["outbound_connected"]
    inbound = valores["inbound"]
    outbound = valores["outbound"]
    site = valores["site"]
    talk_time_min = (
        valores["talk_time"] / 60
    )
    contact_rate = (
        outbound_connected / outbound * 100
        if outbound > 0 else 0
    )
    print(f"\n{depto}")
    print(f"Total llamadas: {total}")
    print(f"✅ Connected: {valores['connected']}")
    print(f"📞 Busy: {valores['busy']}")
    print(f"⏳ No Answer: {valores['no_answer']}")
    print(f"☎️ Hang Up: {valores['hang_up']}")
    print(f"❌ Wrong Number: {valores['wrong_number']}")
    print(f"🚨 Call Failed: {valores['call_failed']}")
    print(f"📲 Contact Rate Outbound: {contact_rate:.1f}%")
    mensaje += (
        f"🏢 Depto: {depto}\n"
        f"📍 Site: {site}\n"
        f"📞 Total: {total}\n"
        f"⬅️ Inbound: {inbound}\n"
        f"➡️ Outbound: {outbound}\n"
        f"✅ Connected: {valores['connected']}\n"
        f"📴 Busy: {valores['busy']}\n"
        f"⏳ No Answer: {valores['no_answer']}\n"
        f"☎️ Hang Up: {valores['hang_up']}\n"
        f"❌ Wrong Number: {valores['wrong_number']}\n"
        f"🚨 Call Failed: {valores['call_failed']}\n"
        f"🕒 Talk Time: {talk_time_min:.1f} min\n"
        f"📲 Contact Rate Outbound: {contact_rate:.1f}%\n\n"
    )
print(mensaje)
# Enviar a Chat RingCentral
response = requests.post(
    f"https://platform.ringcentral.com/restapi/v1.0/glip/chats/{CHAT_ID}/posts",
    headers={
        "Authorization": f"Bearer {access_token}",
        "Content-Type": "application/json"
    },
    json={
        "text": mensaje
    }
)
response.raise_for_status()
print("✅ KPI enviado a RingCentral Chat")
###KPI GLOBAL PARA SMS###
global_total = len(calls)
global_connected = 0
global_outbound_connected = 0
global_busy = 0
global_no_answer = 0
global_hang_up = 0
global_wrong_number = 0
global_call_failed = 0
for valores in stats.values():
    global_connected += valores["connected"]
    global_outbound_connected += valores["outbound_connected"]
    global_busy += valores["busy"]
    global_no_answer += valores["no_answer"]
    global_hang_up += valores["hang_up"]
    global_wrong_number += valores["wrong_number"]
    global_call_failed += valores["call_failed"]
efectividad_global = (
    global_outbound_connected / global_outbound * 100
    if global_outbound > 0 else 0
)
talk_time_hrs = global_talk_time / 3600
sms_text = (
    f"Your codigo\n"
    f"KPI RC-AYER\n"
    f"TotalCalls: {global_total}\n"
    f"TotalIn: {global_inbound}\n"
    f"TotalOut: {global_outbound}\n"
    f"Connctd: {global_connected}\n"
    f"Busy: {global_busy}\n"
    f"NoAnsw: {global_no_answer}\n"
    f"HangUp: {global_hang_up}\n"
    f"Wrong#: {global_wrong_number}\n"
    f"CallFailed: {global_call_failed}\n"
    f"FULLRateOutbnd: {efectividad_global:.1f}%\n"
    f"TalkTime: {talk_time_hrs:.1f} hrs"
)
for numero in SMS_TO.split(","):
    response = requests.post(
        "https://platform.ringcentral.com/restapi/v1.0/account/~/extension/~/sms",
        headers={
            "Authorization": f"Bearer {access_token}",
            "Content-Type": "application/json"
        },
        json={
            "from": {
                "phoneNumber": SMS_FROM
            },
            "to": [
                {
                    "phoneNumber": numero.strip()
                }
            ],
            "text": sms_text
        }
    )
    print(f"SMS para {numero}: {response.status_code}")
    print(response.text)
    response.raise_for_status()
print("✅ Todos los SMS enviados")
