"""Acceso a datos (SQLite local). Un solo archivo: data/soporte.db"""
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pandas as pd

DB_PATH = Path(__file__).parent / "data" / "soporte.db"

CANALES = ["Ticket", "Correo", "Interno"]
TURNOS = ["Día", "Noche"]
ESTADOS = ["Resuelto", "En curso", "Pendiente", "Cerrado"]
SATISFACCION = ["N/A", "No ofrecida", "Ofrecida", "Positiva", "Negativa"]
FASES = ["Realizado", "Pendiente", "N/A"]

ATENCION_COLS = ["id", "ref", "canal", "fecha", "hora", "turno", "cliente", "asunto",
                 "horas", "satisfaccion", "estado", "enlace", "reincidencia", "observacion"]
CLIENTE_COLS = ["nombre", "pais", "soporte_24x7", "facturable"]
# Columnas de contrato agregadas después (migración automática)
CLIENTE_EXTRA = {"razon_social": "TEXT", "ruc": "TEXT", "nivel": "TEXT", "inicio": "TEXT",
                 "fin": "TEXT", "bolsa_horas": "REAL", "req_mes": "INTEGER", "plataformas": "TEXT",
                 "responsable": "TEXT", "contacto": "TEXT", "obs": "TEXT"}
WAR_COLS = ["cliente", "p1_p2", "p3_p4", "p5", "p6_p8", "riesgos"]

SCHEMA = """
CREATE TABLE IF NOT EXISTS clientes(
  nombre TEXT PRIMARY KEY, pais TEXT DEFAULT 'Perú',
  soporte_24x7 INTEGER DEFAULT 0, facturable INTEGER DEFAULT 0);
CREATE TABLE IF NOT EXISTS atenciones(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ref TEXT, canal TEXT, fecha TEXT, hora TEXT,
  turno TEXT, cliente TEXT, asunto TEXT, horas REAL DEFAULT 1, satisfaccion TEXT,
  estado TEXT, enlace TEXT, reincidencia INTEGER DEFAULT 0, observacion TEXT);
CREATE TABLE IF NOT EXISTS war(
  cliente TEXT PRIMARY KEY, p1_p2 TEXT, p3_p4 TEXT, p5 TEXT, p6_p8 TEXT, riesgos TEXT);
"""


def conn():
    DB_PATH.parent.mkdir(exist_ok=True)
    c = sqlite3.connect(DB_PATH)
    c.executescript(SCHEMA)
    existentes = {r[1] for r in c.execute("PRAGMA table_info(clientes)")}
    for col, tipo in CLIENTE_EXTRA.items():
        if col not in existentes:
            c.execute(f"ALTER TABLE clientes ADD COLUMN {col} {tipo}")
    return c


def semana_de(d: date):
    """Lunes y domingo de la semana que contiene d."""
    ini = d - timedelta(days=d.weekday())
    return ini, ini + timedelta(days=6)


def turno_de(hora: str) -> str:
    try:
        h = int(str(hora).split(":")[0])
    except ValueError:
        return "Día"
    return "Día" if 8 <= h < 19 else "Noche"


def canal_de(ref: str) -> str:
    return "Ticket" if str(ref).strip().isdigit() else "Correo"


# ---------- clientes ----------
def get_clientes() -> pd.DataFrame:
    with conn() as c:
        df = pd.read_sql("SELECT * FROM clientes ORDER BY nombre", c)
    df["soporte_24x7"] = df["soporte_24x7"].fillna(0).astype(bool)
    df["facturable"] = df["facturable"].fillna(0).astype(bool)
    for col in ("inicio", "fin"):
        # datetime64 (no objetos date): con columnas vacías Streamlit las vería como texto
        df[col] = pd.to_datetime(df[col], errors="coerce")
    return df[CLIENTE_COLS + list(CLIENTE_EXTRA)]


def _limpio(v):
    if v is None or (not isinstance(v, str) and pd.isna(v)):
        return None
    if isinstance(v, pd.Timestamp):
        return v.date().isoformat()
    if isinstance(v, date):
        return v.isoformat()
    return v


def save_clientes(df: pd.DataFrame):
    df = df.dropna(subset=["nombre"])
    df = df[df["nombre"].astype(str).str.strip() != ""].copy()
    df["nombre"] = df["nombre"].str.strip()
    df["pais"] = df["pais"].fillna("Perú")
    for b in ("soporte_24x7", "facturable"):
        df[b] = df[b].fillna(False).astype(bool).astype(int)
    cols = CLIENTE_COLS + list(CLIENTE_EXTRA)
    with conn() as c:
        c.execute("DELETE FROM clientes")
        c.executemany(f"INSERT OR REPLACE INTO clientes({','.join(cols)}) "
                      f"VALUES({','.join('?' * len(cols))})",
                      [tuple(_limpio(v) for v in r) for r in df[cols].itertuples(index=False)])


def cargar_maestro(registros: list[dict]):
    """Inserta o actualiza clientes del maestro sin tocar 'facturable' ya definido."""
    with conn() as c:
        for r in registros:
            c.execute("INSERT OR IGNORE INTO clientes(nombre) VALUES(?)", (r["nombre"],))
            sets = {k: v for k, v in r.items() if k != "nombre"}
            c.execute(f"UPDATE clientes SET {', '.join(f'{k}=?' for k in sets)} WHERE nombre=?",
                      [*map(_limpio, sets.values()), r["nombre"]])


def asegurar_cliente(nombre: str):
    with conn() as c:
        c.execute("INSERT OR IGNORE INTO clientes(nombre) VALUES(?)", (nombre,))


# ---------- atenciones ----------
def get_atenciones(ini: date | None = None, fin: date | None = None) -> pd.DataFrame:
    q, p = "SELECT * FROM atenciones", []
    if ini and fin:
        q += " WHERE fecha BETWEEN ? AND ?"
        p = [ini.isoformat(), fin.isoformat()]
    with conn() as c:
        df = pd.read_sql(q + " ORDER BY fecha, hora", c, params=p)
    df["fecha"] = pd.to_datetime(df["fecha"], errors="coerce").dt.date
    df["reincidencia"] = df["reincidencia"].fillna(0).astype(bool)
    return df


def save_atenciones(edited: pd.DataFrame, ids_originales: list[int]):
    """Reemplaza las filas que se mostraron en el editor por la versión editada."""
    rows = []
    for r in edited.to_dict("records"):
        if not r.get("cliente") or pd.isna(r.get("fecha")):
            continue  # fila vacía
        ref = "" if pd.isna(r.get("ref")) else str(r["ref"]).strip()
        hora = "" if pd.isna(r.get("hora")) else str(r["hora"])[:5]
        fecha = pd.to_datetime(r["fecha"]).date().isoformat()
        rows.append((
            None if pd.isna(r.get("id")) else int(r["id"]), ref,
            r.get("canal") or canal_de(ref), fecha, hora,
            r.get("turno") or turno_de(hora), str(r["cliente"]).strip(),
            r.get("asunto") or "",
            1.0 if pd.isna(r.get("horas")) else float(r["horas"]),
            r.get("satisfaccion") or ("No ofrecida" if canal_de(ref) == "Ticket" else "N/A"),
            r.get("estado") or "Resuelto",
            r.get("enlace") or (f"Vía {r.get('canal') or canal_de(ref)}".lower().capitalize()),
            int(bool(r.get("reincidencia"))), r.get("observacion") or "",
        ))
    omitidas = 0
    with conn() as c:
        if ids_originales:
            c.execute(f"DELETE FROM atenciones WHERE id IN ({','.join('?' * len(ids_originales))})",
                      ids_originales)
        nuevas = []
        for r in rows:
            # Evita duplicar filas ya guardadas fuera del periodo visible (mismo ref/fecha/cliente/asunto)
            if r[0] is None and c.execute(
                    "SELECT 1 FROM atenciones WHERE ref=? AND fecha=? AND cliente=? AND asunto=?",
                    (r[1], r[3], r[6], r[7])).fetchone():
                omitidas += 1
                continue
            nuevas.append(r)
        c.executemany(f"INSERT INTO atenciones({','.join(ATENCION_COLS)}) "
                      f"VALUES({','.join('?' * len(ATENCION_COLS))})", nuevas)
    for cli in {r[6] for r in rows}:
        asegurar_cliente(cli)
    return {"guardadas": len(rows) - omitidas, "omitidas": omitidas, "fechas": [r[3] for r in nuevas]}


def eliminar_atencion(id_: int):
    with conn() as c:
        c.execute("DELETE FROM atenciones WHERE id=?", (int(id_),))


def eliminar_cliente(nombre: str):
    """Quita el cliente del diccionario. Sus atenciones registradas se conservan."""
    with conn() as c:
        c.execute("DELETE FROM clientes WHERE nombre=?", (nombre,))


def upsert_ticket(t: dict) -> str:
    """Usado por la integración Zendesk. Respeta horas/observación ya editadas."""
    with conn() as c:
        ex = c.execute("SELECT id FROM atenciones WHERE ref=?", (t["ref"],)).fetchone()
        if ex:
            c.execute("UPDATE atenciones SET estado=?, satisfaccion=?, asunto=? WHERE id=?",
                      (t["estado"], t["satisfaccion"], t["asunto"], ex[0]))
            return "actualizado"
        c.execute("INSERT INTO atenciones(ref,canal,fecha,hora,turno,cliente,asunto,horas,"
                  "satisfaccion,estado,enlace,reincidencia,observacion) "
                  "VALUES(?,?,?,?,?,?,?,1,?,?,?,0,'')",
                  (t["ref"], "Ticket", t["fecha"], t["hora"], turno_de(t["hora"]), t["cliente"],
                   t["asunto"], t["satisfaccion"], t["estado"], t["enlace"]))
    asegurar_cliente(t["cliente"])
    return "nuevo"


# ---------- WAR ----------
def get_war() -> pd.DataFrame:
    with conn() as c:
        return pd.read_sql("SELECT rowid AS n, * FROM war ORDER BY rowid", c).drop(columns="n")


def save_war(df: pd.DataFrame):
    df = df.dropna(subset=["cliente"])
    with conn() as c:
        c.execute("DELETE FROM war")
        c.executemany("INSERT OR REPLACE INTO war VALUES(?,?,?,?,?,?)",
                      [tuple("" if pd.isna(v) else v for v in r)
                       for r in df[WAR_COLS].itertuples(index=False)])


# ---------- datos de ejemplo ----------
def seed():
    with conn() as c:
        if c.execute("SELECT COUNT(*) FROM clientes").fetchone()[0]:
            return
        clientes = [("Sintad", 1, 0), ("Osiptel", 0, 0), ("Liderman", 1, 0), ("Enotria", 1, 0),
                    ("Overall", 1, 0)]
        c.executemany("INSERT INTO clientes(nombre, pais, soporte_24x7, facturable) "
                      "VALUES(?, 'Perú', ?, ?)", clientes)
        z = "https://morris-help.zendesk.com/agent/tickets/"
        at = [
            ("", "Correo", "2026-11-24", "10:20", "Sintad", "Notificación de GCP límite de costos del proyecto", 1, "N/A"),
            ("", "Correo", "2026-11-24", "18:24", "Osiptel", "M&O + Osiptel - Solicitud de accesos para cuenta de Osiptel", 1, "N/A"),
            ("", "Correo", "2026-11-24", "19:30", "Liderman", "Revisión de request API Gateway", 1, "N/A"),
            ("6118", "Ticket", "2026-11-27", "16:52", "Enotria", "Seguimiento a incremento de costos AWS - OpenSearch y alertamiento preventivo", 18, "Positiva"),
            ("6189", "Ticket", "2026-11-25", "17:12", "Overall", "Revisión de permisos y trazabilidad de cambios en Lake Formation", 1, "Positiva"),
            ("6195", "Ticket", "2026-11-26", "11:48", "Enotria", "Actualización de seguridad disponible para los dominios OpenSearch", 1, "No ofrecida"),
        ]
        for ref, canal, f, h, cli, asunto, hrs, sat in at:
            c.execute("INSERT INTO atenciones(ref,canal,fecha,hora,turno,cliente,asunto,horas,"
                      "satisfaccion,estado,enlace,reincidencia,observacion) VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (ref, canal, f, h, turno_de(h), cli, asunto, hrs, sat, "Resuelto",
                       z + ref if ref else "Vía correo", int(ref == "6118"),
                       "Cambio de instancias OpenSearch" if ref == "6118" else ""))
        war = [("Overall", "Realizado", "Realizado", "Realizado", "Pendiente", "Brechas en detección centralizada, protección perimetral y control de accesos."),
               ("Prestamype", "Realizado", "Pendiente", "Pendiente", "Pendiente", "Se solicitó update al equipo Comercial."),
               ("Enotria", "Pendiente", "Pendiente", "Pendiente", "Pendiente", "Se solicitó update al equipo Comercial."),
               ("Autored", "N/A", "N/A", "N/A", "N/A", "El cliente lo hizo de su lado el mes pasado."),
               ("Sintad", "Realizado", "Realizado", "Realizado", "Pendiente", "Brechas en gobierno de seguridad, control de accesos y trazabilidad."),
               ("SMI", "Realizado", "Realizado", "Realizado", "Pendiente", "Brechas en detección y gestión de identidades técnicas."),
               ("Netzun", "Realizado", "Pendiente", "Pendiente", "Pendiente", "Se envió recordatorio al cliente, sin respuesta.")]
        c.executemany("INSERT INTO war VALUES(?,?,?,?,?,?)", war)
