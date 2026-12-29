# BundleScrapper (Extractor de Tarifas y Equipaje LATAM Airlines)

Herramienta en Python para extraer automáticamente los precios de vuelos, sus familias tarifarias (**Basic**, **Light_Delta** y **Full_Delta**) y, opcionalmente, los precios de equipaje adicional (**Carry_On** y **Maleta_23kg**) desde **LATAM Airlines Chile (`CLP`)** y **LATAM Airlines Perú (`USD`)**, guardando todo en un archivo `.csv` listo para abrir en Excel.

---

## Requisitos previos (solo la primera vez)

Antes de empezar, asegúrate de tener instalado en tu computador:

1. **Google Chrome** (el navegador normal, actualizado).
2. **Python 3.9 o superior** — puedes descargarlo desde https://www.python.org/downloads/.
   - **Importante en Windows:** durante la instalación de Python, marca la casilla **"Add Python to PATH"** antes de hacer clic en *Install Now*.

---

## Instalación (solo la primera vez)

Abre una terminal (**Terminal** en Mac o **PowerShell** en Windows) y ejecuta estos comandos uno por uno:

1. **Descarga el proyecto y entra a la carpeta:**
   ```bash
   git clone https://github.com/scagender/BundleScrapper.git
   cd BundleScrapper
   ```

2. **Crea y activa el entorno virtual:**

   **En Mac / Linux:**
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   ```

   **En Windows (PowerShell):**
   ```powershell
   python -m venv .venv
   .venv\Scripts\Activate.ps1
   ```
   *(Si Windows muestra un error de permisos al activar `.venv`, ejecuta primero `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`, confirma con `S` y repite el comando anterior).*

3. **Instala las librerías necesarias:**
   ```bash
   pip install -r requirements.txt
   ```

> **Si usas Python 3.12 o superior:** ejecuta también `pip install setuptools` (evita el error `No module named 'distutils'` al abrir Chrome).

---

## Cómo ejecutar el programa paso a paso

Cada vez que quieras extraer precios:

1. Abre la terminal dentro de la carpeta `BundleScrapper`.
2. Activa el entorno virtual:
   - **Mac / Linux:** `source .venv/bin/activate`
   - **Windows:** `.venv\Scripts\Activate.ps1`
3. Ejecuta el programa:
   - **Mac / Linux:** `python3 scrapper.py`
   - **Windows:** `python scrapper.py`

El programa te hará **7 preguntas en pantalla** (la mayoría con opción por defecto al presionar **Enter**). Escribe tu respuesta en cada línea y presiona **Enter**.

---

## Ejemplos exactos de qué escribir en el menú

### Ejemplo 1: Solo Tarifas / Bundles en Chile (`CL`, pesos chilenos)

Supongamos que quieres buscar vuelos **directos** desde **Santiago (`SCL`)** hacia **Concepción (`CCP`)** y **Puerto Montt (`PMC`)** para el **15 y 16 de enero de 2027**.

En la pantalla verás esto (lo marcado con `◀──` es lo que debes escribir antes de presionar Enter):

```text
============================================================
LATAM SCRAPER - CONFIGURACIÓN DE BÚSQUEDA
============================================================
0. Sitio LATAM (CL = Chile CLP / PE = Perú USD) [Enter para CL]: CL                       ◀── escribe CL (o solo presiona Enter)
1. Ingrese el/los Orígenes (separados por coma, ej: SCL, IQQ o LIM): SCL                  ◀── código de 3 letras del origen
2. Ingrese el/los Destinos (separados por coma, ej: BBA, ZAL o CUZ, AQP): CCP, PMC        ◀── destinos separados por coma

3. Ingrese las fechas exactas a buscar.
Formato DD/MM/YYYY, separadas por coma (ej: 27/03/2026, 04/04/2026): 15/01/2027, 16/01/2027  ◀── fechas DD/MM/AAAA con coma

4. Filtro de vuelos (Todos / Directos / Boteados)
Deja en blanco para 'Todos': Directos                                                     ◀── escribe Directos, Boteados o deja vacío

5. Modo de extracción:
   1 = Solo Tarifas / Bundles (Basic, Light_Delta, Full_Delta) [más rápido]
   2 = Tarifas + Equipaje (agrega Carry_On y Maleta_23kg desde el checkout)
Elige 1 o 2 [Enter para 1]: 1                                                             ◀── 1 (o Enter) para solo tarifas

6. ¿Usar heurística de velocidad? (S = Sí / N = No, revisa todos) [Enter para S]: S       ◀── S para rápido, N para revisar todos
```

Luego el programa mostrará un resumen para confirmar y abrirá Google Chrome automáticamente:

```text
============================================================
RESUMEN DE LA BÚSQUEDA
Sitio: CL (https://www.latamairlines.com/cl/es) | Moneda: CLP
Modo: Solo Tarifas / Bundles
Rutas: ['SCL'] -> ['CCP', 'PMC']
Fechas: ['15/01/2027', '16/01/2027']
Filtro: Directos | Heurística: ON
Archivo salida: extraccion_latam.csv
============================================================
```

### Ejemplo 2: Vuelos en Perú (`PE`, dólares USD)

Para buscar vuelos **directos** de **Lima (`LIM`)** a **Piura (`PIU`)** para el **29, 30 y 31 de diciembre de 2026**:

```text
0. Sitio LATAM (CL = Chile CLP / PE = Perú USD) [Enter para CL]: PE
1. Ingrese el/los Orígenes (separados por coma, ej: SCL, IQQ o LIM): LIM
2. Ingrese el/los Destinos (separados por coma, ej: BBA, ZAL o CUZ, AQP): PIU

3. Ingrese las fechas exactas a buscar.
Formato DD/MM/YYYY, separadas por coma (ej: 27/03/2026, 04/04/2026): 29/12/2026, 30/12/2026, 31/12/2026

4. Filtro de vuelos (Todos / Directos / Boteados)
Deja en blanco para 'Todos': Directos

5. Modo de extracción:
   1 = Solo Tarifas / Bundles (Basic, Light_Delta, Full_Delta) [más rápido]
   2 = Tarifas + Equipaje (agrega Carry_On y Maleta_23kg desde el checkout)
Elige 1 o 2 [Enter para 1]: 1

6. ¿Usar heurística de velocidad? (S = Sí / N = No, revisa todos) [Enter para S]: N
```

Los resultados se guardarán automáticamente en `extraccion_latam_pe.csv`.

### Ejemplo 3: Tarifas + Equipaje (`Carry_On` y `Maleta_23kg`)

Este modo selecciona la tarifa **Basic** de cada vuelo, avanza automáticamente por el checkout (saltando la selección de asientos), lee en la tienda de LATAM los valores de **Equipaje de mano (`Carry_On`)** y **Maleta facturada de 23 kg (`Maleta_23kg`)**, y limpia la sesión/carrito antes de pasar al siguiente vuelo.

Para extraer todos los vuelos **directos** de **Santiago (`SCL`)** a **Calama (`CJC`)** del **29/12/2026 al 01/01/2027** sin heurística:

```text
0. Sitio LATAM (CL = Chile CLP / PE = Perú USD) [Enter para CL]: CL
1. Ingrese el/los Orígenes (separados por coma, ej: SCL, IQQ o LIM): SCL
2. Ingrese el/los Destinos (separados por coma, ej: BBA, ZAL o CUZ, AQP): CJC

3. Ingrese las fechas exactas a buscar.
Formato DD/MM/YYYY, separadas por coma (ej: 27/03/2026, 04/04/2026): 29/12/2026, 30/12/2026, 31/12/2026, 01/01/2027

4. Filtro de vuelos (Todos / Directos / Boteados)
Deja en blanco para 'Todos': Directos

5. Modo de extracción:
   1 = Solo Tarifas / Bundles (Basic, Light_Delta, Full_Delta) [más rápido]
   2 = Tarifas + Equipaje (agrega Carry_On y Maleta_23kg desde el checkout)
Elige 1 o 2 [Enter para 1]: 2

6. ¿Usar heurística de velocidad? (S = Sí / N = No, revisa todos) [Enter para S]: N
```

Los resultados se guardarán en `equipaje_latam.csv` (o `equipaje_latam_pe.csv` si elegiste `PE`), incluyendo tanto los saltos tarifarios (`Basic`, `Light_Delta`, `Full_Delta`) como `Carry_On` y `Maleta_23kg`.

> **Tiempo estimado en modo Equipaje:** como el navegador entra al checkout por cada vuelo, demora ~30–40 segundos por vuelo (aprox. 5–6 minutos por día con ~10 vuelos directos). Si quieres acelerar búsquedas largas, deja la heurística en `S`.

---

## Reglas importantes para responder el menú (evita errores)

- **Códigos de aeropuerto (IATA):** siempre son **3 letras** (da igual mayúsculas o minúsculas). Algunos ejemplos comunes:
  - **Chile:** `SCL` (Santiago), `ANF` (Antofagasta), `IQQ` (Iquique), `CJC` (Calama), `LSC` (La Serena), `CCP` (Concepción), `ZCO` (Temuco), `ZAL` (Valdivia), `PMC` (Puerto Montt), `BBA` (Balmaceda), `PUQ` (Punta Arenas).
  - **Perú:** `LIM` (Lima), `PIU` (Piura), `CUZ` (Cusco), `AQP` (Arequipa), `TRU` (Trujillo), `CIX` (Chiclayo), `IQT` (Iquitos), `TBP` (Tumbes).
- **Múltiples rutas:** puedes combinar **1 origen con varios destinos** (`SCL` → `CCP, PMC`) **o** **varios orígenes con 1 destino** (`CCP, PMC` → `SCL`). **No** ingreses múltiples orígenes y múltiples destinos al mismo tiempo, porque el programa detendrá la ejecución.
- **Formato de fechas:** usa siempre **`DD/MM/AAAA`** con barra `/` y año de 4 dígitos (por ejemplo `05/01/2027`).
  - Correcto: `29/12/2026, 30/12/2026`
  - Incorrecto: `29-12-2026`, `29/12/26`, `2026-12-29`
  - No ingreses fechas pasadas.
- **¿Qué significa cada filtro?**
  - `Todos` *(o dejar en blanco y presionar Enter)*: guarda tanto vuelos directos como con escalas.
  - `Directos`: guarda solo vuelos sin escalas (`Escalas = 0`).
  - `Boteados`: guarda solo vuelos con 1 o más escalas (`Escalas > 0`).
- **Mientras el programa corre:** se abrirá una ventana de Google Chrome y verás que se mueve sola buscando vuelos. **No cierres esa ventana ni hagas clic dentro**; solo espera a que en la terminal aparezca `EJECUCIÓN FINALIZADA`.

---

## ¿Dónde queda el archivo y cómo abrirlo en Excel?

El resultado se guarda dentro de la misma carpeta `BundleScrapper`:
- **Modo 1 (Solo Tarifas / Bundles):**
  - Si elegiste **`CL`** → `extraccion_latam.csv`
  - Si elegiste **`PE`** → `extraccion_latam_pe.csv`
- **Modo 2 (Tarifas + Equipaje):**
  - Si elegiste **`CL`** → `equipaje_latam.csv`
  - Si elegiste **`PE`** → `equipaje_latam_pe.csv`

> **¡Atención!** Cada vez que corres el programa, las filas nuevas se **agregan al final** del archivo existente (no se borra lo anterior). Si quieres empezar una extracción en limpio, renombra o mueve el `.csv` anterior antes de ejecutar `scrapper.py`.

### Columnas del CSV

El archivo está separado por **punto y coma (`;`)** y en `USD` usa coma decimal (`,`) para compatibilidad directa con Excel en español.

| Columna | Qué significa |
| --- | --- |
| `Ruta` | Tramo buscado (ej. `LIM-PIU`, `SCL-CCP`). |
| `Fecha_Extraccion` | Día en que se corrió el programa (`AAAA-MM-DD`). |
| `Fecha_Vuelo` | Día real del vuelo (`AAAA-MM-DD`). |
| `Hora_Salida` | Hora de salida del vuelo (`HH:MM`). |
| `Escalas` | Cantidad de escalas (`0` = vuelo directo). |
| `Basic` | Precio de la tarifa **Basic**. |
| `Light_Delta` | Monto adicional sobre Basic para subir a **Light**. |
| `Full_Delta` | Monto adicional sobre Basic para subir a **Full**. |
| `Carry_On` *(solo Modo 2)* | Precio del equipaje de mano en cabina (`0` si la tarifa disponible ya lo incluye). |
| `Maleta_23kg` *(solo Modo 2)* | Precio de la maleta facturada de 23 kg. |
| `Modalidad` | Filtro elegido (`Todos`, `Directos` o `Boteados`). |
| `Moneda` | `CLP` (pesos chilenos) o `USD` (dólares). |

**Si al abrir el CSV en Excel todo aparece en una sola columna:**
1. Abre un libro en blanco en Excel.
2. Ve a la pestaña **Datos** → **Obtener datos / Desde texto o CSV**.
3. Selecciona el archivo `.csv`, elige delimitador **Punto y coma (`;`)** y haz clic en **Cargar**.

---

## Prueba rápida para comprobar que todo funciona

Antes de hacer una búsqueda grande, puedes probar tu instalación corriendo:

```bash
python smoke_test.py
```

Abrirá Chrome, buscará 1 solo día (`SCL -> CCP`) y creará `smoke_extraccion_latam.csv`. Si al final imprime **`SMOKE OK`**, tu computador quedó listo para usar el scraper.

---

## Uso avanzado: ejecución desde scripts Python

Si necesitas automatizar rangos largos o exportar a un nombre de archivo personalizado, puedes invocar directamente las funciones de `anc.py`:

- **Solo Tarifas / Bundles:** `anc.getFlightBrandPrices(...)` + `anc.exportar_a_csv(...)`
- **Tarifas + Equipaje (Carry-On y Maleta 23 kg):** `anc.getFlightBaggagePrices(...)` + `anc.exportar_equipaje_a_csv(...)`

Ejemplo extrayendo **tarifas + equipaje** sin heurística (`usar_heuristica=False`):

```python
from datetime import date, timedelta
import anc
import generals

base_url = "https://www.latamairlines.com/cl/es"  # o "/pe/es" para Perú (USD)
moneda = "CLP"                                    # o "USD"
fechas = [date(2026, 12, 29) + timedelta(days=i) for i in range(4)]

driver, wait = generals.iniciarDriver(base_url)
try:
    resultados = anc.getFlightBaggagePrices(
        driver,
        wait,
        origin="SCL",
        destiny="CJC",
        fechas_objetivo=fechas,
        tipo_vuelo="Directos",
        base_url=base_url,
        moneda=moneda,
        usar_heuristica=False,
    )
    anc.exportar_equipaje_a_csv(
        resultados,
        origin="SCL",
        destiny="CJC",
        filename="equipaje_scl_cjc.csv",
        tipo_vuelo="Directos",
        moneda=moneda,
    )
finally:
    driver.quit()
```

---

## Estructura del proyecto

| Archivo | Función |
| --- | --- |
| `scrapper.py` | Menú interactivo principal (permite elegir Modo Bundles o Modo Equipaje y heurística). |
| `anc.py` | Recorre fechas, aplica/omite heurística, extrae bundles y equipaje (`Carry_On` / `Maleta_23kg`) y exporta a CSV. |
| `price.py` | Lee hora de salida, precio, escalas y tarifas `Basic` / `Light` / `Full`. |
| `generals.py` | Abre Chrome automáticamente, llena el buscador y limpia formatos de precios. |
| `smoke_test.py` | Test rápido de 1 ruta y 1 fecha para validar el entorno. |
| `requirements.txt` | Lista de librerías de Python necesarias. |

---

## Problemas frecuentes y cómo resolverlos

- **La terminal dice `python: command not found` (Mac):** usa `python3` en lugar de `python`.
- **Error `No module named 'selenium'` o `No module named 'undetected_chromedriver'`:** olvidaste activar el entorno virtual (`.venv`) o instalar dependencias (`pip install -r requirements.txt`).
- **Error `No module named 'distutils'` (Python 3.12+):** ejecuta `pip install setuptools`.
- **Error de fecha inválida:** revisa que todas las fechas estén en formato `DD/MM/AAAA`, separadas por coma y sin espacios raros ni guiones.
- **El computador se suspende en búsquedas largas:** en Windows el script evita la suspensión solo; en Mac puedes ejecutarlo con `caffeinate -dims python3 scrapper.py`.
- **Faltó una fecha puntual por timeout de LATAM:** vuelve a correr `scrapper.py` ingresando únicamente esa fecha; las filas se añadirán al final del CSV.
