"""Smoke test no interactivo: 1 ruta, 1 fecha."""
import anc
import generals
from datetime import date
import os
import csv
import time

ORIGIN = "SCL"
DESTINY = "CCP"
FECHA = date(2027, 3, 15)
MODALIDAD = "Todos"
CSV_FILE = "smoke_extraccion_latam.csv"


def main():
    if os.path.exists(CSV_FILE):
        os.remove(CSV_FILE)

    print("Smoke test LATAM: SCL -> CCP | 15/03/2027")
    driver, wait = generals.iniciarDriver("https://www.latamairlines.com/cl/es")
    try:
        res = anc.getFlightBrandPrices(driver, wait, ORIGIN, DESTINY, [FECHA], MODALIDAD)
        anc.exportar_a_csv(res, ORIGIN, DESTINY, CSV_FILE, MODALIDAD)
    finally:
        try:
            driver.quit()
        except Exception:
            pass

    if not os.path.exists(CSV_FILE):
        raise SystemExit("FAIL: no se creó el CSV")

    with open(CSV_FILE, newline="", encoding="utf-8") as f:
        rows = list(csv.DictReader(f, delimiter=";"))

    print(f"Filas en CSV: {len(rows)}")
    if not rows:
        raise SystemExit("FAIL: CSV vacío (posible sin vuelos o selectores rotos)")

    required = ["Basic", "Light_Delta", "Full_Delta", "Hora_Salida"]
    for row in rows:
        for col in required:
            if col not in row:
                raise SystemExit(f"FAIL: falta columna {col}")
        print(
            f"  {row['Hora_Salida']} "
            f"Basic={row['Basic']} Light+={row['Light_Delta']} Full+={row['Full_Delta']}"
        )

    # Al menos una fila con Basic > 0
    if not any(str(r.get("Basic", "0")).replace(".", "").isdigit() and float(r["Basic"] or 0) > 0 for r in rows):
        raise SystemExit("FAIL: ninguna fila con Basic > 0")

    print("SMOKE OK")


if __name__ == "__main__":
    main()
