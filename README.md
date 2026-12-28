# BundleScrapper (LATAM Airlines Fare Scraper)

Scraper en Python (Selenium + `undetected-chromedriver`) para extraer tarifas por familia/bundle (**Basic**, **Light_Delta** y **Full_Delta**) desde los sitios de **LATAM Airlines Chile (`CLP`)** y **LATAM Airlines Perú (`USD`)**, exportando los resultados a CSV listo para Excel.

## Estructura del proyecto

| Archivo | Descripción |
| --- | --- |
| `scrapper.py` | Punto de entrada interactivo por consola (menú para elegir sitio, rutas, fechas y filtro). |
| `anc.py` | Orquestación por fechas (`getFlightBrandPrices`), extracción de bundles (`extraer_precios_brands`) y exportación a CSV (`exportar_a_csv`). |
| `price.py` | Parseo de tarjetas de vuelo (hora de salida, precio base, escalas) y tarifas de bundles (`Basic`, `Light`, `Full`). |
| `generals.py` | Inicialización de Chrome con detección automática de versión, llenado del buscador, cierre de popups/cookies y normalización de precios (`CLP`/`USD`). |
| `smoke_test.py` | Prueba rápida no interactiva (1 ruta y 1 fecha: `SCL -> CCP`) para verificar que los selectores funcionan. |
| `requirements.txt` | Dependencias de Python del proyecto. |

## Requisitos previos

- **Python 3.9 o superior**
- **Google Chrome** instalado (el script detecta automáticamente la versión mayor instalada en macOS, Windows y Linux)
- Conexión a internet estable

> **Nota para Python 3.12+:** `undetected-chromedriver==3.5.5` requiere el módulo `distutils`. Si al ejecutar ves `ModuleNotFoundError: No module named 'distutils'`, instala `setuptools`:
> ```bash
> pip install setuptools
> ```

## Instalación

1. Clona el repositorio y entra a la carpeta:
   ```bash
   git clone https://github.com/scagender/BundleScrapper.git
   cd BundleScrapper
   ```

2. Crea y activa un entorno virtual (recomendado):

   **macOS / Linux:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   **Windows (PowerShell):**
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```

3. Instala las dependencias:
   ```bash
   pip install -r requirements.txt
   ```

## Uso

### 1. Modo interactivo (recomendado)

Ejecuta el script principal:

```bash
python scrapper.py
```

El menú te pedirá los siguientes parámetros:
1. **Sitio LATAM:** `CL` (Chile en `CLP`, guarda en `extraccion_latam.csv`) o `PE` (Perú en `USD`, guarda en `extraccion_latam_pe.csv`).
2. **Orígenes:** uno o más códigos IATA separados por coma (ej. `SCL` o `LIM`).
3. **Destinos:** uno o más códigos IATA separados por coma (ej. `FLN`, `PIU`, `CUZ, AQP`). *(No se permiten múltiples orígenes y múltiples destinos al mismo tiempo).*
4. **Fechas:** formato `DD/MM/YYYY` separadas por coma (ej. `29/12/2026, 30/12/2026`).
5. **Filtro de vuelos:** `Todos` (por defecto), `Directos` (`Escalas = 0`) o `Boteados` (`Escalas > 0`).

### 2. Uso programático (control de heurística y rangos de fechas)

Por defecto, `anc.getFlightBrandPrices` aplica una **heurística de similitud de precio** (`usar_heuristica=True`) que omite expandir vuelos cuyo precio base esté dentro de **8.000 CLP** (Chile) o **10 USD** (Perú) respecto a otro vuelo ya analizado el mismo día.

Si necesitas extraer **todos** los vuelos sin omitir ninguno, pasa `usar_heuristica=False`:

```python
from datetime import date, timedelta
import anc
import generals

base_url = "https://www.latamairlines.com/pe/es"  # o "/cl/es" para Chile (CLP)
moneda = "USD"                                    # o "CLP"
fechas = [date(2026, 12, 29) + timedelta(days=i) for i in range(5)]

driver, wait = generals.iniciarDriver(base_url)
try:
    resultados = anc.getFlightBrandPrices(
        driver,
        wait,
        origin="LIM",
        destiny="PIU",
        fechas_objetivo=fechas,
        tipo_vuelo="Directos",
        base_url=base_url,
        moneda=moneda,
        usar_heuristica=False,
    )
    anc.exportar_a_csv(
        resultados,
        origin="LIM",
        destiny="PIU",
        filename="vuelos_pe_lim_piu.csv",
        tipo_vuelo="Directos",
        moneda=moneda,
    )
finally:
    driver.quit()
```

### 3. Smoke test (verificación rápida)

Para confirmar que Chrome y los selectores de LATAM responden correctamente en tu equipo:

```bash
python smoke_test.py
```

Si todo funciona, generará `smoke_extraccion_latam.csv` e imprimirá `SMOKE OK`.

## Formato del CSV de salida

El archivo usa **punto y coma (`;`)** como delimitador y codificación **UTF-8**. En moneda `USD` utiliza coma decimal (`,`) para abrirse directamente en Excel en español.

| Columna | Descripción |
| --- | --- |
| `Ruta` | Par origen-destino (ej. `LIM-PIU`, `SCL-FLN`). |
| `Fecha_Extraccion` | Fecha en que se ejecutó el scraper (`YYYY-MM-DD`). |
| `Fecha_Vuelo` | Fecha real del vuelo (`YYYY-MM-DD`). |
| `Hora_Salida` | Hora de salida en formato `HH:MM`. |
| `Escalas` | Cantidad de escalas (`0` para directos). |
| `Basic` | Precio base de la tarifa **Basic**. |
| `Light_Delta` | Diferencial de precio para subir a **Light** respecto a Basic. |
| `Full_Delta` | Diferencial de precio para subir a **Full** respecto a Basic. |
| `Modalidad` | Filtro aplicado (`Todos`, `Directos` o `Boteados`). |
| `Moneda` | `CLP` o `USD`. |

## Notas y solución de problemas

- **Ventana de Chrome visible:** El navegador se abre en modo normal (no headless) para reducir bloqueos anti-bot; evita interactuar con la ventana mientras corre.
- **Suspensión del equipo:** En Windows el script evita la suspensión automáticamente. En macOS puedes ejecutarlo con `caffeinate -dims python3 scrapper.py` para corridas largas.
- **Timeouts puntuales:** Entre cada fecha se limpian cookies, `localStorage` y `sessionStorage` para prevenir bloqueos de sesión. Si LATAM presenta carga inestable en una fecha específica, conviene reintentar esa fecha individualmente.
