"""Cálculo de KPIs y exportación del reporte semanal a Excel.

Uso por consola (sirve para el Programador de tareas de Windows):
    python report.py                 -> semana pasada
    python report.py --fecha 2026-11-25   -> semana que contiene esa fecha
"""
import argparse
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import pandas as pd
from openpyxl import Workbook
from openpyxl.styles import Alignment, Border, Font, PatternFill, Side
from openpyxl.utils import get_column_letter

import db

AZUL = PatternFill("solid", fgColor="1F3864")
GRIS = PatternFill("solid", fgColor="D9E1F2")
BORDE = Border(*(Side(style="thin", color="999999"),) * 4)
SALIDA = Path(__file__).parent / "reportes"


def calcular(ini: date, fin: date) -> dict:
    at = db.get_atenciones(ini, fin)
    cli = db.get_clientes().rename(columns={"nombre": "cliente"})
    at = at.merge(cli, on="cliente", how="left")
    tickets = at[at.canal == "Ticket"]
    # La encuesta se cuenta en todas las atenciones (tickets, correo e interno)
    sat = at.satisfaccion
    resp = int(sat.isin(["Positiva", "Negativa"]).sum())
    pos = int((sat == "Positiva").sum())

    por_cliente = (at.groupby("cliente", as_index=False)
                   .agg(pais=("pais", "first"), atenciones=("id", "count"),
                        horas=("horas", "sum"), fecha=("fecha", "min"),
                        soporte_24x7=("soporte_24x7", "first"), facturable=("facturable", "first"),
                        observaciones=("asunto", lambda s: "; ".join(s)))
                   .sort_values("horas", ascending=False))
    reinc = at[at.reincidencia][["cliente", "observacion", "ref", "asunto"]]

    return {
        "ini": ini, "fin": fin, "atenciones": at, "por_cliente": por_cliente, "reincidencias": reinc,
        "kpi": {
            "tickets": len(tickets),
            "correos": int((at.canal == "Correo").sum()),
            "internos": int((at.canal == "Interno").sum()),
            "cerrados": int(at.estado.isin(["Resuelto", "Cerrado"]).sum()),
            "total": len(at),
            "enc_na": int((sat == "N/A").sum()),
            "horas": float(at.horas.sum()),
            "prom_horas": float(at.horas.mean()) if len(at) else 0.0,
            "reincidencias": len(reinc),
            "enc_no_ofrecida": int((sat == "No ofrecida").sum()),
            "enc_ofrecida": int((sat == "Ofrecida").sum()),
            "enc_respondidas": resp, "enc_positivas": pos,
            "enc_negativas": int((sat == "Negativa").sum()),
            "enc_enviadas": resp + int((sat == "Ofrecida").sum()),
            # Satisfacción = encuestas contestadas / total de atenciones del periodo
            "satisfaccion_pct": (resp / len(at) * 100) if len(at) else None,
        },
    }


def _tabla(ws, fila, headers, rows, total=None):
    for j, h in enumerate(headers, 1):
        c = ws.cell(fila, j, h)
        c.fill, c.font, c.border = AZUL, Font(bold=True, color="FFFFFF"), BORDE
        c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
    for r in rows:
        fila += 1
        for j, v in enumerate(r, 1):
            c = ws.cell(fila, j, v)
            c.border, c.alignment = BORDE, Alignment(vertical="top", wrap_text=True)
    if total:
        fila += 1
        for j, v in enumerate(total, 1):
            c = ws.cell(fila, j, v)
            c.fill, c.font, c.border = GRIS, Font(bold=True), BORDE
    return fila + 2


def _titulo(ws, texto, sub):
    ws["A1"], ws["A2"] = texto, sub
    ws["A1"].font = Font(bold=True, size=14, color="1F3864")
    ws["A2"].font = Font(italic=True, color="666666")


def _anchos(ws, anchos):
    for i, w in enumerate(anchos, 1):
        ws.column_dimensions[get_column_letter(i)].width = w


def exportar_excel(d: dict, autor="Maricielo Alata - Julio Vargas") -> bytes:
    k, pc, at = d["kpi"], d["por_cliente"], d["atenciones"]
    periodo = f"Periodo: {d['ini']:%d/%m} - {d['fin']:%d/%m/%Y}"
    sino = lambda b: "Sí" if b else "No"
    wb = Workbook()

    ws = wb.active
    ws.title = "Resumen"
    _titulo(ws, f"Reporte Semanal de Tickets de Soporte - {autor}",
            f"{periodo} | Clientes: {', '.join(pc.cliente)}")
    sat_txt = (f"{k['enc_respondidas']}/{k['total']} contestadas"
               + (f" ({k['satisfaccion_pct']:.0f}%)" if k["satisfaccion_pct"] is not None else ""))
    fila = _tabla(ws, 4, ["Métrica solicitada", "Valor", "Detalle / Observación"], [
        ["1. Cantidad de tickets de la semana", k["tickets"], "Tickets en el sistema"],
        ["2. Cantidad de solicitudes vía correo", k["correos"], "Solicitudes vía correo soporte"],
        ["3. Tickets cerrados", k["cerrados"], f"Total de atenciones resueltas de {k['total']}"],
        ["4. Tiempo de respuesta / dedicación", f"~{k['horas']:g} horas totales",
         f"Dedicación estimada por atención. Promedio ~{k['prom_horas']:.1f} h/atención."],
        ["5. Reincidencia de tickets", f"{k['reincidencias']} casos",
         "; ".join(f"{r.cliente}: {r.observacion or r.asunto}" for r in d["reincidencias"].itertuples())],
        ["6. Encuesta de satisfacción", sat_txt,
         f"Enviadas: {k['enc_enviadas']}; respondidas: {k['enc_respondidas']} "
         f"({k['enc_positivas']} positivas, {k['enc_negativas']} negativas); "
         f"sin respuesta: {k['enc_ofrecida']}; no enviadas: {k['enc_no_ofrecida']}"],
    ])
    ws.cell(fila, 1, "Tickets/Solicitudes por cliente").font = Font(bold=True, size=12, color="1F3864")
    _tabla(ws, fila + 1, ["Cliente", "País", "Atenciones", "Fecha de atención", "Soporte 24x7",
                          "Facturable", "Observaciones"],
           [[r.cliente, r.pais, r.atenciones, r.fecha, sino(r.soporte_24x7), sino(r.facturable),
             r.observaciones] for r in pc.itertuples()],
           total=["TOTAL", "", k["total"]])
    _anchos(ws, [38, 22, 60, 16, 12, 12, 60])

    ws = wb.create_sheet("Tickets")
    _tabla(ws, 1, ["ID/Ref", "Fecha", "Hora", "Turno", "Cliente", "País", "Asunto / Caso", "Duración",
                   "Satisfacción", "Estado", "Enlace"],
           [[r.ref or f"Vía {r.canal}", r.fecha, r.hora, r.turno, r.cliente, r.pais, r.asunto,
             f"~{r.horas:g} horas", r.satisfaccion, r.estado, r.enlace] for r in at.itertuples()])
    _anchos(ws, [10, 12, 8, 8, 14, 8, 70, 12, 14, 12, 50])

    ws = wb.create_sheet("Encuesta")
    _titulo(ws, "Encuesta de Satisfacción - Tickets", periodo)
    f = _tabla(ws, 4, ["Índice de satisfacción", "Atenciones", "Significado"], [
        ["Positiva", k["enc_positivas"], "Encuesta contestada: positiva"],
        ["Negativa", k["enc_negativas"], "Encuesta contestada: negativa"],
        ["Ofrecida", k["enc_ofrecida"], "Enviada, sin respuesta"],
        ["No ofrecida", k["enc_no_ofrecida"], "Aún no enviada al cliente"],
        ["N/A", k["enc_na"], "Sin encuesta (correo o interno)"]],
        total=["TOTAL", k["total"]])
    pct = f"{k['satisfaccion_pct']:.0f}%" if k["satisfaccion_pct"] is not None else "-"
    _tabla(ws, f, ["Indicador", "Valor"], [["Encuestas enviadas", k["enc_enviadas"]],
           ["Encuestas contestadas", k["enc_respondidas"]],
           ["Positivas", k["enc_positivas"]], ["Negativas", k["enc_negativas"]],
           ["Satisfacción (contestadas/total de atenciones)",
            f"{pct} ({k['enc_respondidas']}/{k['total']})"]])
    _anchos(ws, [36, 10, 50])

    ws = wb.create_sheet("Dedicacion")
    _titulo(ws, "Dedicación estimada por cliente", "Horas estimadas por atención. Base para bolsa de horas.")
    _tabla(ws, 4, ["Cliente", "Atenciones", "Horas estimadas"],
           [[r.cliente, r.atenciones, f"{r.horas:.1f} h"] for r in pc.itertuples()],
           total=["TOTAL", k["total"], f"{k['horas']:.1f} h"])
    _anchos(ws, [24, 12, 16])

    ws = wb.create_sheet("Reincidencia")
    _titulo(ws, "Reincidencia de Tickets", "Mismo cliente con el mismo tema repetido en la semana.")
    _tabla(ws, 4, ["Cliente", "Tema recurrente", "Ticket"],
           [[r.cliente, r.observacion or r.asunto, r.ref] for r in d["reincidencias"].itertuples()])
    _anchos(ws, [20, 60, 10])

    war = db.get_war()
    ws = wb.create_sheet("WAR")
    _titulo(ws, "Reporte Ejecuciones del WAR", f"Tablero de Control de Seguimiento - {periodo}")
    _tabla(ws, 4, ["ID", "Cliente", "P1-P2: Carta & Aprob.", "P3-P4: Accesos & WAR", "P5: Informe",
                   "P6-P8: Remediación", "Riesgos / Observaciones"],
           [[i + 1, *r] for i, r in enumerate(war[db.WAR_COLS].itertuples(index=False))])
    _anchos(ws, [5, 28, 16, 16, 14, 16, 90])

    buf = BytesIO()
    wb.save(buf)
    return buf.getvalue()


def nombre_archivo(ini, fin):
    return f"Reporte_Soporte_{ini:%Y%m%d}_{fin:%Y%m%d}.xlsx"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--fecha", help="AAAA-MM-DD dentro de la semana (por defecto: semana pasada)")
    a = ap.parse_args()
    ref = date.fromisoformat(a.fecha) if a.fecha else date.today() - timedelta(days=7)
    ini, fin = db.semana_de(ref)
    SALIDA.mkdir(exist_ok=True)
    out = SALIDA / nombre_archivo(ini, fin)
    out.write_bytes(exportar_excel(calcular(ini, fin)))
    print(f"Reporte generado: {out}")
