import html
from datetime import date, time, timedelta
from pathlib import Path

import pandas as pd
import plotly.express as px
import plotly.graph_objects as go
import plotly.io as pio
import streamlit as st

import db
import report
import zendesk


st.set_page_config(page_title="Reporte de Soporte", layout="wide", page_icon="📊")
db.seed()

# ---------- colores fijos (tablero de indicadores: gris carbón + índigo) ----------
# Tres niveles de fondo: página (más oscuro) < tarjetas de gráficos/KPI < tablas (más claro)
# La página toma el tono más oscuro; la barra lateral y las tarjetas de gráficos/KPI comparten
# un gris carbón un poco más claro; las tablas son las más claras.
FONDO, SIDE, TARJETA, TABLA = "#0b0c0e", "#15161b", "#15161b", "#15161b"
BORDE = "rgba(255,255,255,.11)"
TEXTO, SUAVE = "#E5E7EB", "#9ca3af"
INDIGO, VERDE, AMBAR, CIAN, ROSA, GRIS, ROJO = (
    "#6366f1", "#22c55e", "#f59e0b", "#06b6d4", "#ec4899", "#6b7280", "#ef4444")
PALETA = [INDIGO, VERDE, AMBAR, CIAN, ROSA, GRIS]
# Cada categoría tiene siempre el mismo color, en todos los gráficos y meses
COLOR_CANAL = {"Ticket": INDIGO, "Correo": AMBAR, "Interno": CIAN}
COLOR_ESTADO = {"Resuelto": VERDE, "Cerrado": INDIGO, "En curso": CIAN, "Pendiente": AMBAR}
COLOR_ENCUESTA = {"Positiva": VERDE, "Negativa": ROJO, "Ofrecida": AMBAR,
                  "No ofrecida": GRIS, "N/A": "#3f444e"}
MESES = ["Enero", "Febrero", "Marzo", "Abril", "Mayo", "Junio", "Julio", "Agosto",
         "Septiembre", "Octubre", "Noviembre", "Diciembre"]
PAGINAS = ["Dashboard", "Registro de atenciones", "WAR", "Clientes"]

CSS = f"""
<style>
.stApp {{ background: {FONDO} !important; }}
[data-testid="stHeader"] {{ background: transparent !important; }}
[data-testid="stSidebar"] {{ background: {SIDE} !important; border-right: 1px solid {BORDE}; }}
.stApp, .stApp p, .stApp label, .stApp h1, .stApp h2, .stApp h3, .stApp span {{ color: {TEXTO}; }}
[data-testid="stMetric"], [data-testid="stPlotlyChart"], [data-testid="stExpander"] {{
  background: {TARJETA} !important; border: 1px solid {BORDE}; border-radius: 16px;
  padding: .7rem .9rem; box-shadow: 0 2px 10px rgba(0,0,0,.35); }}
/* Tablas: fondo más claro que la página, igual al de sus celdas */
[data-testid="stDataFrame"] {{ background: {TABLA} !important; border: 1px solid {BORDE};
  border-radius: 14px; padding: .35rem; box-shadow: 0 2px 10px rgba(0,0,0,.35); }}
/* Tablas de solo lectura: solo líneas horizontales, encabezado fijo, filas con hover */
.tabla-wrap {{ overflow: auto; background: {TABLA}; border: 1px solid {BORDE}; border-radius: 14px;
  box-shadow: 0 2px 10px rgba(0,0,0,.35); }}
.tabla {{ width: 100%; border-collapse: collapse; font-size: .88rem; color: {TEXTO}; }}
.tabla th {{ position: sticky; top: 0; z-index: 1; background: #1b1d24; color: {SUAVE};
  font-weight: 600; font-size: .74rem; letter-spacing: .06em; text-transform: uppercase;
  text-align: left; padding: .8rem 1rem; border-bottom: 1px solid rgba(255,255,255,.14);
  white-space: nowrap; }}
.tabla td {{ padding: .7rem 1rem; border-bottom: 1px solid rgba(255,255,255,.06);
  vertical-align: middle; white-space: nowrap; }}
.tabla td.ancha {{ white-space: normal; min-width: 280px; max-width: 460px; line-height: 1.35; }}
.tabla tbody tr:last-child td {{ border-bottom: none; }}
.tabla tbody tr:hover td {{ background: rgba(99,102,241,.08); }}
.tabla td.vacia {{ text-align: center; color: {SUAVE}; padding: 2rem; }}
.tabla .chip {{ display: inline-block; padding: .12rem .6rem; border-radius: 999px; border: 1px solid;
  font-size: .76rem; font-weight: 600; }}
.tabla .suave {{ color: #5b606e; }}
.tabla .si {{ color: {VERDE}; font-weight: 700; }}
.tabla a {{ color: #a5b4fc; text-decoration: none; }}
.tabla a:hover {{ text-decoration: underline; }}
.tabla .pct {{ display: inline-block; width: 120px; height: 7px; border-radius: 4px; vertical-align: middle;
  background: rgba(255,255,255,.08); overflow: hidden; margin-right: .5rem; }}
.tabla .pct > div {{ height: 100%; border-radius: 4px; }}
.tabla .pct-num {{ font-size: .8rem; color: {SUAVE}; }}
/* Pestañas superiores */
[data-testid="stTabs"] button[aria-selected="true"] p {{ color: #a5b4fc !important; font-weight: 600; }}
[data-testid="stTabs"] [data-baseweb="tab-highlight"] {{ background: {INDIGO} !important; }}
[data-testid="stTabs"] [data-baseweb="tab-list"] button p {{ font-size: 1rem; }}
/* Tarjetas de KPI centradas, número grande en índigo */
[data-testid="stMetric"] {{ text-align: center; padding: 1rem .9rem; min-height: 9rem; }}
[data-testid="stMetric"] * {{ background: transparent !important; }}
[data-testid="stMetric"] > div, [data-testid="stMetricLabel"], [data-testid="stMetricValue"],
[data-testid="stMetricDelta"] {{ justify-content: center !important; margin: 0 auto; }}
[data-testid="stMetricLabel"] p {{ font-weight: 700 !important; font-size: .9rem !important; }}
.stApp [data-testid="stMetricValue"], .stApp [data-testid="stMetricValue"] * {{
  color: {INDIGO} !important; font-weight: 700; font-size: 2.3rem; }}
[data-testid="stMetricDelta"] {{ font-size: .8rem; }}
[data-testid="stSidebar"] [data-testid="stImage"] img {{ border-radius: 18px; margin: .4rem 0 .6rem 0; }}
.stButton button[kind="primary"], .stDownloadButton button[kind="primary"] {{
  background: {INDIGO} !important; border: none !important; color: #FFFFFF !important;
  border-radius: 10px; font-weight: 600; }}
/* Gráficos: el contenido nunca sale de la tarjeta */
/* Sin relleno en la tarjeta: el espacio interno lo dan los márgenes del gráfico, así no se
   recorta la leyenda ni las etiquetas del eje */
[data-testid="stPlotlyChart"] {{ box-sizing: border-box; max-width: 100%; overflow: hidden;
  padding: 0 !important; }}
/* El fondo interno del gráfico es transparente: toda la tarjeta queda de un solo color */
[data-testid="stPlotlyChart"] *, [data-testid="stPlotlyChart"] .main-svg {{
  background: transparent !important; }}
/* KPIs grandes (principales) y pequeñas (detalle) */
.st-key-kpi_grande [data-testid="stMetric"] {{ min-height: 10rem; }}
.stApp .st-key-kpi_grande [data-testid="stMetricValue"],
.stApp .st-key-kpi_grande [data-testid="stMetricValue"] * {{ font-size: 2.8rem; }}
.st-key-kpi_grande [data-testid="stMetricLabel"] p {{ font-size: 1rem !important; }}
.st-key-kpi_chico [data-testid="stMetric"] {{ min-height: 6.5rem; padding: .6rem .5rem; border-radius: 12px; }}
.stApp .st-key-kpi_chico [data-testid="stMetricValue"],
.stApp .st-key-kpi_chico [data-testid="stMetricValue"] * {{ font-size: 1.4rem; }}
.st-key-kpi_chico [data-testid="stMetricLabel"] p {{ font-size: .75rem !important; }}
/* Etiquetas y variaciones en dos líneas en vez de cortarse con "..." */
[data-testid="stMetricLabel"] p, [data-testid="stMetricLabel"] div,
[data-testid="stMetricDelta"] div, [data-testid="stMetricDelta"] * {{ white-space: normal !important;
  overflow: visible !important; text-overflow: clip !important; }}
.st-key-kpi_chico [data-testid="stMetricDelta"] {{ font-size: .7rem; }}
/* Listas desplegables: fondo distinto y borde índigo para diferenciarlas de los campos de texto */
.stApp [data-baseweb="select"] > div {{ background: #33375e !important;
  border: 1px solid rgba(99,102,241,.55) !important; cursor: pointer; }}
.stApp [data-baseweb="select"] svg {{ color: #a5b4fc !important; fill: #a5b4fc !important; }}
/* Menú lateral: botones a todo el ancho; el hover cubre toda la fila */
.st-key-nav, .st-key-nav [data-testid="stElementContainer"], .st-key-nav [data-testid="stButton"],
.st-key-nav button {{ width: 100% !important; }}
.st-key-nav {{ gap: .2rem; }}
.st-key-nav button {{ justify-content: flex-start; padding: .6rem .85rem; border-radius: 10px;
  border: none !important; background: transparent !important; }}
.st-key-nav button > div {{ justify-content: flex-start; width: 100%; }}
.st-key-nav button:hover {{ background: rgba(255,255,255,.07) !important; }}
.st-key-nav button[kind="primary"] {{ background: {INDIGO} !important; }}
.st-key-nav button[kind="primary"] p {{ color: #FFFFFF !important; font-weight: 600; }}
/* Franjas de sección (RESULTADO, CALIDAD...) */
.seccion {{ padding: .5rem 1rem; margin: .8rem 0 .9rem 0; border-radius: 12px; font-weight: 800;
  font-size: .8rem; letter-spacing: .12em; text-transform: uppercase; }}
.seccion.cian {{ background: linear-gradient(90deg, rgba(6,182,212,.30) 0%, rgba(6,182,212,.06) 100%);
  color: #22d3ee !important; }}
.seccion.violeta {{ background: linear-gradient(90deg, rgba(139,92,246,.35) 0%, rgba(139,92,246,.06) 100%);
  color: #c4b5fd !important; }}
.marca {{ font-weight: 700; font-size: 1.1rem; margin: .2rem 0 1rem 0; }}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

pio.templates["marca"] = go.layout.Template(layout=dict(
    paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    font=dict(family="Segoe UI, sans-serif", color=TEXTO, size=12),
    # Título alineado al borde interno de la tarjeta (mismo relleno que el gráfico)
    colorway=PALETA, title=dict(font=dict(size=14), x=0, xref="container", xanchor="left",
                                y=1, yref="container", yanchor="top", pad=dict(l=28, t=22)),
    xaxis=dict(showgrid=False, zeroline=False, showline=False, automargin=True,
               tickfont=dict(color=SUAVE, size=11)),
    yaxis=dict(gridcolor="rgba(255,255,255,.08)", griddash="dot", zeroline=False, showline=False,
               automargin=True, tickfont=dict(color=SUAVE, size=11)),
    bargap=.35, bargroupgap=.15, barcornerradius=4,
    legend=dict(orientation="h", yanchor="top", y=-0.12, xanchor="center", x=0.5,
                bgcolor="rgba(0,0,0,0)", font=dict(size=11, color=SUAVE)),
    # Relleno interno: separa ejes, leyenda y título del borde de la tarjeta
    margin=dict(l=40, r=32, t=90, b=80, autoexpand=True, pad=6)))
px.defaults.template = "marca"


# ---------- utilidades ----------
def seccion(titulo: str, color: str = "cian"):
    st.markdown(f'<div class="seccion {color}">{titulo}</div>', unsafe_allow_html=True)


def _estilo(fig, titulo: str, sub: str | None = None):
    texto = f"<b>{titulo}</b>" + (f"<br><span style='font-size:11px;color:{SUAVE}'>{sub}</span>"
                                   if sub else "")
    fig.update_layout(title=dict(text=texto), legend_title_text="", xaxis_title=None, yaxis_title=None)
    return fig


def combo(label, options, contenedor=st, **kw):
    """Lista desplegable sin escritura: solo se puede elegir una opción."""
    return contenedor.selectbox(label, options, filter_mode=None, **kw)


def desplazable(fig, n: int, visibles: int = 12):
    """Si hay más de `visibles` categorías, muestra solo esas y agrega una barra
    deslizante bajo el eje X para recorrer el resto sin salir de la tarjeta."""
    if n > visibles:
        fig.update_xaxes(type="category", range=[-0.5, visibles - 0.5],
                         rangeslider=dict(visible=True, thickness=.07, bgcolor="rgba(255,255,255,.04)",
                                          bordercolor=BORDE, borderwidth=1))
        fig.update_yaxes(fixedrange=True)
        # La leyenda pasa arriba para no chocar con la barra deslizante
        fig.update_layout(legend=dict(orientation="h", yanchor="bottom", y=1.0, xanchor="right", x=1))
    return fig


def dona(etiquetas, valores, titulo, sub=None, colores=None):
    """Dona con el total al centro y la leyenda (con cantidades) a la derecha."""
    etiquetas, valores = list(etiquetas), [int(v) for v in valores]
    if colores is None:
        colores = [PALETA[i % len(PALETA)] for i in range(len(etiquetas))]
    elif isinstance(colores, dict):
        colores = [colores.get(e, GRIS) for e in etiquetas]
    fig = go.Figure(go.Pie(
        labels=[f"{e}  ·  {v}" for e, v in zip(etiquetas, valores)], values=valores, hole=.72,
        sort=False, direction="clockwise", textinfo="none", domain=dict(x=[0, .5], y=[0, 1]),
        marker=dict(colors=colores, line=dict(color=TARJETA, width=3)),
        hovertemplate="%{label} (%{percent})<extra></extra>"), layout=dict(template="marca"))
    fig.add_annotation(text=f"<b>{sum(valores)}</b>", showarrow=False, x=.25, y=.5,
                       xref="paper", yref="paper", font=dict(size=34, color=TEXTO))
    fig.update_layout(legend=dict(orientation="v", x=.56, xanchor="left", y=.5, yanchor="middle",
                                  font=dict(size=12, color=TEXTO)),
                      margin=dict(l=36, r=32, t=90, b=36))
    return _estilo(fig, titulo, sub)


def nombre_mes(m: date) -> str:
    return f"{MESES[m.month - 1]} {m.year}"


def fin_de_mes(m: date) -> date:
    return (m + timedelta(days=32)).replace(day=1) - timedelta(days=1)


def mes_anterior(m: date) -> date:
    return (m - timedelta(days=1)).replace(day=1)


def lista_anios() -> list[int]:
    """Años elegibles: desde el año anterior (o la atención más antigua) hasta el actual."""
    hoy = date.today()
    fechas = [hoy, *db.get_atenciones().fecha.dropna()]
    return list(range(min(min(fechas).year, hoy.year - 1), max(fechas).year + 1))


FILTRO_KEYS = ["modo", "anio", "mes_n", "semana", "rango"]


def filtro_periodo() -> dict:
    """Filtro Semana / Mes / Rango sobre el contenido. La elección se mantiene entre páginas.

    Devuelve el periodo elegido, el periodo anterior de igual duración (para comparar)
    y una etiqueta legible."""
    hoy = date.today()
    anios = lista_anios()
    if st.session_state.get("anio") not in anios:
        st.session_state["anio"] = hoy.year
    st.session_state.setdefault("mes_n", hoy.month)
    st.session_state.setdefault("modo", "Mes")
    st.session_state.setdefault("semana", hoy)
    st.session_state.setdefault("rango", (hoy - timedelta(days=30), hoy))
    # Botones (no listas desplegables): el periodo activo queda resaltado a la vista
    modo = st.segmented_control("Filtrar por", ["Semana", "Mes", "Rango"], key="modo", required=True)
    if modo == "Semana":
        c, _ = st.columns([1, 3])
        dia = c.date_input("Cualquier día de la semana", key="semana", format="DD/MM/YYYY")
        ini, fin = db.semana_de(dia)
        p_ini, p_fin = ini - timedelta(days=7), fin - timedelta(days=7)
        etiqueta, comparado = f"Semana {ini:%d/%m} al {fin:%d/%m/%Y}", "semana anterior"
    elif modo == "Mes":
        c1, c2 = st.columns([1, 4])
        anio = c1.segmented_control("Año", anios, key="anio", required=True)
        mes_n = c2.segmented_control("Mes", list(range(1, 13)), key="mes_n", required=True,
                                     format_func=lambda n: MESES[n - 1][:3])
        ini = date(anio, mes_n, 1)
        fin = fin_de_mes(ini)
        p_ini = mes_anterior(ini)
        p_fin = fin_de_mes(p_ini)
        etiqueta, comparado = nombre_mes(ini), "mes anterior"
    else:
        c, _ = st.columns([1, 3])
        r = c.date_input("Rango", key="rango", format="DD/MM/YYYY")
        ini, fin = (r[0], r[-1]) if isinstance(r, (tuple, list)) and r else (r, r)
        dias = (fin - ini).days + 1
        p_fin = ini - timedelta(days=1)
        p_ini = p_fin - timedelta(days=dias - 1)
        etiqueta, comparado = f"{ini:%d/%m/%Y} al {fin:%d/%m/%Y}", "periodo anterior"
    return dict(modo=modo, ini=ini, fin=fin, p_ini=p_ini, p_fin=p_fin,
                etiqueta=etiqueta, comparado=comparado)


def evolucion(at: pd.DataFrame, f: dict):
    """Barras por canal cuya agrupación depende del filtro:
    Semana -> por día; Mes -> por semana; Rango -> día, semana o mes según su duración."""
    ini, fin = f["ini"], f["fin"]
    dias = (fin - ini).days + 1
    if f["modo"] == "Semana" or (f["modo"] == "Rango" and dias <= 31):
        grano = "día"
    elif f["modo"] == "Mes" or dias <= 120:
        grano = "semana"
    else:
        grano = "mes"

    if grano == "día":
        cubetas = [ini + timedelta(days=i) for i in range(dias)]
        clave = lambda x: x
        dias_sem = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"]
        etiqueta = lambda c: f"{dias_sem[c.weekday()]} {c:%d/%m}"
    elif grano == "semana":
        cubetas, c = [], db.semana_de(ini)[0]
        while c <= fin:
            cubetas.append(c)
            c += timedelta(days=7)
        clave = lambda x: db.semana_de(x)[0]
        etiqueta = lambda c: f"sem {max(c, ini):%d/%m}"
    else:
        cubetas, c = [], ini.replace(day=1)
        while c <= fin:
            cubetas.append(c)
            c = fin_de_mes(c) + timedelta(days=1)
        clave = lambda x: x.replace(day=1)
        etiqueta = lambda c: f"{MESES[c.month - 1][:3].lower()} {c:%y}"

    grupos = at.assign(_c=[clave(x) for x in at.fecha]) if len(at) else at.assign(_c=None)
    x = [etiqueta(c) for c in cubetas]
    fig = go.Figure(layout=dict(template="marca"))
    for canal, color in COLOR_CANAL.items():
        cuenta = grupos[grupos.canal == canal].groupby("_c").size()
        fig.add_bar(x=x, y=[int(cuenta.get(c, 0)) for c in cubetas], name=canal, marker_color=color)
    fig.update_layout(barmode="group")
    desplazable(fig, len(cubetas))
    return _estilo(fig, f"Atenciones por {grano}", f"{f['etiqueta']} · por canal")


def variacion(act, ant, comparado: str, puntos=False):
    """Texto de variación contra el periodo anterior (None si no hay base de comparación)."""
    if ant is None or act is None:
        return None
    if puntos:
        return f"{act - ant:+.1f} pts vs {comparado}".replace(".", ",")
    if not ant:
        return None
    return f"{(act - ant) / ant * 100:+.1f}% vs {comparado}".replace(".", ",")


def indicadores(d: dict) -> dict:
    """KPIs del reporte más algunos derivados para el tablero."""
    k, at = dict(d["kpi"]), d["atenciones"]
    k["csat"] = k["enc_positivas"] / k["enc_respondidas"] * 100 if k["enc_respondidas"] else None
    k["tasa_cierre"] = k["cerrados"] / k["total"] * 100 if k["total"] else None
    k["clientes"] = int(at.cliente.nunique())
    sin_24x7 = ~at.soporte_24x7.fillna(False).astype(bool) if len(at) else pd.Series(dtype=bool)
    k["fuera_horario"] = int(((at.turno == "Noche") & sin_24x7).sum()) if len(at) else 0
    return k


# ---------- tablas de solo lectura (HTML con líneas horizontales) ----------
def _texto(v) -> str:
    """Valor legible: vacíos como '—', fechas dd/mm/aaaa, números sin decimales sobrantes."""
    if v is None or (not isinstance(v, (str, bool)) and pd.isna(v)) or (isinstance(v, str) and not v.strip()):
        return "—"
    if isinstance(v, (pd.Timestamp, date)):
        return f"{v:%d/%m/%Y}"
    if isinstance(v, float):
        return f"{v:g}"
    return str(v)


def _celda(v) -> str:
    t = _texto(v)
    return '<span class="suave">—</span>' if t == "—" else html.escape(t)


def chip(colores: dict):
    """Formato de celda: etiqueta de color según el valor (estado, canal, fase...)."""
    def fmt(v):
        t = _texto(v)
        if t == "—":
            return '<span class="suave">—</span>'
        c = colores.get(t, GRIS)
        return (f'<span class="chip" style="color:{c};background:{c}1f;border-color:{c}55">'
                f'{html.escape(t)}</span>')
    return fmt


def si_no(v):
    return '<span class="si">✓</span>' if bool(v) and not pd.isna(v) else '<span class="suave">—</span>'


def enlace(v):
    t = _texto(v)
    if t.startswith(("http://", "https://")):
        return f'<a href="{html.escape(t, quote=True)}" target="_blank">Abrir ↗</a>'
    return f'<span class="suave">{html.escape(t)}</span>'


def barra_pct(v):
    p = 0 if pd.isna(v) else float(v)
    color = ROJO if p > 1 else (AMBAR if p >= .8 else VERDE)
    return (f'<div class="pct"><div style="width:{min(p, 1) * 100:.0f}%;background:{color}"></div></div>'
            f'<span class="pct-num">{p:.0%}</span>')


def tabla_html(df: pd.DataFrame, columnas: dict, formatos: dict | None = None, alto: int = 620,
               anchas: tuple = ()):
    """Tabla de solo lectura: encabezado fijo, solo líneas horizontales y desplazamiento interno.
    Todo el texto se escapa antes de insertarlo en el HTML."""
    formatos = formatos or {}
    cab = "".join(f'<th class="{"ancha" if c in anchas else ""}">{html.escape(t)}</th>'
                  for c, t in columnas.items())
    filas = []
    for r in df.to_dict("records"):
        celdas = "".join(
            f'<td class="{"ancha" if c in anchas else ""}">'
            f'{formatos[c](r.get(c)) if c in formatos else _celda(r.get(c))}</td>'
            for c in columnas)
        filas.append(f"<tr>{celdas}</tr>")
    cuerpo = "".join(filas) or f'<tr><td class="vacia" colspan="{len(columnas)}">Sin registros</td></tr>'
    st.html(f'<div class="tabla-wrap" style="max-height:{alto}px"><table class="tabla">'
            f"<thead><tr>{cab}</tr></thead><tbody>{cuerpo}</tbody></table></div>")


# ---------- formularios para agregar, editar y eliminar ----------
AUTO = "Automático"
PAISES = ["Perú", "Colombia", "Bolivia", "Chile"]
NIVELES = ["Básico", "Nivel 1"]
FASES_WAR = {"p1_p2": "P1-P2 Carta & Aprob.", "p3_p4": "P3-P4 Accesos & WAR",
             "p5": "P5 Informe", "p6_p8": "P6-P8 Remediación"}


def _aviso(texto: str, tipo: str = "success"):
    """Mensaje que se muestra tras recargar la página."""
    st.session_state["aviso"] = (tipo, texto)


def mostrar_aviso():
    if aviso := st.session_state.pop("aviso", None):
        getattr(st, aviso[0])(aviso[1])


def _val(v, defecto=""):
    return defecto if v is None or (not isinstance(v, str) and pd.isna(v)) else v


def _idx(opciones: list, valor, defecto=0):
    return opciones.index(valor) if valor in opciones else defecto


def _hora(v):
    try:
        h, m = str(v).split(":")[:2]
        return time(int(h), int(m))
    except (ValueError, TypeError):
        return time(9, 0)


def _fecha(v):
    return None if v is None or pd.isna(v) else pd.Timestamp(v).date()


def zona_eliminar(clave: str, texto: str) -> bool:
    """Botón de eliminar con confirmación explícita."""
    st.divider()
    ok = st.checkbox(texto, key=f"conf_{clave}")
    return st.button("Eliminar", key=f"del_{clave}", disabled=not ok, width="stretch")


@st.dialog("Atención", width="large")
def dialogo_atencion(clientes: list[str], ini: date, fin: date, registros: pd.DataFrame | None = None):
    """Sin `registros`: alta de una atención nueva. Con `registros`: elegir una y editarla."""
    rec, k = {}, "nueva"
    if registros is not None:
        regs = registros.sort_values(["fecha", "hora"], ascending=False)
        etiquetas = {int(r.id): f"{r.fecha:%d/%m/%Y} · {r.cliente} · {str(r.asunto)[:60]}"
                     for r in regs.itertuples()}
        sel = combo("Atención a editar", list(etiquetas), format_func=etiquetas.get)
        rec, k = regs.set_index("id").loc[sel].to_dict(), f"ed{sel}"
        rec["id"] = sel
    opciones_cli = clientes if rec.get("cliente") in clientes or not rec else [rec["cliente"], *clientes]
    c1, c2 = st.columns(2)
    ref = c1.text_input("ID/Ref", _val(rec.get("ref")), key=f"ref_{k}",
                        placeholder="Número de ticket; vacío si es correo")
    canales = [AUTO, *db.CANALES]
    canal = combo("Canal", canales, c2, index=_idx(canales, rec.get("canal")), key=f"canal_{k}",
                  help="Automático: ID numérico = Ticket, sin ID = Correo")
    fecha = c1.date_input("Fecha", _fecha(rec.get("fecha")) or date.today(), format="DD/MM/YYYY",
                          key=f"fecha_{k}")
    hora = c2.time_input("Hora", _hora(rec.get("hora")) if rec else "now", step=300, key=f"hora_{k}")
    turnos = [AUTO, *db.TURNOS]
    turno = combo("Turno", turnos, c1, index=_idx(turnos, rec.get("turno")), key=f"turno_{k}",
                  help="Automático: de 08:00 a 19:00 es Día; el resto, Noche")
    cliente = combo("Cliente", opciones_cli, c2, index=_idx(opciones_cli, rec.get("cliente"), None),
                    placeholder="Elige un cliente", key=f"cli_{k}")
    asunto = st.text_input("Asunto / Caso", _val(rec.get("asunto")), key=f"asunto_{k}")
    c3, c4, c5 = st.columns(3)
    horas = c3.number_input("Horas", min_value=0.0, value=float(_val(rec.get("horas"), 1.0)), step=0.5,
                            key=f"horas_{k}")
    sats = [AUTO, *db.SATISFACCION]
    sat = combo("Satisfacción", sats, c4, index=_idx(sats, rec.get("satisfaccion")), key=f"sat_{k}",
                help="Automático: Ticket = No ofrecida; correo o interno = N/A")
    estado = combo("Estado", db.ESTADOS, c5, index=_idx(db.ESTADOS, rec.get("estado")), key=f"est_{k}")
    obs = st.text_input("Tema recurrente / Obs.", _val(rec.get("observacion")), key=f"obs_{k}")
    link = st.text_input("Enlace", _val(rec.get("enlace")), key=f"link_{k}",
                         help="Vacío: si el ID es numérico se arma el enlace al ticket de Zendesk")
    reinc = st.checkbox("Reincidencia", bool(_val(rec.get("reincidencia"), False)), key=f"reinc_{k}")

    if st.button("Guardar cambios" if rec else "Agregar atención", type="primary", width="stretch"):
        if not cliente or not asunto.strip():
            st.error("Completa al menos Cliente y Asunto.")
            return
        ref = ref.strip()
        if not link.strip() and ref.isdigit():
            link = f"https://{zendesk._env()[0] or 'morris-help'}.zendesk.com/agent/tickets/{ref}"
        fila = {"id": rec.get("id"), "ref": ref, "canal": None if canal == AUTO else canal,
                "fecha": fecha, "hora": hora.strftime("%H:%M"), "turno": None if turno == AUTO else turno,
                "cliente": cliente, "asunto": asunto.strip(), "horas": horas,
                "satisfaccion": None if sat == AUTO else sat, "estado": estado,
                "enlace": link.strip() or None, "reincidencia": reinc, "observacion": obs.strip()}
        res = db.save_atenciones(pd.DataFrame([fila]), [rec["id"]] if rec else [])
        if res["omitidas"]:
            _aviso("Esa atención ya existía (mismo ID, fecha, cliente y asunto); no se duplicó.", "warning")
        elif not ini <= fecha <= fin:
            _aviso(f"Atención guardada. Su fecha ({fecha:%d/%m/%Y}) está fuera del periodo visible: "
                   "cambia el periodo o activa 'Ver todas' para verla.", "warning")
        else:
            _aviso("Cambios guardados." if rec else "Atención agregada.")
        st.rerun()
    if rec and zona_eliminar(k, "Confirmo que quiero eliminar esta atención"):
        db.eliminar_atencion(rec["id"])
        _aviso("Atención eliminada.")
        st.rerun()


@st.dialog("Cliente", width="large")
def dialogo_cliente(cli: pd.DataFrame, editar: bool = False):
    """Alta de cliente nuevo, o edición/eliminación de uno existente."""
    rec, k = {}, "nuevo"
    if editar:
        sel = combo("Cliente a editar", cli.nombre.tolist())
        rec, k = cli.set_index("nombre").loc[sel].to_dict(), f"ed{sel}"
        rec["nombre"] = sel
        st.subheader(sel)
        nombre = sel
    else:
        nombre = st.text_input("Cliente (nombre corto)")
    c1, c2 = st.columns(2)
    pais = combo("País", PAISES, c1, index=_idx(PAISES, rec.get("pais")), key=f"pais_{k}")
    nivel = combo("Nivel", NIVELES, c2, index=_idx(NIVELES, rec.get("nivel"), None),
                  placeholder="Sin definir", key=f"nivel_{k}")
    razon = c1.text_input("Razón social", _val(rec.get("razon_social")), key=f"razon_{k}")
    ruc = c2.text_input("RUC / NIT", _val(rec.get("ruc")), key=f"ruc_{k}")
    inicio = c1.date_input("Inicio de contrato", _fecha(rec.get("inicio")), format="DD/MM/YYYY",
                           key=f"ini_{k}")
    fin_c = c2.date_input("Fin de contrato", _fecha(rec.get("fin")), format="DD/MM/YYYY", key=f"fin_{k}")
    bolsa = c1.number_input("Bolsa h/mes", min_value=0.0, value=float(_val(rec.get("bolsa_horas"), 0.0)),
                            step=1.0, key=f"bolsa_{k}")
    req = c2.number_input("Req./mes", min_value=0, value=int(_val(rec.get("req_mes"), 0)), step=1,
                          key=f"req_{k}")
    plataformas = c1.text_input("Plataformas (fee)", _val(rec.get("plataformas")), key=f"plat_{k}")
    responsable = c2.text_input("Responsable Argo", _val(rec.get("responsable")), key=f"resp_{k}")
    contacto = c1.text_input("Contacto soporte", _val(rec.get("contacto")), key=f"cont_{k}")
    obs = c2.text_input("Observación soporte", _val(rec.get("obs")), key=f"obsc_{k}")
    s1, s2 = st.columns(2)
    s24 = s1.checkbox("Soporte 24x7", bool(_val(rec.get("soporte_24x7"), False)), key=f"s24_{k}")
    fact = s2.checkbox("Facturable", bool(_val(rec.get("facturable"), False)), key=f"fact_{k}")

    if st.button("Guardar cambios" if editar else "Agregar cliente", type="primary", width="stretch"):
        nombre = nombre.strip()
        if not nombre:
            st.error("Escribe el nombre del cliente.")
            return
        if not editar and nombre.lower() in {n.lower() for n in cli.nombre}:
            st.error(f"{nombre} ya existe en el diccionario de clientes.")
            return
        db.cargar_maestro([{"nombre": nombre, "pais": pais, "soporte_24x7": int(s24),
                            "facturable": int(fact), "razon_social": razon or None, "ruc": ruc or None,
                            "nivel": nivel, "inicio": inicio, "fin": fin_c, "bolsa_horas": bolsa or None,
                            "req_mes": req or None, "plataformas": plataformas or None,
                            "responsable": responsable or None, "contacto": contacto or None,
                            "obs": obs or None}])
        _aviso(f"Cliente {nombre} {'actualizado' if editar else 'agregado'}.")
        st.rerun()
    if editar and zona_eliminar(k, f"Confirmo que quiero eliminar a {nombre} del diccionario "
                                   "(sus atenciones se conservan)"):
        db.eliminar_cliente(nombre)
        _aviso(f"Cliente {nombre} eliminado del diccionario.")
        st.rerun()


@st.dialog("Registro WAR", width="large")
def dialogo_war(war: pd.DataFrame, clientes: list[str], editar: bool = False):
    """Alta de un cliente en el WAR, o edición/eliminación de su seguimiento."""
    rec, k = {}, "nuevo"
    if editar:
        cliente = combo("Cliente a editar", war.cliente.tolist())
        rec, k = war.set_index("cliente").loc[cliente].to_dict(), f"ed{cliente}"
    else:
        libres = [c for c in clientes if c not in set(war.cliente)]
        if not libres:
            st.info("Todos los clientes del diccionario ya están en el WAR. Agrega primero el cliente en Clientes.")
            return
        cliente = combo("Cliente", libres, index=None, placeholder="Elige un cliente")
    c = st.columns(4)
    fases = {col: combo(nom, db.FASES, c[i], index=_idx(db.FASES, rec.get(col), db.FASES.index("Pendiente")),
                        key=f"{col}_{k}")
             for i, (col, nom) in enumerate(FASES_WAR.items())}
    riesgos = st.text_area("Riesgos / Observaciones", _val(rec.get("riesgos")), key=f"riesgos_{k}")
    if st.button("Guardar cambios" if editar else "Agregar al WAR", type="primary", width="stretch"):
        if not cliente:
            st.error("Elige un cliente.")
            return
        fila = pd.DataFrame([{"cliente": cliente, **fases, "riesgos": riesgos.strip()}])
        if editar:  # reemplaza la fila manteniendo el orden
            nuevo = war.copy()
            nuevo.loc[nuevo.cliente == cliente, list(fila.columns)] = fila.iloc[0].values
        else:
            nuevo = pd.concat([war, fila], ignore_index=True)
        db.save_war(nuevo)
        _aviso(f"{cliente} {'actualizado en' if editar else 'agregado al'} WAR.")
        st.rerun()
    if editar and zona_eliminar(k, f"Confirmo que quiero quitar a {cliente} del WAR"):
        db.save_war(war[war.cliente != cliente])
        _aviso(f"{cliente} quitado del WAR.")
        st.rerun()


def barra_acciones(texto: str = ""):
    """Fila con un texto a la izquierda y dos espacios para botones a la derecha."""
    c = st.columns([4, 1.15, 1.15], vertical_alignment="center")
    if texto:
        c[0].caption(texto)
    return c


# ---------- barra lateral ----------
_logos = sorted((Path(__file__).parent / "assets").glob("*logo*"))
with st.sidebar:
    if _logos:
        st.image(str(_logos[0]), width=110)
    else:
        st.markdown('<div class="marca">Morris &amp; Opazo</div>', unsafe_allow_html=True)
    # Página inicial: la del enlace (?pagina=WAR) si es válida; si no, Dashboard
    _inicial = st.query_params.get("pagina")
    st.session_state.setdefault("pagina", _inicial if _inicial in PAGINAS else PAGINAS[0])
    with st.container(key="nav"):
        for _p in PAGINAS:
            st.button(_p, key=f"nav_{_p}", width="stretch",
                      type="primary" if st.session_state["pagina"] == _p else "secondary",
                      on_click=st.session_state.update, kwargs={"pagina": _p})
    pagina = st.session_state["pagina"]

hoy = date.today()
# Conserva el filtro elegido aunque la página visitada no lo muestre
for _k in FILTRO_KEYS:
    if _k in st.session_state:
        st.session_state[_k] = st.session_state[_k]
st.title(pagina)

# ---------- dashboard ----------
if pagina == "Dashboard":
    f = filtro_periodo()
    ini, fin, comp = f["ini"], f["fin"], f["comparado"]
    d = report.calcular(ini, fin)
    k = indicadores(d)
    kp = indicadores(report.calcular(f["p_ini"], f["p_fin"]))
    v = lambda clave, **kw: variacion(k[clave], kp[clave], comp, **kw)

    pct = lambda x: f"{x:.0f}%" if x is not None else "—"

    seccion("Resultado", "cian")
    with st.container(key="kpi_grande"):
        c = st.columns(3)
        c[0].metric("Total de atenciones", k["total"], v("total"))
        c[1].metric("Tickets del sistema", k["tickets"], v("tickets"))
        c[2].metric("Satisfacción del cliente: encuestas respondidas", pct(k["satisfaccion_pct"]),
                    v("satisfaccion_pct", puntos=True),
                    help=f"{k['enc_respondidas']} encuestas respondidas de {k['total']} atenciones "
                         f"({k['enc_positivas']} positivas, {k['enc_negativas']} negativas)")

    seccion("Detalle", "violeta")
    with st.container(key="kpi_chico"):
        c = st.columns(7)
        c[0].metric("Solicitudes por correo", k["correos"], v("correos"))
        c[1].metric("Atenciones cerradas", pct(k["tasa_cierre"]), v("tasa_cierre", puntos=True),
                    help=f"{k['cerrados']} de {k['total']} atenciones en estado Resuelto o Cerrado")
        c[2].metric("Horas dedicadas", f"{k['horas']:g} h", v("horas"), delta_color="off",
                    help=f"Promedio ~{k['prom_horas']:.1f} h por atención")
        c[3].metric("CSAT", pct(k["csat"]), v("csat", puntos=True),
                    help="Encuestas positivas / encuestas respondidas")
        c[4].metric("Reincidencias", k["reincidencias"], v("reincidencias"), delta_color="inverse")
        c[5].metric("Clientes atendidos", k["clientes"], v("clientes"))
        c[6].metric("Fuera de horario sin 24x7", k["fuera_horario"], v("fuera_horario"),
                    delta_color="inverse", help="Atenciones de noche a clientes sin soporte 24x7")

    at, pc = d["atenciones"], d["por_cliente"]
    g1, g2 = st.columns([2, 1])
    g1.plotly_chart(evolucion(at, f), width="stretch", theme=None)
    estados = at.estado.value_counts()
    g2.plotly_chart(dona(estados.index, estados.values, "Atenciones por estado",
                         f["etiqueta"], COLOR_ESTADO), width="stretch", theme=None)

    if at.empty:
        st.info(f"No hay atenciones en el periodo: {f['etiqueta']}.")
    else:
        g3, g4 = st.columns([2, 1])
        largo = pc.melt(id_vars="cliente", value_vars=["atenciones", "horas"],
                        var_name="medida", value_name="valor")
        largo["medida"] = largo.medida.map({"atenciones": "Atenciones", "horas": "Horas"})
        fig = px.bar(largo, x="cliente", y="valor", color="medida", barmode="group",
                     color_discrete_map={"Atenciones": INDIGO, "Horas": VERDE})
        desplazable(fig, len(pc), visibles=8)
        g3.plotly_chart(_estilo(fig, "Atenciones y horas por cliente"), width="stretch", theme=None)
        sat = at.satisfaccion.value_counts().reindex(db.SATISFACCION).dropna()
        g4.plotly_chart(dona(sat.index, sat.values, "Encuesta de satisfacción",
                             "Todas las atenciones del periodo", COLOR_ENCUESTA), width="stretch", theme=None)

        # Detalle diario solo si el gráfico de evolución no está ya agrupado por día
        if f["modo"] == "Mes" or (fin - ini).days + 1 > 31:
            diario = at.groupby(["fecha", "canal"], as_index=False).size().sort_values("fecha")
            dias_x = sorted(diario.fecha.unique())
            diario["dia"] = [fe.strftime("%d/%m") for fe in diario.fecha]
            fig = px.bar(diario, x="dia", y="size", color="canal", color_discrete_map=COLOR_CANAL,
                         category_orders={"dia": [fe.strftime("%d/%m") for fe in dias_x]})
            desplazable(fig, len(dias_x), visibles=15)
            st.plotly_chart(_estilo(fig, "Atenciones por día"), width="stretch", theme=None)

        st.subheader("Tickets / solicitudes por cliente")
        tabla_html(pc, {"cliente": "Cliente", "pais": "País", "atenciones": "Atenciones",
                        "horas": "Horas", "fecha": "Primera atención", "soporte_24x7": "24x7",
                        "facturable": "Facturable", "observaciones": "Asuntos"},
                   {"soporte_24x7": si_no, "facturable": si_no,
                    "horas": lambda v: f"{v:.1f} h"}, alto=460, anchas=("observaciones",))
        # Alertas de contrato para los clientes atendidos en el mes
        maestro = db.get_clientes().set_index("nombre")
        atendidos = maestro.loc[maestro.index.intersection(pc.cliente)]
        vencidos = atendidos[atendidos.fin.notna() & (atendidos.fin < pd.Timestamp(fin))]
        if not vencidos.empty:
            st.warning("Contrato vencido según el maestro: " + ", ".join(
                f"{n} (fin {fe:%d/%m/%Y})" for n, fe in vencidos.fin.items()))
        noche = at[(at.turno == "Noche") & at.cliente.isin(atendidos[~atendidos.soporte_24x7].index)]
        if not noche.empty:
            st.warning("Atenciones fuera de horario a clientes sin 24x7: " + ", ".join(
                f"{r.cliente} {r.fecha:%d/%m} {r.hora}" for r in noche.itertuples()))

        # Consumo de la bolsa mensual de horas con las horas del periodo elegido
        con_bolsa = maestro[maestro.bolsa_horas.fillna(0) > 0]
        if not con_bolsa.empty:
            usadas = at.groupby("cliente").horas.sum()
            bolsa = pd.DataFrame({"cliente": con_bolsa.index, "bolsa": con_bolsa.bolsa_horas.values,
                                  "usadas": [float(usadas.get(n, 0)) for n in con_bolsa.index]})
            bolsa["consumo"] = bolsa.usadas / bolsa.bolsa
            st.subheader(f"Bolsa de horas mensual: {f['etiqueta']}")
            tabla_html(bolsa, {"cliente": "Cliente", "bolsa": "Bolsa (h)", "usadas": "Usadas (h)",
                               "consumo": "Consumo"},
                       {"usadas": lambda v: f"{v:.1f}", "consumo": barra_pct}, alto=420)

        if not d["reincidencias"].empty:
            st.subheader("Reincidencias")
            tabla_html(d["reincidencias"], {"cliente": "Cliente", "ref": "ID/Ref",
                                            "asunto": "Asunto", "observacion": "Tema recurrente"},
                       alto=360, anchas=("asunto",))

    st.download_button("Descargar reporte (Excel)", report.exportar_excel(d),
                       file_name=report.nombre_archivo(ini, fin), type="primary",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

# ---------- registro ----------
elif pagina == "Registro de atenciones":
    f = filtro_periodo()
    ini, fin = f["ini"], f["fin"]
    mostrar_aviso()
    clientes = db.get_clientes().nombre.tolist()
    ver_todo = st.toggle("Ver todas las atenciones (ignorar periodo)", value=False)
    original = db.get_atenciones() if ver_todo else db.get_atenciones(ini, fin)
    alcance = "(todas)" if ver_todo else f"del periodo {f['etiqueta']}"
    acc = barra_acciones(f"Mostrando {len(original)} atenciones {alcance}. "
                         f"Total en la base: {len(db.get_atenciones())}.")
    if acc[1].button("+ Nueva atención", type="primary", width="stretch"):
        dialogo_atencion(clientes, ini, fin)
    if acc[2].button("Editar atención", width="stretch", disabled=original.empty):
        dialogo_atencion(clientes, ini, fin, original)
    tabla_html(original.sort_values(["fecha", "hora"], ascending=False), {
        "fecha": "Fecha", "hora": "Hora", "ref": "ID/Ref", "canal": "Canal", "cliente": "Cliente",
        "asunto": "Asunto / Caso", "horas": "Horas", "estado": "Estado", "satisfaccion": "Satisfacción",
        "turno": "Turno", "reincidencia": "Reinc.", "observacion": "Obs.", "enlace": "Enlace"},
        {"canal": chip(COLOR_CANAL), "estado": chip(COLOR_ESTADO), "satisfaccion": chip(COLOR_ENCUESTA),
         "reincidencia": si_no, "enlace": enlace}, anchas=("asunto",))

    with st.sidebar:
        st.divider()
        st.caption("Zendesk")
        if zendesk.configurado():
            if st.button("Importar tickets del periodo", width="stretch"):
                try:
                    res = zendesk.importar(ini, fin)
                    st.success(f"{res['nuevo']} nuevos, {res['actualizado']} actualizados")
                except Exception as e:  # noqa: BLE001 - se muestra al usuario
                    st.error(f"Error de Zendesk: {e}")
        else:
            st.caption("Sin configurar. Copia .env.example a .env con tu token para activar la importación.")

# ---------- WAR ----------
elif pagina == "WAR":
    war = db.get_war()
    fases = FASES_WAR
    # Pestañas superiores: el tablero y la tabla del WAR van por separado
    tab_dash, tab_tabla = st.tabs(["Dashboard WAR", "Tabla WAR"])

    with tab_dash:
        if war.empty:
            st.info("Aún no hay clientes en el WAR. Agrégalos en la pestaña Tabla WAR.")
        else:
            activos = war[war.p1_p2 != "N/A"]
            seccion("Avance", "cian")
            c = st.columns(5)
            c[0].metric("Clientes en WAR", len(activos))
            for i, (col, nom) in enumerate(fases.items(), 1):
                n = int((activos[col] == "Realizado").sum())
                c[i].metric(nom, f"{n}/{len(activos)}", f"{n / max(len(activos), 1):.0%} completado",
                            delta_color="off")
            embudo = pd.DataFrame({"fase": list(fases.values()),
                                   "clientes": [int((activos[f] == "Realizado").sum()) for f in fases]})
            g1, g2 = st.columns(2)
            fig = px.funnel(embudo, x="clientes", y="fase")
            fig.update_traces(marker_color=INDIGO)
            g1.plotly_chart(_estilo(fig, "Avance por fase"), width="stretch", theme=None)
            orden = ["Sin iniciar", *fases.values()]
            etapa = activos.apply(lambda r: next((nom for col, nom in reversed(fases.items())
                                                  if r[col] == "Realizado"), "Sin iniciar"), axis=1)
            cuenta = etapa.value_counts().reindex(orden).dropna()
            colores_fase = dict(zip(orden, [GRIS, AMBAR, CIAN, INDIGO, VERDE]))
            g2.plotly_chart(dona(cuenta.index, cuenta.values, "Última fase completada",
                                 colores=colores_fase), width="stretch", theme=None)

    with tab_tabla:
        mostrar_aviso()
        acc = barra_acciones(f"{len(war)} clientes en seguimiento.")
        if acc[1].button("+ Nuevo registro", type="primary", width="stretch"):
            dialogo_war(war, db.get_clientes().nombre.tolist())
        if acc[2].button("Editar registro", width="stretch", disabled=war.empty):
            dialogo_war(war, [], editar=True)
        color_fase = chip({"Realizado": VERDE, "Pendiente": AMBAR, "N/A": GRIS})
        tabla_html(war, {"cliente": "Cliente", **{c: n for c, n in fases.items()},
                         "riesgos": "Riesgos / Observaciones"},
                   {c: color_fase for c in fases}, anchas=("riesgos",))

# ---------- clientes ----------
else:
    mostrar_aviso()
    cli = db.get_clientes()
    vig = pd.to_datetime(cli.fin, errors="coerce").dt.date
    cli.insert(1, "vigente", vig.map(lambda x: None if pd.isna(x) else ("Vigente" if x >= hoy else "Vencido")))
    # Filtros: búsqueda por nombre, razón social o RUC; País y Contrato con botones
    # (sin selección = sin filtrar)
    with st.container(border=True):
        f1, f2, f3 = st.columns([1.3, 1.8, 1.5])
        buscar = f1.text_input("Buscar", placeholder="Cliente, razón social o RUC", key="cli_buscar")
        sel_pais = f2.pills("País", PAISES, selection_mode="multi", key="cli_pais")
        sel_contrato = f3.pills("Contrato", ["Vigente", "Vencido", "Sin fecha"], selection_mode="multi",
                                key="cli_contrato")
    vista = cli
    if buscar.strip():
        t = buscar.strip().lower()
        vista = vista[vista[["nombre", "razon_social", "ruc"]].fillna("").astype(str)
                      .apply(lambda col: col.str.lower().str.contains(t, regex=False)).any(axis=1)]
    if sel_pais:
        vista = vista[vista.pais.isin(sel_pais)]
    if sel_contrato:
        vista = vista[vista.vigente.fillna("Sin fecha").isin(sel_contrato)]

    filtrado = len(vista) != len(cli)
    acc = barra_acciones((f"Mostrando {len(vista)} de {len(cli)} clientes." if filtrado
                          else f"{len(cli)} clientes.")
                         + " El País, Soporte 24x7 y Facturable se aplican automáticamente a sus atenciones.")
    if acc[1].button("+ Nuevo cliente", type="primary", width="stretch"):
        dialogo_cliente(cli)
    if acc[2].button("Editar cliente", width="stretch", disabled=cli.empty):
        dialogo_cliente(cli, editar=True)
    tabla_html(vista, {
        "nombre": "Cliente", "vigente": "Contrato", "pais": "País", "nivel": "Nivel",
        "soporte_24x7": "24x7", "facturable": "Facturable", "inicio": "Inicio", "fin": "Fin",
        "bolsa_horas": "Bolsa h/mes", "req_mes": "Req./mes", "razon_social": "Razón social",
        "ruc": "RUC / NIT", "plataformas": "Plataformas", "responsable": "Responsable Argo",
        "contacto": "Contacto soporte", "obs": "Observación"},
        {"vigente": chip({"Vigente": VERDE, "Vencido": ROJO}), "soporte_24x7": si_no,
         "facturable": si_no, "nivel": chip({"Básico": CIAN, "Nivel 1": INDIGO})},
        anchas=("obs",))
