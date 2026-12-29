import anc
import generals
from datetime import datetime
import time
import sys
import platform

def evitar_suspension():
    """Evita suspensión en Windows; en macOS/Linux solo informa."""
    if platform.system() == "Windows":
        try:
            import ctypes
            ES_CONTINUOUS = 0x80000000
            ES_SYSTEM_REQUIRED = 0x00000002
            ES_DISPLAY_REQUIRED = 0x00000002
            print("Activando modo insomnio (Windows)...")
            ctypes.windll.kernel32.SetThreadExecutionState(
                ES_CONTINUOUS | ES_SYSTEM_REQUIRED | ES_DISPLAY_REQUIRED
            )
        except Exception as e:
            print(f"No se pudo activar modo insomnio: {e}")
    else:
        print("Modo insomnio no aplica en este SO (continúa normal).")

def permitir_suspension():
    """Restaura suspensión en Windows."""
    if platform.system() == "Windows":
        try:
            import ctypes
            ES_CONTINUOUS = 0x80000000
            ctypes.windll.kernel32.SetThreadExecutionState(ES_CONTINUOUS)
        except Exception:
            pass

SITIOS_LATAM = {
    "CL": {
        "url": "https://www.latamairlines.com/cl/es",
        "moneda": "CLP",
        "csv": "extraccion_latam.csv",
        "csv_equipaje": "equipaje_latam.csv",
    },
    "PE": {
        "url": "https://www.latamairlines.com/pe/es",
        "moneda": "USD",
        "csv": "extraccion_latam_pe.csv",
        "csv_equipaje": "equipaje_latam_pe.csv",
    },
}


def pedir_datos_usuario():
    """Menú interactivo en consola para configurar la búsqueda."""
    print("=" * 60)
    print("LATAM SCRAPER - CONFIGURACIÓN DE BÚSQUEDA")
    print("=" * 60)

    sitio = input("0. Sitio LATAM (CL = Chile CLP / PE = Perú USD) [Enter para CL]: ").upper().strip()
    if sitio not in SITIOS_LATAM:
        sitio = "CL"
    cfg_sitio = SITIOS_LATAM[sitio]

    str_origenes = input("1. Ingrese el/los Orígenes (separados por coma, ej: SCL, IQQ o LIM): ").upper().replace(" ", "")
    origenes = str_origenes.split(",")

    str_destinos = input("2. Ingrese el/los Destinos (separados por coma, ej: BBA, ZAL o CUZ, AQP): ").upper().replace(" ", "")
    destinos = str_destinos.split(",")

    if len(origenes) > 1 and len(destinos) > 1:
        print("Error: No puedes poner múltiples orígenes y múltiples destinos a la vez.")
        sys.exit(1)

    print("\n3. Ingrese las fechas exactas a buscar.")
    str_fechas = input("Formato DD/MM/YYYY, separadas por coma (ej: 27/03/2026, 04/04/2026): ")

    fechas_a_buscar = []
    try:
        for fecha_str in str_fechas.split(","):
            fecha_limpia = fecha_str.strip()
            fecha_obj = datetime.strptime(fecha_limpia, "%d/%m/%Y").date()
            fechas_a_buscar.append(fecha_obj)
    except ValueError:
        print("Error: Formato de fecha incorrecto. Asegúrate de usar DD/MM/YYYY.")
        sys.exit(1)

    print("\n4. Filtro de vuelos (Todos / Directos / Boteados)")
    modalidad = input("Deja en blanco para 'Todos': ").capitalize().strip()
    if not modalidad:
        modalidad = "Todos"

    print("\n5. Modo de extracción:")
    print("   1 = Solo Tarifas / Bundles (Basic, Light_Delta, Full_Delta) [más rápido]")
    print("   2 = Tarifas + Equipaje (agrega Carry_On y Maleta_23kg desde el checkout)")
    modo_in = input("Elige 1 o 2 [Enter para 1]: ").strip()
    modo = "EQUIPAJE" if modo_in == "2" else "BUNDLES"

    heur_in = input("\n6. ¿Usar heurística de velocidad? (S = Sí / N = No, revisa todos) [Enter para S]: ").upper().strip()
    usar_heuristica = heur_in != "N"

    csv_salida = cfg_sitio["csv_equipaje"] if modo == "EQUIPAJE" else cfg_sitio["csv"]

    print("\n" + "=" * 60)
    print("RESUMEN DE LA BÚSQUEDA")
    print(f"Sitio: {sitio} ({cfg_sitio['url']}) | Moneda: {cfg_sitio['moneda']}")
    print(f"Modo: {'Tarifas + Equipaje (Carry-On / Maleta 23kg)' if modo == 'EQUIPAJE' else 'Solo Tarifas / Bundles'}")
    print(f"Rutas: {origenes} -> {destinos}")
    print(f"Fechas: {[f.strftime('%d/%m/%Y') for f in fechas_a_buscar]}")
    print(f"Filtro: {modalidad} | Heurística: {'ON' if usar_heuristica else 'OFF'}")
    print(f"Archivo salida: {csv_salida}")
    print("=" * 60 + "\n")

    return origenes, destinos, fechas_a_buscar, modalidad, cfg_sitio, modo, usar_heuristica, csv_salida


## DOM CL SCL: ["ANF","ARI","BBA","CCP","CJC","CPO","IQQ","LSC","MHC","PMC","PNT","PUQ","ZAL","ZCO","ZOS"]
## Regional: ["ANF","CJC","IQQ","LSC"]
## Regional 2: ["PMC","BBA","PNT","PUQ"]
if __name__ == "__main__":
    evitar_suspension()

    origenes, destinos, fechas_a_buscar, modalidad, cfg_sitio, modo, usar_heuristica, csv_filename = pedir_datos_usuario()
    base_url = cfg_sitio["url"]
    moneda = cfg_sitio["moneda"]

    tiempo_inicio = time.time()
    print("Iniciando el navegador...")
    driver, wait = generals.iniciarDriver(base_url)

    def _ejecutar_ruta(origen, destino):
        if modo == "EQUIPAJE":
            res = anc.getFlightBaggagePrices(
                driver, wait, origen, destino, fechas_a_buscar, modalidad,
                base_url=base_url, moneda=moneda, usar_heuristica=usar_heuristica,
            )
            anc.exportar_equipaje_a_csv(res, origen, destino, csv_filename, modalidad, moneda=moneda)
        else:
            res = anc.getFlightBrandPrices(
                driver, wait, origen, destino, fechas_a_buscar, modalidad,
                base_url=base_url, moneda=moneda, usar_heuristica=usar_heuristica,
            )
            anc.exportar_a_csv(res, origen, destino, csv_filename, modalidad, moneda=moneda)

    try:
        if len(origenes) == 1 and len(destinos) >= 1:
            origen = origenes[0]
            for i, destino in enumerate(destinos):
                print(f"\n{'=' * 60}")
                print(f"INICIANDO RUTA: {origen} -> {destino} ({i + 1} de {len(destinos)})")
                print(f"{'=' * 60}\n")

                _ejecutar_ruta(origen, destino)

                if i < len(destinos) - 1:
                    print(f"Ruta {origen}-{destino} terminada. Continuando con siguiente ruta...")

        elif len(origenes) > 1 and len(destinos) == 1:
            destino = destinos[0]
            for i, origen in enumerate(origenes):
                print(f"\n{'=' * 60}")
                print(f"INICIANDO RUTA: {origen} -> {destino} ({i + 1} de {len(origenes)})")
                print(f"{'=' * 60}\n")

                _ejecutar_ruta(origen, destino)

                if i < len(origenes) - 1:
                    print(f"Ruta {origen}-{destino} terminada. Continuando con siguiente ruta...")

    except Exception as e:
        print(f"Error en el bloque principal: {e}")

    finally:
        print("Cerrando el navegador...")
        try:
            driver.quit()
        except Exception:
            pass
        permitir_suspension()

        tiempo_fin = time.time()
        duracion_total = tiempo_fin - tiempo_inicio
        horas = int(duracion_total // 3600)
        minutos = int((duracion_total % 3600) // 60)
        segundos = int(duracion_total % 60)

        print("\n" + "=" * 60)
        print("EJECUCIÓN FINALIZADA")
        print(f"Tiempo total: {horas} horas, {minutos} minutos, {segundos} segundos.")
        print("=" * 60 + "\n")
