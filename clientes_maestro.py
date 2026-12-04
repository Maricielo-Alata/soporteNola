"""Maestro de clientes: contratos + directorio de contactos (nov-2026).

'nombre' es el nombre corto usado en tickets y WAR. Ejecutar:  python clientes_maestro.py
Actualiza datos de contrato; no modifica 'facturable' ni borra clientes agregados a mano.
"""
import db

S, C = "Sandra Yepez", "Carolina Palacios"
CAMPOS = ["nombre", "razon_social", "ruc", "pais", "inicio", "fin", "nivel", "soporte_24x7",
          "bolsa_horas", "req_mes", "plataformas", "responsable", "contacto", "obs"]

# nombre, razón social, RUC/NIT, país, inicio, fin, nivel, 24x7, bolsa h, req/mes, plataformas (fee), responsable, contacto soporte, observación
DATOS = [
    ("Worcket", "Worcket Perú S.A.C.", "20609660121", "Perú", "2024-08-01", "2025-07-31", "Básico", 0, None, None, "(sin plataforma) 7%", None, None, "No incluye soporte 24/7"),
    ("Woala - Lausapp", "Woala S.A.C", "20606346507", "Perú", "2023-08-16", "2025-08-16", "Básico", 0, 5, None, "AWS 3%", S, "renzo@lausapp.com", "Contrato: no incluye 24/7. Directorio (Lausapp): 5 hrs bolsa"),
    ("Enotria", "Enotria S.A", "20100117526", "Perú", "2023-03-01", "2024-03-01", "Nivel 1", 1, None, None, "AWS 5%", S, "palegria@enotria.pe; infraestructurati@enotria.pe", "Soporte 24/7"),
    ("E2I", "E2I S.A.C", "20601032075", "Perú", "2022-09-30", "2023-09-30", "Básico", 0, None, None, "AWS 10%", S, "gcarpio@e2i.tech", "No incluye soporte 24/7"),
    ("Divemotor", "Diveimport S.A", "20502797230", "Perú", "2022-03-01", "2024-03-01", "Nivel 1", 0, None, 5, "AWS 7%", S, "soporteinfraestructura@divemotor.com.pe", "5 requerimientos al mes"),
    ("Cuida", "Cuida Digital S.A.C", "20607030635", "Perú", "2026-06-21", "2027-06-20", "Básico", 0, None, None, "Workspace 0%, Google ADS 7%, GCP 0%, CloudTalk 0%", S, "alexei.ludena@cuida.pe", "No incluye soporte 24/7"),
    ("Revenue", "Revenue Digital Solutions S.A.C", "20606533528", "Perú", "2025-05-30", "2027-05-30", "Básico", 0, None, None, "LinkedIn, Facebook, TikTok, Google ADS 10%", S, "jesus@revenue.com.pe", "No incluye soporte 24/7"),
    ("Finandina", "Banco Finandina S.A BIC", "860.051.894-6", "Colombia", "2025-06-20", "2028-06-20", "Básico", 0, None, None, "Varios 0%", S, "mauricio.quiroga@bancofinandina.com; wilmer.rodriguezs@bancofinandina.com", "No incluye soporte 24/7. No requiere OC"),
    ("Pandas", "Pandas App S.A.S", "901.550.264-5", "Colombia", "2023-08-01", "2024-07-31", "Básico", 0, None, None, "AWS 0%", None, None, "No incluye soporte 24/7"),
    ("La Positiva", "La Positiva Seguros y Reaseguros S.A.A", "20100210909", "Perú", "2024-11-14", "2027-11-13", "Básico", 0, None, None, "NN 25%", None, None, "No incluye soporte 24/7"),
    ("Rimac", "Rimac Seguros y Reaseguros", "20100041953", "Perú", "2023-12-27", "2025-12-30", "Básico", 0, None, None, "NN 25%", None, None, "No incluye soporte 24/7"),
    ("Neohm", "Neohm S.A.C", "20608013360", "Perú", "2025-10-24", "2027-10-23", "Básico", 0, None, None, "NN 3%", None, None, "Bolsa de horas (cantidad no indicada)"),
    ("Amarilo", "Amarilo S.A.S", "800.185.295-1", "Colombia", None, None, None, 0, None, None, "CloudTalk 0%", S, "emil.eljadue@amarilo.com", None),
    ("Sintad", "SINTAD S.A.C", "20414485554", "Perú", "2026-05-26", "2027-05-25", "Básico", 1, None, None, "AWS 3%", S, "evaldez@sintad.pe", "Soporte 24/7"),
    ("Solera", "SOLERA", "20508720174", "Perú", "2026-02-02", "2027-02-01", "Básico", 1, None, None, "AWS 3%", S, "jdiaz@solera.pe; lguerreros@guerreros.pe", "Soporte 24/7"),
    ("SMI", "San Miguel Industrias", "20605369309", "Perú", "2025-11-26", "2027-11-25", "Básico", 1, None, None, "AWS 0%", S, "gcanchari@smi.com.pe", "Soporte 24/7"),
    ("Prestamype", "TANDIA", "20606335670", "Perú", "2025-02-25", "2028-02-25", "Básico", 1, None, None, "MarketPlace 3%, AWS 0%", S, "gestion_ti@prestamype.com", "Soporte 24/7. No requiere OC"),
    ("Overall", "Overall TRADE DEVELOPMENT S.A.C.", "20543919510", "Perú", "2026-08-26", "2027-08-25", "Nivel 1", 1, None, None, "MarketPlace 7%, AWS 3%", S, "lmonge@overall.com.pe", "Soporte 24/7"),
    ("Netzun", "Netzun S.A.", "20600633784", "Perú", "2024-09-05", "2025-09-04", "Básico", 1, None, None, "AWS 7%", S, "alberto@netzun.com", "Soporte 24/7"),
    ("Lavoro", "Obiettivo Lavoro Los Andes S.A.C", "20454422504", "Perú", "2024-08-16", "2025-08-16", "Básico", 0, None, None, "AWS 5%", S, "omarali@lavoroperu.pe; infraestructurati@lavoroperu.pe", "No incluye soporte 24/7"),
    ("FutureLab", "Future Concept S.A.C", "20604472947", "Perú", "2026-01-30", "2027-01-30", "Básico", 0, None, None, "AWS 3%", S, "administracion@futurelab.la; mariela@futurelab.la", "No incluye soporte 24/7"),
    ("Agents 4 Future", "Agents4 Future S.A.C", "20611795972", "Perú", "2026-01-30", "2027-01-30", "Básico", 0, None, None, "AWS 3%", S, "jferro@a4f.ai; andrea@a4f.ai", "No incluye soporte 24/7"),
    ("Liderman", "JV Resguardo", "20100901481", "Perú", "2026-05-18", "2027-05-17", "Básico", 0, 20, None, "AWS 5%", S, "jyancachajlla@liderman.com.pe", "Soporte de bolsa de 20 horas"),
    ("Pesquera Diamante", "Pesquera Diamante", "PENDIENTE", "Perú", None, None, None, 0, None, None, "AWS 0%", S, "vmatheus@diamante.com.pe", None),
    ("Oltursa", "Oltursa S.A", "20135414931", "Perú", "2026-10-04", "2027-10-04", "Básico", 0, None, None, "AWS 3%", None, None, "No incluye soporte 24/7"),
    ("Mercantil Seguros Santa Cruz", "Mercantil", "399309026", "Bolivia", "2026-11-01", "2027-11-01", "Básico", 0, None, None, "AWS 13%", S, "rcardona@segurosmsc.com", "No incluye soporte 24/7"),
    ("IGB", "IGB", None, "Colombia", "2025-12-22", "2027-12-22", "Básico", 1, None, None, "AWS 5%", S, "sistemas@igbcolombia.com", "Soporte 24/7"),
    ("Cosmovision", "Cosmovision", "800063563-7", "Colombia", "2025-12-26", "2026-12-26", "Básico", 1, 5, None, "AWS 0%, MarketPlace 7%", C, "fredy.salazar@coosmovision.com", "Contrato: 24/7. Directorio: 5 hrs bolsa"),
    # Solo en el directorio de contactos (sin datos de contrato)
    ("Alfred", None, None, "Colombia", None, None, None, 0, 5, None, None, "Joaquin Tobar", "jcarrillo@alfred.co; malvarez@alfred.co", "5 hrs bolsa de horas"),
    ("Belcorp", None, None, "Perú", None, None, None, 0, None, None, None, S, "valeriabardales@belcorp.biz", None),
    ("Banco Efectiva", None, None, "Perú", None, None, None, 0, None, None, None, S, "lrodas@efectiva.com.pe", None),
    ("Inmel", None, None, "Colombia", None, None, None, 0, None, None, None, C, "carlos.carrascal@inmel.co", None),
    ("AFP Integra Sura", None, None, "Perú", None, None, None, 0, None, None, None, S, "andre.vivast@sura.pe", None),
    ("Interbank", None, None, "Perú", None, None, None, 0, None, None, None, "Enrique Hernandez", "rvalles@intercorp.com.pe", None),
    ("BanBif", None, None, "Perú", None, None, None, 0, None, None, None, S, None, None),
    ("La Razón", None, None, "Bolivia", None, None, None, 0, 5, None, None, S, "cpradel@gpp.com.bo", "5 hrs bolsa de horas"),
    ("Cormudesi", None, None, "Chile", None, None, None, 0, None, None, None, S, "juan.flores@cormudesi.cl; nelson.araya@cormudesi.cl", None),
    ("Autored", None, None, "Perú", None, None, None, 0, None, None, None, C, "lguerreros@autored.cl; dalevy@autored.cl", None),
]

if __name__ == "__main__":
    db.cargar_maestro([dict(zip(CAMPOS, fila)) for fila in DATOS])
    print(f"{len(DATOS)} clientes cargados/actualizados")
