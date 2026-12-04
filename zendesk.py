"""Importación opcional de tickets desde la API de Zendesk.

Requiere un API token (Admin Center > Apps and integrations > Zendesk API).
Credenciales en el archivo .env (ver .env.example). Nunca se guardan en la base.
"""
import os
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import requests

import db

LIMA = timezone(timedelta(hours=-5))
ESTADOS = {"new": "Pendiente", "open": "En curso", "pending": "En curso", "hold": "En curso",
           "solved": "Resuelto", "closed": "Cerrado"}
SAT = {"unoffered": "No ofrecida", "offered": "Ofrecida", "good": "Positiva", "bad": "Negativa"}


def _env():
    f = Path(__file__).parent / ".env"
    if f.exists():
        for line in f.read_text(encoding="utf-8").splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip())
    return (os.getenv("ZENDESK_SUBDOMAIN"), os.getenv("ZENDESK_EMAIL"), os.getenv("ZENDESK_TOKEN"))


def configurado() -> bool:
    return all(_env())


def importar(ini: date, fin: date) -> dict:
    sub, email, token = _env()
    base = f"https://{sub}.zendesk.com/api/v2"
    s = requests.Session()
    s.auth = (f"{email}/token", token)
    q = f"type:ticket created>={ini.isoformat()} created<={(fin + timedelta(days=1)).isoformat()}"
    url, params = f"{base}/search.json", {"query": q}
    orgs, res = {}, {"nuevo": 0, "actualizado": 0}
    while url:
        r = s.get(url, params=params, timeout=30)
        r.raise_for_status()
        data = r.json()
        for t in data["results"]:
            oid = t.get("organization_id")
            if oid and oid not in orgs:
                o = s.get(f"{base}/organizations/{oid}.json", timeout=30)
                orgs[oid] = o.json()["organization"]["name"] if o.ok else "Sin organización"
            creado = datetime.fromisoformat(t["created_at"].replace("Z", "+00:00")).astimezone(LIMA)
            score = (t.get("satisfaction_rating") or {}).get("score", "unoffered")
            res[db.upsert_ticket({
                "ref": str(t["id"]), "fecha": creado.date().isoformat(),
                "hora": creado.strftime("%H:%M"), "cliente": orgs.get(oid, "Sin organización"),
                "asunto": t.get("subject") or "", "estado": ESTADOS.get(t["status"], t["status"]),
                "satisfaccion": SAT.get(score, "No ofrecida"),
                "enlace": f"https://{sub}.zendesk.com/agent/tickets/{t['id']}",
            })] += 1
        url, params = data.get("next_page"), None
    return res
