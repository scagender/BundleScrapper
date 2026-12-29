import generals
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException
import time
from datetime import date, timedelta, datetime
import price
import csv
import os
import urllib.parse

def esperar_vuelos_completos(driver, wait):
    """
    Obliga a la página a cargar todos los vuelos haciendo scroll progresivo,
    clic en 'Ver más vuelos' si aparece, y esperando a que el conteo se estabilice.
    """
    flight_li = 'ol[aria-label="Vuelos disponibles."] > li'
    wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, flight_li)))

    more_btn_xpath = (
        "//button[contains(translate(., 'ÁÉÍÓÚABCDEFGHIJKLMNOPQRSTUVWXYZ', 'aeiouabcdefghijklmnopqrstuvwxyz'), 'ver más') "
        "or contains(translate(., 'ÁÉÍÓÚABCDEFGHIJKLMNOPQRSTUVWXYZ', 'aeiouabcdefghijklmnopqrstuvwxyz'), 'ver mas') "
        "or contains(translate(., 'ÁÉÍÓÚABCDEFGHIJKLMNOPQRSTUVWXYZ', 'aeiouabcdefghijklmnopqrstuvwxyz'), 'mostrar más') "
        "or contains(translate(., 'ÁÉÍÓÚABCDEFGHIJKLMNOPQRSTUVWXYZ', 'aeiouabcdefghijklmnopqrstuvwxyz'), 'cargar más') "
        "or contains(@data-testid, 'show-more') or contains(@data-testid, 'load-more')]"
    )

    last_count = 0
    stable_rounds = 0

    for _ in range(10):
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight);")
        time.sleep(0.6)

        clicked_more = False
        try:
            more_btns = driver.find_elements(By.XPATH, more_btn_xpath)
            for btn in more_btns:
                if btn.is_displayed() and btn.is_enabled():
                    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", btn)
                    driver.execute_script("arguments[0].click();", btn)
                    clicked_more = True
                    time.sleep(1.2)
                    break
        except Exception:
            pass

        if not clicked_more:
            time.sleep(0.8)

        items = driver.find_elements(By.CSS_SELECTOR, flight_li)
        current_count = len(items)

        if current_count > 0 and current_count == last_count and not clicked_more:
            stable_rounds += 1
            if stable_rounds >= 2:
                break
        else:
            stable_rounds = 0
            last_count = current_count

    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(0.3)
    return driver.find_elements(By.CSS_SELECTOR, flight_li)


def obtener_precios_actuales(driver, wait, etiqueta=""):
    """
    Extrae los vuelos que están actualmente en el DOM de forma segura.
    """
    datos = {}
    try:
        # Usamos la nueva función que hace scroll
        items = esperar_vuelos_completos(driver, wait)
        print(f"📊 Extrayendo {len(items)} vuelos ({etiqueta})...")
        
        for idx, item in enumerate(items):
            if not item.is_displayed():
                continue
                
            data = price.parse_flight_item(item, idx)
            
            if data and not (data["hora_salida"] == "N" and (data["precio"] == "N" or data["precio"] == 0)):
                datos[data["hora_salida"]] = data
                
        return datos
    except TimeoutException:
        print(f"❌ Timeout al extraer {etiqueta}.")
        return {}

def _to_numeric(val):
    """Garantiza un valor numérico limpio (int o float redondeado a 2 dec.) para el CSV."""
    if isinstance(val, bool) or val is None:
        return 0
    if isinstance(val, int):
        return val
    if isinstance(val, float):
        v = round(val, 2)
        return int(v) if v.is_integer() else v
    try:
        v = round(float(str(val).strip()), 2)
        return int(v) if v.is_integer() else v
    except (ValueError, TypeError):
        return 0


def _format_csv_number(val, moneda="CLP"):
    """Formatea números para CSV: coma decimal en USD (Excel), entero/número puro en CLP."""
    num = _to_numeric(val)
    if str(moneda).upper() == "USD" and isinstance(num, float):
        return str(num).replace(".", ",")
    return num


def exportar_a_csv(all_results, origin, destiny, filename="extraccion_latam.csv", tipo_vuelo="Todos", moneda="CLP"):
    """Exporta Basic / Light_Delta / Full_Delta (coma decimal en USD para Excel)."""
    print(f"\nExportando datos a {filename}...")

    fecha_extraccion = datetime.now().strftime("%Y-%m-%d")
    ruta = f"{origin}-{destiny}"
    headers = [
        "Ruta", "Fecha_Extraccion", "Fecha_Vuelo", "Hora_Salida", "Escalas",
        "Basic", "Light_Delta", "Full_Delta", "Modalidad", "Moneda"
    ]

    file_exists = os.path.isfile(filename)

    with open(filename, mode='a', newline='', encoding='utf-8') as file:
        writer = csv.writer(file, delimiter=';')

        if not file_exists:
            writer.writerow(headers)

        for dia in all_results:
            fecha_vuelo = dia.get("fecha_extraida", "")
            dia_moneda = dia.get("moneda", moneda)
            for vuelo in dia.get("vuelos", []):
                num_escalas = int(_to_numeric(vuelo.get("escalas", 0)))

                if tipo_vuelo == "Boteados" and num_escalas == 0:
                    continue
                if tipo_vuelo == "Directos" and num_escalas > 0:
                    continue

                writer.writerow([
                    ruta,
                    fecha_extraccion,
                    fecha_vuelo,
                    vuelo.get("hora_salida", ""),
                    num_escalas,
                    _format_csv_number(vuelo.get("Basic", 0), dia_moneda),
                    _format_csv_number(vuelo.get("Light_Delta", 0), dia_moneda),
                    _format_csv_number(vuelo.get("Full_Delta", 0), dia_moneda),
                    tipo_vuelo,
                    dia_moneda,
                ])

    print("Exportación completada exitosamente.")


def extraer_precios_brands(driver, wait, tipo_vuelo="Todos", moneda="CLP", usar_heuristica=True):
    """
    Recorre la lista de vuelos, aplica (opcionalmente) heurística de diferencia de precio
    (10 USD en Perú/USD o 8000 CLP en Chile) y expande tarjetas para leer Basic / Light_Delta / Full_Delta.
    """
    estado_heur = "ON" if usar_heuristica else "OFF"
    print(f"\nExtrayendo tarifas Basic/Light/Full (Filtro: {tipo_vuelo} | Moneda: {moneda} | Heurística: {estado_heur})...")
    resultados = []
    checked_prices = []

    try:
        items = esperar_vuelos_completos(driver, wait)
    except Exception:
        print("No hay vuelos para procesar.")
        return []

    for idx, item in enumerate(items):
        if not item.is_displayed():
            continue

        data = price.parse_flight_item(item, idx, currency=moneda)
        if not data or data["hora_salida"] == "N" or data["precio"] == 0:
            continue

        hora_salida = data["hora_salida"]
        current_price = _to_numeric(data["precio"])
        escalas_raw = data.get("escalas", "N")
        if escalas_raw == "N":
            if tipo_vuelo == "Directos":
                print(f"Vuelo {hora_salida} ignorado (escalas no confirmadas como Directo).")
                continue
            escalas = 0
        else:
            escalas = int(_to_numeric(escalas_raw))

        if tipo_vuelo == "Directos" and escalas > 0:
            print(f"Vuelo {hora_salida} ignorado (Boteado; se buscan Directos).")
            continue
        if tipo_vuelo == "Boteados" and escalas == 0:
            print(f"Vuelo {hora_salida} ignorado (Directo; se buscan Boteados).")
            continue

        # Heurística: 10 USD (Perú/USD) o 8000 CLP (Chile) — omitible con usar_heuristica=False
        if usar_heuristica:
            es_usd = (moneda.upper() == "USD") or (current_price < 5000)
            umbral = 10.0 if es_usd else 8000
            if checked_prices and any(abs(current_price - cp) <= umbral for cp in checked_prices):
                etiqueta_moneda = "USD" if es_usd else "CLP"
                print(f"[REGLA {umbral} {etiqueta_moneda}] Vuelo {hora_salida} ({current_price}): Ignorado.")
                continue

        print(f"\nExplorando vuelo {hora_salida} | lista {current_price} {moneda} | escalas={escalas}")

        if not price.expand_flight_card(driver, item):
            print(f"No se expandió la tarjeta {hora_salida}.")
            continue

        # Asegurar tab Economy si aparece
        try:
            xpath_economy = ".//button[contains(@class, 'cabinGroupingTabstyles') and .//span[contains(text(), 'Economy') and not(contains(text(), 'Premium'))]]"
            tab_economy = item.find_elements(By.XPATH, xpath_economy)
            if tab_economy and tab_economy[0].get_attribute("aria-expanded") == "false":
                driver.execute_script("arguments[0].click();", tab_economy[0])
                time.sleep(0.6)
        except Exception:
            pass

        brands = price.parse_brand_offers(item, basic_fallback=current_price, currency=moneda)
        price.collapse_flight_card(driver, item)

        fila = {
            "hora_salida": hora_salida,
            "precio_lista": current_price,
            "precio": current_price,
            "escalas": escalas,
            "Basic": _to_numeric(brands.get("Basic", 0)),
            "Light_Delta": _to_numeric(brands.get("Light_Delta", 0)),
            "Full_Delta": _to_numeric(brands.get("Full_Delta", 0)),
        }
        resultados.append(fila)
        checked_prices.append(current_price)
        print(
            f"OK {hora_salida}: Basic={fila['Basic']} | Light+={fila['Light_Delta']} | Full+={fila['Full_Delta']} ({moneda})"
        )

    return resultados


def _limpiar_sesion(driver):
    """Borra cookies, localStorage y sessionStorage tras cada búsqueda para evitar bloqueos."""
    try:
        driver.delete_all_cookies()
        driver.execute_script("window.localStorage.clear(); window.sessionStorage.clear();")
        time.sleep(0.5)
    except Exception as e:
        print(f"Fallo menor al limpiar caché: {e}")


def getFlightBrandPrices(
    driver,
    wait,
    origin: str,
    destiny: str,
    fechas_objetivo: list,
    tipo_vuelo="Todos",
    base_url="https://www.latamairlines.com/cl/es",
    moneda=None,
    usar_heuristica=True,
):
    """
    Por cada fecha: busca en LATAM (CL o PE), espera lista y extrae Basic/Light/Full con heurística.
    Limpia cookies/storage al terminar cada día buscado (sin pausas largas).
    """
    if not moneda:
        moneda = "USD" if "/pe/" in base_url.lower() else "CLP"

    print(f"Iniciando extracción de tarifas para {origin}-{destiny} | Sitio: {base_url} | Moneda: {moneda} | Vuelos: {tipo_vuelo}")
    all_results = []

    try:
        for idx, fecha in enumerate(fechas_objetivo):
            print(f"\n" + "=" * 60)
            print(f"PROCESANDO FECHA {idx + 1}/{len(fechas_objetivo)}: {fecha.strftime('%d/%m/%Y')}")
            print("=" * 60)

            try:
                cur_url = (driver.current_url or "").rstrip("/")
                if idx > 0 or cur_url != base_url.rstrip("/"):
                    print(f"Cargando Home Page ({base_url})...")
                    driver.get(base_url)
                    time.sleep(2.5 if moneda == "USD" else 1.5)
                else:
                    time.sleep(1.5 if moneda == "USD" else 0.5)

                generals.completeFirstInputs(wait, origin, destiny)
                generals.completeFirstSearch(wait, fecha.day, fecha.month, fecha.year)

                try:
                    generals.close_extra_windows(driver, wait)
                    generals.dismiss_cookies_and_banners(driver)
                except Exception as e:
                    print(f"Aviso en close_extra_windows: {e}")

                flujo = generals.esperar_y_determinar_flujo(driver, wait)
                fecha_actual = fecha

                if flujo != "normal":
                    print(f"Carga inicial inestable para {fecha}. Intentando avanzar un día...")
                    siguiente = generals.avanzar_dia(driver, wait, "error", fecha_actual)
                    if siguiente:
                        fecha_actual = siguiente
                        flujo = generals.esperar_y_determinar_flujo(driver, wait)
                    else:
                        print("No se pudo avanzar. Saltando a la siguiente fecha.")
                        continue

                if flujo != "normal":
                    print(f"No hay vuelos disponibles para {fecha_actual}.")
                    continue

                url_actual = driver.current_url
                parsed_url = urllib.parse.urlparse(url_actual)
                query_params = urllib.parse.parse_qs(parsed_url.query)

                url_dest = query_params.get("destination", [""])[0].upper()
                if url_dest and url_dest != destiny.upper():
                    print(f"⚠️ URL destino ({url_dest}) no coincide con {destiny.upper()}; omitiendo para evitar datos cruzados.")
                    continue

                fecha_real_vuelo = str(fecha_actual)
                if "outbound" in query_params:
                    fecha_real_vuelo = query_params["outbound"][0].split("T")[0]

                print(f"Vuelos encontrados para {fecha_real_vuelo}. Extrayendo tarifas...")
                vuelos = extraer_precios_brands(
                    driver, wait, tipo_vuelo, moneda=moneda, usar_heuristica=usar_heuristica
                )

                all_results.append({
                    "fecha_buscada": str(fecha),
                    "fecha_extraida": fecha_real_vuelo,
                    "moneda": moneda,
                    "vuelos": vuelos,
                })
                print(f"Guardados {len(vuelos)} vuelo(s) para {fecha_real_vuelo}.")
            finally:
                print("Limpiando cookies y storage...")
                _limpiar_sesion(driver)

    except Exception as e:
        import traceback
        print(f"Error no controlado en getFlightBrandPrices: {e}")
        traceback.print_exc()

    print("Se completaron todas las fechas solicitadas para esta ruta.")
    return all_results


def exportar_equipaje_a_csv(
    all_results,
    origin,
    destiny,
    filename="extraccion_equipaje_latam.csv",
    tipo_vuelo="Todos",
    moneda="CLP",
):
    """Exporta Basic / Light_Delta / Full_Delta + Carry_On / Maleta_23kg."""
    print(f"\nExportando equipaje a {filename}...")

    fecha_extraccion = datetime.now().strftime("%Y-%m-%d")
    ruta = f"{origin}-{destiny}"
    headers = [
        "Ruta", "Fecha_Extraccion", "Fecha_Vuelo", "Hora_Salida", "Escalas",
        "Basic", "Light_Delta", "Full_Delta", "Carry_On", "Maleta_23kg",
        "Modalidad", "Moneda",
    ]

    file_exists = os.path.isfile(filename)

    with open(filename, mode='a', newline='', encoding='utf-8') as file:
        writer = csv.writer(file, delimiter=';')
        if not file_exists:
            writer.writerow(headers)

        for dia in all_results:
            fecha_vuelo = dia.get("fecha_extraida", "")
            dia_moneda = dia.get("moneda", moneda)
            for vuelo in dia.get("vuelos", []):
                num_escalas = int(_to_numeric(vuelo.get("escalas", 0)))
                if tipo_vuelo == "Boteados" and num_escalas == 0:
                    continue
                if tipo_vuelo == "Directos" and num_escalas > 0:
                    continue

                writer.writerow([
                    ruta,
                    fecha_extraccion,
                    fecha_vuelo,
                    vuelo.get("hora_salida", ""),
                    num_escalas,
                    _format_csv_number(vuelo.get("Basic", 0), dia_moneda),
                    _format_csv_number(vuelo.get("Light_Delta", 0), dia_moneda),
                    _format_csv_number(vuelo.get("Full_Delta", 0), dia_moneda),
                    _format_csv_number(vuelo.get("Carry_On", 0), dia_moneda),
                    _format_csv_number(vuelo.get("Maleta_23kg", 0), dia_moneda),
                    tipo_vuelo,
                    dia_moneda,
                ])

    print("Exportación de equipaje completada exitosamente.")


def _volver_a_lista_vuelos(driver, wait, flight_list_url):
    """Retorna a la lista de vuelos limpiando sesión/carrito abandonado para evitar ERR_HTTP2."""
    if driver.current_url == flight_list_url:
        return
    try:
        driver.delete_all_cookies()
        driver.execute_script("window.sessionStorage.clear();")
    except Exception:
        pass
    try:
        driver.get(flight_list_url)
        estado = generals.esperar_y_determinar_flujo(driver, wait, timeout=22)
        src = (driver.page_source or "").lower()
        if estado != "normal" or "err_http2" in src or "no se puede acceder a este sitio" in src or "err_connection" in src:
            raise Exception("Recarga inestable al volver a lista de vuelos.")
    except Exception:
        print("Reintentando retorno a lista de vuelos tras limpiar caché...")
        _limpiar_sesion(driver)
        time.sleep(1.5)
        driver.get(flight_list_url)
        generals.esperar_y_determinar_flujo(driver, wait, timeout=25)


def extraer_equipaje_vuelos(driver, wait, tipo_vuelo="Todos", moneda="CLP", usar_heuristica=True):
    """
    Flujo optimizado de extracción de Carry-On y Maleta 23 kg (+ Basic/Light/Full).
    Usa esperas explícitas cortas en lugar de sleeps fijos y salta el mapa de asientos.
    """
    estado_heur = "ON" if usar_heuristica else "OFF"
    print(f"\nExtrayendo Carry-On y Maleta 23kg (Filtro: {tipo_vuelo} | Moneda: {moneda} | Heurística: {estado_heur})...")

    resultados = []
    checked_prices = []
    flight_list_url = driver.current_url

    # 1. Mapear vuelos candidatos en la lista
    vuelos_pendientes = []
    try:
        items = esperar_vuelos_completos(driver, wait)
        for idx, item in enumerate(items):
            if not item.is_displayed():
                continue
            data = price.parse_flight_item(item, idx, currency=moneda)
            if not data or data["hora_salida"] == "N" or data["precio"] == 0:
                continue
            vuelos_pendientes.append({
                "hora": data["hora_salida"],
                "precio": _to_numeric(data["precio"]),
                "escalas": data.get("escalas", "N"),
            })
    except Exception:
        print("No hay vuelos para procesar.")
        return []

    # 2. Recorrer vuelos filtrados y entrar a la pantalla de equipaje
    for vuelo_obj in vuelos_pendientes:
        hora_salida = vuelo_obj["hora"]
        current_price = vuelo_obj["precio"]
        escalas_raw = vuelo_obj["escalas"]

        if escalas_raw == "N":
            if tipo_vuelo == "Directos":
                continue
            escalas = 0
        else:
            escalas = int(_to_numeric(escalas_raw))

        if tipo_vuelo == "Directos" and escalas > 0:
            print(f"Vuelo {hora_salida} ignorado (Boteado; se buscan Directos).")
            continue
        if tipo_vuelo == "Boteados" and escalas == 0:
            print(f"Vuelo {hora_salida} ignorado (Directo; se buscan Boteados).")
            continue

        if usar_heuristica:
            es_usd = (moneda.upper() == "USD") or (current_price < 5000)
            umbral = 10.0 if es_usd else 8000
            if checked_prices and any(abs(current_price - cp) <= umbral for cp in checked_prices):
                etiqueta = "USD" if es_usd else "CLP"
                print(f"[REGLA {umbral} {etiqueta}] Vuelo {hora_salida} ({current_price}): Ignorado.")
                continue

        print(f"\nExplorando equipaje vuelo {hora_salida} | lista {current_price} {moneda} | escalas={escalas}")

        try:
            _volver_a_lista_vuelos(driver, wait, flight_list_url)
            items = esperar_vuelos_completos(driver, wait)

            vuelo_element = None
            for idx, item in enumerate(items):
                if not item.is_displayed():
                    continue
                d_item = price.parse_flight_item(item, idx, currency=moneda)
                if d_item["hora_salida"] == hora_salida and (
                    vuelo_element is None or _to_numeric(d_item["precio"]) == current_price
                ):
                    vuelo_element = item
                    if _to_numeric(d_item["precio"]) == current_price:
                        break

            if not vuelo_element:
                print(f"No se encontró el vuelo {hora_salida} en la lista.")
                continue

            if not price.expand_flight_card(driver, vuelo_element):
                print(f"No se expandió la tarjeta {hora_salida}.")
                continue

            # Asegurar tab Economy si aparece
            try:
                xpath_economy = ".//button[contains(@class, 'cabinGroupingTabstyles') and .//span[contains(text(), 'Economy') and not(contains(text(), 'Premium'))]]"
                tab_eco = vuelo_element.find_elements(By.XPATH, xpath_economy)
                if tab_eco and tab_eco[0].get_attribute("aria-expanded") == "false":
                    driver.execute_script("arguments[0].click();", tab_eco[0])
                    time.sleep(0.5)
            except Exception:
                pass

            brands = price.parse_brand_offers(vuelo_element, basic_fallback=current_price, currency=moneda)

            # Click Elegir Basic
            try:
                basic_btn = WebDriverWait(driver, 6).until(
                    EC.presence_of_element_located((By.CSS_SELECTOR, "button[id*='bundle-detail-0'][id$='flight-select']"))
                )
                driver.execute_script("arguments[0].click();", basic_btn)
            except TimeoutException:
                print(f"Vuelo {hora_salida}: botón Elegir Basic no encontrado.")
                continue

            # Avanzar desde ofertas-vuelos hasta seleccion-asientos / tienda
            # (reintenta clic en modales y #button9 hasta salir de ofertas-vuelos)
            deadline_nav = time.time() + 20
            while time.time() < deadline_nav:
                cur = (driver.current_url or "").lower()
                if "seleccion-asientos" in cur or "/tienda" in cur:
                    break
                clicked_step = False
                for sel in (
                    '[data-testid="current-brand-button"]',
                    '#current-brand-button',
                    '#latam-plus-continue',
                    '#button9',
                    '#continue-button',
                ):
                    els = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed() and e.is_enabled()]
                    if els:
                        driver.execute_script("arguments[0].click();", els[0])
                        clicked_step = True
                        time.sleep(0.9)
                        break
                if not clicked_step:
                    time.sleep(0.4)

            # Saltar pantalla de asientos hasta llegar a /tienda (soporta 1 o 2 tramos)
            deadline_seats = time.time() + 25
            while time.time() < deadline_seats:
                cur = (driver.current_url or "").lower()
                if "/tienda" in cur:
                    break
                clicked_seat = False
                for sel in (
                    "#buttonChooseLater",
                    "#btn-next-flight",
                    "#btn-confirm-and-continue",
                    "button[data-testid='btn-confirm-cart-section']",
                ):
                    els = [e for e in driver.find_elements(By.CSS_SELECTOR, sel) if e.is_displayed() and e.is_enabled()]
                    if els:
                        driver.execute_script("arguments[0].click();", els[0])
                        clicked_seat = True
                        time.sleep(1.0)
                        break
                if not clicked_seat:
                    time.sleep(0.4)

            # Esperar tarjetas reales de equipaje (NO skeletons)
            carry_on = 0
            maleta_23kg = 0
            try:
                WebDriverWait(driver, 18).until(
                    lambda d: any(
                        e.is_displayed()
                        for e in d.find_elements(
                            By.CSS_SELECTOR,
                            "label[data-testid='carry-on--radio__label'], li[data-testid='offer-baggage-23']",
                        )
                    )
                )
                co_els = driver.find_elements(By.CSS_SELECTOR, "label[data-testid='carry-on--radio__label']")
                if co_els:
                    carry_on = _to_numeric(
                        generals.clean_price(co_els[0].get_attribute("textContent"), default_currency=moneda)
                    )
                m23_els = driver.find_elements(By.CSS_SELECTOR, "li[data-testid='offer-baggage-23'] [data-testid='next-price']")
                if m23_els:
                    maleta_23kg = _to_numeric(
                        generals.clean_price(m23_els[0].get_attribute("textContent"), default_currency=moneda)
                    )
            except TimeoutException:
                print(f"Vuelo {hora_salida}: timeout esperando tarjetas de equipaje (URL={driver.current_url[:70]}).")

            fila = {
                "hora_salida": hora_salida,
                "escalas": escalas,
                "Basic": _to_numeric(brands.get("Basic", current_price)),
                "Light_Delta": _to_numeric(brands.get("Light_Delta", 0)),
                "Full_Delta": _to_numeric(brands.get("Full_Delta", 0)),
                "Carry_On": carry_on,
                "Maleta_23kg": maleta_23kg,
            }
            resultados.append(fila)
            checked_prices.append(current_price)
            print(
                f"OK {hora_salida}: Basic={fila['Basic']} | Light+={fila['Light_Delta']} | Full+={fila['Full_Delta']} "
                f"| CarryOn={fila['Carry_On']} | Maleta23kg={fila['Maleta_23kg']} ({moneda})"
            )

        except Exception as e:
            print(f"Error extrayendo equipaje vuelo {hora_salida}: {e}")
            continue

    return resultados


def getFlightBaggagePrices(
    driver,
    wait,
    origin: str,
    destiny: str,
    fechas_objetivo: list,
    tipo_vuelo="Todos",
    base_url="https://www.latamairlines.com/cl/es",
    moneda=None,
    usar_heuristica=True,
):
    """
    Por cada fecha: busca en LATAM (CL o PE) y extrae Carry_On + Maleta_23kg (+ Basic/Light/Full).
    Limpia cookies/storage al terminar cada día buscado.
    """
    if not moneda:
        moneda = "USD" if "/pe/" in base_url.lower() else "CLP"

    print(f"Iniciando extracción de equipaje para {origin}-{destiny} | Sitio: {base_url} | Moneda: {moneda} | Vuelos: {tipo_vuelo}")
    all_results = []

    try:
        for idx, fecha in enumerate(fechas_objetivo):
            print(f"\n" + "=" * 60)
            print(f"PROCESANDO FECHA {idx + 1}/{len(fechas_objetivo)}: {fecha.strftime('%d/%m/%Y')}")
            print("=" * 60)

            try:
                cur_url = (driver.current_url or "").rstrip("/")
                if idx > 0 or cur_url != base_url.rstrip("/"):
                    print(f"Cargando Home Page ({base_url})...")
                    driver.get(base_url)
                    time.sleep(2.5 if moneda == "USD" else 1.5)
                else:
                    time.sleep(1.5 if moneda == "USD" else 0.5)

                generals.completeFirstInputs(wait, origin, destiny)
                generals.completeFirstSearch(wait, fecha.day, fecha.month, fecha.year)

                try:
                    generals.close_extra_windows(driver, wait)
                    generals.dismiss_cookies_and_banners(driver)
                except Exception as e:
                    print(f"Aviso en close_extra_windows: {e}")

                flujo = generals.esperar_y_determinar_flujo(driver, wait)
                fecha_actual = fecha

                if flujo != "normal":
                    print(f"Carga inicial inestable para {fecha}. Intentando avanzar un día...")
                    siguiente = generals.avanzar_dia(driver, wait, "error", fecha_actual)
                    if siguiente:
                        fecha_actual = siguiente
                        flujo = generals.esperar_y_determinar_flujo(driver, wait)
                    else:
                        print("No se pudo avanzar. Saltando a la siguiente fecha.")
                        continue

                if flujo != "normal":
                    print(f"No hay vuelos disponibles para {fecha_actual}.")
                    continue

                url_actual = driver.current_url
                parsed_url = urllib.parse.urlparse(url_actual)
                query_params = urllib.parse.parse_qs(parsed_url.query)

                url_dest = query_params.get("destination", [""])[0].upper()
                if url_dest and url_dest != destiny.upper():
                    print(f"⚠️ URL destino ({url_dest}) no coincide con {destiny.upper()}; omitiendo para evitar datos cruzados.")
                    continue

                fecha_real_vuelo = str(fecha_actual)
                if "outbound" in query_params:
                    fecha_real_vuelo = query_params["outbound"][0].split("T")[0]

                print(f"Vuelos encontrados para {fecha_real_vuelo}. Extrayendo equipaje...")
                vuelos = extraer_equipaje_vuelos(
                    driver, wait, tipo_vuelo, moneda=moneda, usar_heuristica=usar_heuristica
                )

                all_results.append({
                    "fecha_buscada": str(fecha),
                    "fecha_extraida": fecha_real_vuelo,
                    "moneda": moneda,
                    "vuelos": vuelos,
                })
                print(f"Guardados {len(vuelos)} vuelo(s) con equipaje para {fecha_real_vuelo}.")
            finally:
                print("Limpiando cookies y storage...")
                _limpiar_sesion(driver)

    except Exception as e:
        import traceback
        print(f"Error no controlado en getFlightBaggagePrices: {e}")
        traceback.print_exc()

    print("Se completaron todas las fechas solicitadas para esta ruta.")
    return all_results


# ---------------------------------------------------------------------------
# LEGACY: pasajeros / ancillaries (checkout). No usado por el entrypoint actual.
# ---------------------------------------------------------------------------

def cambiar_cantidad_pasajeros(driver, wait, accion="sumar", cantidad=1):
    """
    Abre el menú de pasajeros, suma o resta niños y cierra el menú.
    accion: "sumar" o "restar"
    cantidad: número de veces que se hará clic
    """
    print(f"👥 Modificando pasajeros: {accion} {cantidad} niño(s)...")
    
    # 1. Localizar y abrir el formulario de pasajeros
    passengers_ids = ["btnAddPassengerCTA"]
    modificar_selectors = [
        "//div[@role='link' and .//span[text()='Modificar búsqueda']]",
        "//button[contains(text(), 'Modificar búsqueda')]",
        "//a[contains(text(), 'Modificar búsqueda')]",
        "//*[contains(text(), 'Modificar búsqueda')]",
        "//div[contains(text(), 'Modificar búsqueda')]"
    ]
    
    element = None
    element_type = None
    
    for input_id in passengers_ids:
        elements = driver.find_elements(By.ID, input_id)
        if elements and elements[0].is_displayed() and elements[0].is_enabled():
            element, element_type = elements[0], "btnAddPassengerCTA"
            break
            
    if not element:
        for selector in modificar_selectors:
            elements = driver.find_elements(By.XPATH, selector)
            if elements and elements[0].is_displayed() and elements[0].is_enabled():
                element, element_type = elements[0], "modificar_busqueda"
                break

    if element_type == "btnAddPassengerCTA":
        element.click()
    elif element_type == "modificar_busqueda":
        driver.execute_script("arguments[0].click();", element)
        time.sleep(2)
        btn = wait.until(EC.element_to_be_clickable((By.ID, "btnAddPassengerCTA")))
        btn.click()
    else:
        print("❌ Error: No se pudo abrir el menú de pasajeros.")
        return False
        
    time.sleep(1) # Esperar animación del modal

    # 2. Hacer clic en sumar o restar
    btn_id = "btnPlusChildren" if accion == "sumar" else "btnSubstractChildren"
    btn = wait.until(EC.element_to_be_clickable((By.ID, btn_id)))
    
    for _ in range(cantidad):
        btn.click()
        time.sleep(0.5) # Pausa entre clics
        
    # 3. Cerrar haciendo clic fuera
    driver.find_element(By.TAG_NAME, "body").click()
    time.sleep(1)
    return True


def cambiar_cantidad_pasajeros(driver, wait, tipo="nino", accion="sumar", cantidad=1):
    """
    Abre el menú de pasajeros, suma o resta niños/adultos y cierra el menú.
    tipo: "nino" o "adulto"
    accion: "sumar" o "restar"
    """
    print(f"👥 Modificando pasajeros: {accion} {cantidad} {tipo}(s)...")
    
    passengers_ids = ["btnAddPassengerCTA"]
    modificar_selectors = [
        "//div[@role='link' and .//span[text()='Modificar búsqueda']]",
        "//button[contains(text(), 'Modificar búsqueda')]",
        "//a[contains(text(), 'Modificar búsqueda')]",
        "//*[contains(text(), 'Modificar búsqueda')]",
        "//div[contains(text(), 'Modificar búsqueda')]"
    ]
    
    element = None
    element_type = None
    
    for input_id in passengers_ids:
        elements = driver.find_elements(By.ID, input_id)
        if elements and elements[0].is_displayed() and elements[0].is_enabled():
            element, element_type = elements[0], "btnAddPassengerCTA"
            break
            
    if not element:
        for selector in modificar_selectors:
            elements = driver.find_elements(By.XPATH, selector)
            if elements and elements[0].is_displayed() and elements[0].is_enabled():
                element, element_type = elements[0], "modificar_busqueda"
                break

    if element_type == "btnAddPassengerCTA":
        element.click()
    elif element_type == "modificar_busqueda":
        driver.execute_script("arguments[0].click();", element)
        time.sleep(2)
        btn = wait.until(EC.element_to_be_clickable((By.ID, "btnAddPassengerCTA")))
        btn.click()
    else:
        print("❌ Error: No se pudo abrir el menú de pasajeros.")
        return False
        
    time.sleep(1) 

    # Asignar el botón correcto según si es niño o adulto
    if tipo == "nino":
        btn_id = "btnPlusChildren" if accion == "sumar" else "btnSubstractChildren"
    else:
        btn_id = "btnPlusAdults" if accion == "sumar" else "btnSubstractAdults"
        
    btn = wait.until(EC.element_to_be_clickable((By.ID, btn_id)))
    
    for _ in range(cantidad):
        btn.click()
        time.sleep(0.5) 
        
    driver.find_element(By.TAG_NAME, "body").click()
    time.sleep(1)
    return True

def extraer_info_pasajeros(driver, wait, tipo_extra="", cantidad_extra=0):
    """
    Extrae la tarifa base (1 Adulto) y luego los pasajeros extra solicitados.
    Guarda los resultados en 'base' y 'extra' de forma dinámica.
    """
    resultados = {
        "base": {},
        "extra": {}
    }
    
    try:
        # 1. BASE: Siempre extraemos el precio base (1 Adulto)
        resultados["base"] = obtener_precios_actuales(driver, wait, "Solo Adultos")
        
        # 2. EXTRA: Si se solicitó añadir pasajeros en los parámetros
        if cantidad_extra > 0 and tipo_extra:
            tipo_lower = "nino" if "niñ" in tipo_extra.lower() or "nin" in tipo_extra.lower() else "adulto"
            
            if cambiar_cantidad_pasajeros(driver, wait, tipo=tipo_lower, accion="sumar", cantidad=cantidad_extra):
                click_new_search_button(wait)
                print(f"⏳ Buscando tarifas para 1 Adulto Base + {cantidad_extra} {tipo_extra}...")
                time.sleep(4)
                
                # Extraemos y guardamos en la llave genérica "extra"
                resultados["extra"] = obtener_precios_actuales(driver, wait, f"+{cantidad_extra} {tipo_extra}")
                
        return resultados

    except Exception as e:
        print(f"❌ Error fatal en flujo de pasajeros: {e}")
        return resultados

def extraer_info_niños(driver, wait):
    """
    Realiza la secuencia: Adultos -> 1 Niño -> 2 Niños -> Vuelve a Adultos.
    Retorna un diccionario con los 3 estados.
    """
    resultados = {
        "adultos": {},
        "1_nino": {},
        "2_ninos": {}
    }
    
    try:
        # PASO 1: EXTRAER ADULTOS (Estado inicial)
        resultados["adultos"] = obtener_precios_actuales(driver, wait, "Solo Adultos")
        
        # PASO 2: AÑADIR 1 NIÑO
        if cambiar_cantidad_pasajeros(driver, wait, accion="sumar", cantidad=1):
            click_new_search_button(wait)
            print("⏳ Buscando con 1 niño...")
            time.sleep(4)
            resultados["1_nino"] = obtener_precios_actuales(driver, wait, "1 Niño")
            
        # PASO 3: AÑADIR OTRO NIÑO (Total 2)
        if cambiar_cantidad_pasajeros(driver, wait, accion="sumar", cantidad=1):
            click_new_search_button(wait)
            print("⏳ Buscando con 2 niños...")
            time.sleep(4)
            resultados["2_ninos"] = obtener_precios_actuales(driver, wait, "2 Niños")
            
        # PASO 4: RESTAR 2 NIÑOS (Volver a la normalidad para extraer maletas)
        if cambiar_cantidad_pasajeros(driver, wait, accion="restar", cantidad=2):
            click_new_search_button(wait)
            print("⏳ Reseteando a solo adultos para extraer maletas...")
            time.sleep(5) 
            
        return resultados

    except Exception as e:
        print(f"❌ Error fatal en flujo de pasajeros: {e}")
        return resultados



def add_child_passenger(driver, wait):
    """
    Abre el menú de pasajeros, agrega un niño y cierra el modal haciendo clic fuera.
    """
    print("Agregando pasajero niño...")
    
    # 1. Abrir el dropdown de pasajeros
    passenger_dropdown = wait.until(EC.element_to_be_clickable((By.ID, "btnAddPassengerCTA")))
    passenger_dropdown.click()
    
    # 2. Hacer clic en el botón (+) de niños
    # Usamos el ID específico que proporcionaste
    add_child_btn = wait.until(EC.element_to_be_clickable((By.ID, "btnPlusChildren")))
    add_child_btn.click()
    
    # 3. Cerrar el modal haciendo clic fuera (en el body de la página)
    # Esto simula el clic del usuario en cualquier parte "blanca" de la web
    driver.find_element(By.TAG_NAME, "body").click()
    
    # Pequeña pausa de seguridad para que la animación del modal termine
    time.sleep(1)

def click_new_search_button(wait):
    """
    Hace clic en el botón de búsqueda usando el nuevo ID proporcionado (btnSearchCTA).
    """
    # El selector anterior era 'fsb-search-flights', ahora usamos el que nos diste
    search_button = wait.until(EC.element_to_be_clickable((By.ID, "btnSearchCTA")))
    search_button.click()


def getAncInfo(driver, wait, origin: str, destiny: str, fechas_objetivo: list, tipo_extra="", cantidad_extra=0, tipo_vuelo="Todos"):
    """
    Recorre una lista específica de fechas utilizando un driver ya existente.
    Añade los pasajeros extra solicitados y extrae los ancillaries.
    """
    str_modalidad = f" | Pasajeros: Base + {cantidad_extra} {tipo_extra}" if cantidad_extra > 0 else " | Pasajeros: Solo Base (1 Adulto)"
    str_filtro = f" | Vuelos: {tipo_vuelo}"
    
    print(f"🚀 Iniciando extracción para {origin}-{destiny}{str_modalidad}{str_filtro}")
    
    all_results = []
    
    try:
        for idx, fecha in enumerate(fechas_objetivo):
            print(f"\n" + "="*60)
            print(f"📅 PROCESANDO FECHA OBJETIVO {idx + 1}/{len(fechas_objetivo)}: {fecha.strftime('%d/%m/%Y')}")
            print("="*60)
            
            # ==========================================
            # 🛡️ AMNISTÍA PROACTIVA (Limpieza total de rastro)
            # ==========================================
            if idx > 0: # No es necesario en el primer día porque el navegador está recién abierto
                print("🧹 Eliminando caché, cookies y local storage del día anterior...")
                try:
                    # 1. Borrar cookies de sesión
                    driver.delete_all_cookies()
                    
                    # 2. Borrar memoria profunda del navegador (LocalStorage y SessionStorage)
                    driver.execute_script("window.localStorage.clear();")
                    driver.execute_script("window.sessionStorage.clear();")
                    time.sleep(2)
                except Exception as e:
                    print(f"⚠️ Pequeño fallo al limpiar caché (Ignorable): {e}")
            # ==========================================

            print("🔄 Cargando Home Page...")
            driver.get("https://www.latamairlines.com/cl/es")
            time.sleep(3) 
            
            generals.completeFirstInputs(wait, origin, destiny)
            generals.completeFirstSearch(wait, fecha.day, fecha.month, fecha.year) 
            
            # Solo cerramos las ventanas extra en la primera búsqueda de la primera fecha
            if idx == 0 and tipo_extra == "Adulto" and tipo_vuelo == "Directos": # O alguna lógica para saber si es la primera vez que se abre
                 generals.close_extra_windows(driver, wait)
            else:
                 # Por si acaso, un intento rápido de cerrar banners si existen
                 try: generals.close_extra_windows(driver, wait) 
                 except: pass

            flujo = generals.esperar_y_determinar_flujo(driver, wait)
            fecha_actual = fecha 
            
            if flujo != "normal":
                print(f"⚠️ Carga inicial inestable para {fecha}. Avanzando al día siguiente...")
                siguiente = generals.avanzar_dia(driver, wait, "error", fecha_actual)
                if siguiente:
                    fecha_actual = siguiente
                    flujo = generals.esperar_y_determinar_flujo(driver, wait)
                else:
                    print(f"❌ Error fatal: No se pudo avanzar. Saltando a la siguiente fecha.")
                    continue 
                    
            if flujo == "normal":
                # ==========================================
                # NUEVO: EXTRAER LA FECHA REAL DESDE LA URL
                # ==========================================
                url_actual = driver.current_url
                parsed_url = urllib.parse.urlparse(url_actual)
                query_params = urllib.parse.parse_qs(parsed_url.query)
                
                fecha_real_vuelo = str(fecha_actual) # Fallback por si acaso
                if 'outbound' in query_params:
                    # LATAM usa el formato: outbound=2026-03-27T12:00:00.000Z
                    fecha_real_vuelo = query_params['outbound'][0].split('T')[0]
                
                print(f"✅ Vuelos encontrados para {fecha_real_vuelo}. Iniciando extracción...")
                
                info_pasajeros = extraer_info_pasajeros(driver, wait, tipo_extra, cantidad_extra)
                ancillaries_data = extraer_ancillaries_flujo_completo(driver, wait, tipo_vuelo)
                
                if ancillaries_data:
                    print(f"💰 DATOS GUARDADOS CON ÉXITO")
                    resultado_del_dia = {
                        "fecha_buscada": str(fecha),          
                        "fecha_extraida": fecha_real_vuelo,  # ACÁ USAMOS LA FUENTE DE LA VERDAD
                        "precios_pasajeros": info_pasajeros,
                        "ancillaries": ancillaries_data
                    }
                    all_results.append(resultado_del_dia)
                else:
                    print("⚠️ Hubo vuelos pero falló la extracción de maletas en el checkout.")
            else:
                print(f"⚠️ Definitivamente no hay vuelos disponibles para {fecha_actual}.")
                
    except Exception as e:
        print(f"💥 Error no controlado en getAncInfo: {e}")
        # NO CERRAMOS EL DRIVER AQUÍ

    print("🏁 Se completaron todas las fechas solicitadas para esta modalidad.")
    return all_results


def imprimir_resumen_dia(resultado):
    """
    Imprime los resultados de pasajeros y la lista de todos los vuelos extraídos (ANC).
    """
    fecha_buscada = resultado.get('fecha_buscada', '')
    fecha_extraida = resultado.get('fecha_extraida', '')
    
    precios = resultado.get('precios_pasajeros', {})
    base = precios.get('base', {})
    extra = precios.get('extra', {})
    
    print("\n" + "="*85)
    print(f"📅 RESULTADOS PARA EL {fecha_extraida} (Buscado originalmente: {fecha_buscada})")
    print("="*85)
    
    lista_ancillaries = resultado.get('ancillaries', [])
    print(f"🧳 EXTRACCIÓN DE ANC (Diferencia > $8.000): Se analizaron {len(lista_ancillaries)} vuelo(s)")
    for anc in lista_ancillaries:
        hora = anc.get("hora_salida", "N/A")
        b = anc.get("precio_base", 0)
        co = anc.get("carry_on", 0)
        m23 = anc.get("maleta_23kg", 0)
        asi1 = anc.get("asiento_1", 0)
        asi2 = anc.get("asiento_2", 0)
        print(f"   [{hora}] Tarifa Base: ${b:,} | Asiento 1: ${asi1:,} | Asiento 2: ${asi2:,} | Carry-on: ${co:,} | 23kg: ${m23:,}".replace(',', '.'))
        
    print("-" * 85)
    print(f"{'HORA':<7} | {'ESCALAS':<7} | {'ADULTO BASE':<13} | {'PASAJEROS EXTRA':<15}")
    print("-" * 85)
    
    todas_las_horas = sorted(list(set(base.keys()) | set(extra.keys())))
    
    for hora in todas_las_horas:
        v_base = base.get(hora, {})
        v_extra = extra.get(hora, {})
        
        p_base = v_base.get('precio', 0)
        p_extra = v_extra.get('precio', 0)
        escalas = v_base.get('escalas', v_extra.get('escalas', '-'))
        
        str_base = f"${p_base:,}".replace(',', '.') if p_base else "N/A"
        str_extra = f"${p_extra:,}".replace(',', '.') if p_extra else "N/A"
        
        print(f"{hora:<7} | {str(escalas):<7} | {str_base:<13} | {str_extra:<15}")
        
    print("="*85 + "\n")

def extraer_ancillaries_flujo_completo(driver, wait, tipo_vuelo="Todos"):
    """
    Ejecuta el flujo de compra simulada MÚLTIPLES VECES.
    Filtra vuelos cuya diferencia de precio base sea mayor a 8000 CLP.
    Aplica filtro por cantidad de escalas (Directos o Boteados).
    """
    print(f"\n🧳 INICIANDO FLUJO DE EXTRACCIÓN DE EQUIPAJE (Filtro: {tipo_vuelo})...")
    
    all_ancillaries = []
    checked_prices = []
    flight_list_url = driver.current_url
    
    # 1. Hacer un mapeo inicial de todos los vuelos usando el scroll
    vuelos_pendientes = []
    try:
        items = esperar_vuelos_completos(driver, wait)
        
        for idx, item in enumerate(items):
            if not item.is_displayed(): continue
            
            data = price.parse_flight_item(item, idx)
            if data and data["hora_salida"] != "N" and data["precio"] != 0:
                vuelos_pendientes.append({
                    "hora": data["hora_salida"],
                    "precio": data["precio"],
                    "escalas": data.get("escalas", 0) # ✅ Guardamos las escalas
                })
                
    except Exception:
        print("❌ No hay vuelos para procesar.")
        return []

    # 2. Iterar sobre nuestra lista limpia de vuelos pendientes
    for vuelo_objetivo in vuelos_pendientes:
        hora_salida = vuelo_objetivo["hora"]
        current_price = vuelo_objetivo["precio"]
        
        # Limpiamos el valor de escalas por si hubo un error de parseo ("N")
        escalas_raw = vuelo_objetivo["escalas"]
        escalas = 0 if escalas_raw == "N" else int(escalas_raw)
        
        # ==========================================
        # 🛑 NUEVO FILTRO POR ESCALAS
        # ==========================================
        if tipo_vuelo == "Directos" and escalas > 0:
            print(f"⏭️ Vuelo {hora_salida} ignorado (Es Boteado y se buscan Directos).")
            continue
            
        if tipo_vuelo == "Boteados" and escalas == 0:
            print(f"⏭️ Vuelo {hora_salida} ignorado (Es Directo y se buscan Boteados).")
            continue
        # ==========================================

        # ==========================================
        # REGLA INTELIGENTE DE PRECIO (8000 CLP o 10 USD)
        # ==========================================
        umbral = 10.0 if current_price < 5000 else 8000
        
        if checked_prices:
            if any(abs(current_price - cp) <= umbral for cp in checked_prices):
                moneda = "USD" if umbral == 10.0 else "CLP"
                print(f"⏭️ [REGLA {umbral} {moneda}] Vuelo {hora_salida} (${current_price}): Ignorado.")
                continue

        print(f"\n✈️ Explorando vuelo {hora_salida} con precio base: ${current_price}...")
        
        try:
            # ==========================================
            # RETORNO A VUELOS (Con Evasión de Bloqueo HTTP2)
            # ==========================================
            if driver.current_url != flight_list_url:
                try:
                    driver.get(flight_list_url)
                    time.sleep(5) 
                    
                    # Detección visual de la pantalla de error "ERR_HTTP2" de Chrome
                    fuente_pagina = driver.page_source.lower()
                    if "err_http2" in fuente_pagina or "no se puede acceder a este sitio" in fuente_pagina or "err_connection" in fuente_pagina:
                        raise Exception("Bloqueo de red detectado en el DOM.")
                        
                except Exception as e:
                    print("🛑 LATAM cortó la conexión (ERR_HTTP2_PROTOCOL_ERROR).")
                    print("🧹 Simulando Modo Incógnito: Borrando cookies de sesión...")
                    driver.delete_all_cookies() # Eliminamos el rastro de los carritos abandonados
                    time.sleep(3)
                    print("🔄 Reintentando cargar la lista de vuelos como usuario nuevo...")
                    driver.get(flight_list_url) # La URL recargará los pasajeros automáticamente
                    time.sleep(7)
                
            # Buscar el vuelo específico en la página recargada
            items = esperar_vuelos_completos(driver, wait)
            vuelo_element = None
            
            for item in items:
                if not item.is_displayed(): continue
                try:
                    origin_elem = item.find_element(By.XPATH, './/div[contains(@data-testid, "-origin")]//span')
                    hora_item = origin_elem.get_attribute("textContent").strip()
                    if hora_item == hora_salida:
                        vuelo_element = item
                        break
                except:
                    continue 

            if not vuelo_element:
                print(f"⚠️ No se encontró el vuelo de las {hora_salida} tras recargar la página.")
                continue

            datos_equipaje = {
                "hora_salida": hora_salida,
                "precio_base": current_price,
                "asiento_1": 0,
                "asiento_2": 0,
                "carry_on": 0,
                "maleta_23kg": 0
            }

            # ==========================================
            # CLIC EN LA TARJETA (Soporte Multi-Diseño LATAM)
            # ==========================================
            try:
                # PLAN A: Nuevo diseño (Identificando la clase exacta y el rol de botón)
                # Busca el contenedor con aria-expanded que mencionaste (WrapperCardHeader)
                xpath_header = ".//div[@role='button' and (contains(@class, 'WrapperCardHeader') or contains(@data-testid, 'wrapper-card-header'))]"
                header_vuelo = vuelo_element.find_element(By.XPATH, xpath_header)
                driver.execute_script("arguments[0].click();", header_vuelo)
            except:
                # PLAN B: Diseño clásico (Clic en la tarjeta general)
                try:
                    tarjeta_clasica = vuelo_element.find_element(By.CSS_SELECTOR, "div[class*='WrapperCardFlight']")
                    driver.execute_script("arguments[0].click();", tarjeta_clasica)
                except Exception as e:
                    print(f"🛑 Vuelo {hora_salida}: No se pudo hacer clic en la tarjeta para abrir tarifas. Error: {e}")
                    continue
            
            time.sleep(2) # Pausa para que bajen las tarifas (Basic, Light, Plus, etc.)

            # PLAN C (SEGURO PARA EL NUEVO DISEÑO): 
            # Si el clic en el Header abrió las pestañas de Cabina (Economy/Premium), 
            # forzamos el clic en "Economy" para asegurarnos de que se vean las tarifas (Basic, Light...).
            try:
                xpath_economy = ".//button[contains(@class, 'cabinGroupingTabstyles') and .//span[contains(text(), 'Economy') and not(contains(text(), 'Premium'))]]"
                tab_economy = vuelo_element.find_elements(By.XPATH, xpath_economy)
                if tab_economy and tab_economy[0].get_attribute("aria-expanded") == "false":
                    driver.execute_script("arguments[0].click();", tab_economy[0])
                    time.sleep(1.5)
            except:
                pass
            # ==========================================

            success = generals.click_element(
                wait, By.CSS_SELECTOR, "button[id*='bundle-detail-0'][id$='flight-select']", "Botón Elegir Tarifa Basic"
            )
            if not success: 
                print(f"🛑 Vuelo {hora_salida}: Tarifa Basic no encontrada. Abortando vuelo.")
                continue

            generals.click_element(wait, By.ID, "latam-plus-continue", "Modal Latam Plus", timeout=3)
            # MANEJO DEL MODAL DINÁMICO (Restricciones vs Full)
            # ==========================================
            try:
                # 1. Buscamos el botón estructuralmente (atrapa tanto el ID antiguo como el data-testid nuevo)
                short_wait = WebDriverWait(driver, 3)
                boton_modal = short_wait.until(EC.element_to_be_clickable((By.CSS_SELECTOR, '[data-testid="current-brand-button"], #current-brand-button')))
                
                # 2. Leemos qué dice exactamente el botón para saber en qué escenario estamos
                texto_boton = boton_modal.text.lower()
                
                if "full" in texto_boton:
                    print("   ⚠️ Tarifa Basic agotada. Apretando: Continuar con Full")
                else:
                    print("   ✅ Apretando: Aceptar Restricciones (Tarifa Basic)")
                
                # 3. Hacemos el clic físico o por JS
                driver.execute_script("arguments[0].click();", boton_modal)
                time.sleep(2) # Pequeña pausa para que la pantalla de asientos cargue
                
            except TimeoutException:
                print("   ⏩ No apareció el modal de restricciones ni el de Full. Continuamos el flujo.")

            try:
                wait.until(EC.element_to_be_clickable((By.ID, "button9"))).click()
                time.sleep(2)
            except:
                try:
                    xpath_text = "//button[.//span[contains(text(), 'Continuar sin opción reembolsable')]]"
                    driver.find_element(By.XPATH, xpath_text).click()
                    time.sleep(2)
                except: pass

            # 1. Hacemos clic para pasar a la sección de Asientos
            generals.click_element(wait, By.ID, "continue-button", "Continuar sin agregar", timeout=3)

            # === ELIMINAMOS LA VALIDACIÓN ERRÓNEA QUE CORTABA EL FLUJO AQUÍ ===

            # 2. CICLO DE MAPA DE ASIENTOS DICTADO POR LOS BOTONES
            print("💺 Esperando mapa de asientos para extraer precio...")
            try:
                num_asiento = 1
                
                while True:
                    # Esperamos y extraemos el valor del asiento actual
                    asiento_box = wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "div[data-testid='trigger-STANDARD']")))
                    precio_raw = asiento_box.get_attribute("data-min-price")
                    
                    if precio_raw:
                        precio_actual = int(precio_raw)
                    else:
                        price_spans = asiento_box.find_elements(By.CSS_SELECTOR, "span[data-testid='price']")
                        if price_spans:
                            precio_actual = generals.clean_price(price_spans[0].get_attribute("textContent"))
                        else:
                            precio_actual = 0
                            
                    print(f"   -> Asiento {num_asiento}: ${precio_actual}")
                    
                    if num_asiento == 1:
                        datos_equipaje["asiento_1"] = precio_actual
                    elif num_asiento == 2:
                        datos_equipaje["asiento_2"] = precio_actual
                    
                    # ESPERA INTELIGENTE DE BOTONES
                    btn_next = None
                    btn_continue = None
                    btn_fallback = None
                    
                    for _ in range(15):  # Damos hasta 7.5 segundos de gracia
                        btn_next = driver.find_elements(By.ID, "btn-next-flight")
                        btn_continue = driver.find_elements(By.ID, "btn-confirm-and-continue")
                        btn_fallback = driver.find_elements(By.CSS_SELECTOR, "button[data-testid='btn-confirm-cart-section']")
                        
                        if (btn_next and btn_next[0].is_displayed()) or \
                           (btn_continue and btn_continue[0].is_displayed()) or \
                           (btn_fallback and btn_fallback[0].is_displayed()):
                            break
                        time.sleep(0.5)
                    
                    # EVALUAR QUÉ BOTÓN APARECIÓ
                    if btn_next and btn_next[0].is_displayed():
                        print("   -> 🔄 'Pasar al siguiente vuelo' detectado. Extrayendo siguiente...")
                        driver.execute_script("arguments[0].click();", btn_next[0])
                        num_asiento += 1
                        time.sleep(3) # Pausa obligatoria para cargar el mapa del 2do avión
                        
                    elif btn_continue and btn_continue[0].is_displayed():
                        print("   -> 🚪 'Continuar' detectado. Deteniendo ciclo...")
                        driver.execute_script("arguments[0].click();", btn_continue[0])
                        break
                        
                    elif btn_fallback and btn_fallback[0].is_displayed():
                        texto_btn = btn_fallback[0].text.lower()
                        if "siguiente" in texto_btn:
                            print("   -> 🔄 Botón de 'Siguiente vuelo' (Fallback) detectado. Avanzando...")
                            driver.execute_script("arguments[0].click();", btn_fallback[0])
                            num_asiento += 1
                            time.sleep(3)
                        else:
                            print("   -> 🚪 Botón de 'Continuar' (Fallback) detectado. Deteniendo ciclo...")
                            driver.execute_script("arguments[0].click();", btn_fallback[0])
                            break
                    else:
                        print("   -> ⚠️ No se detectó ningún botón de avance. Saliendo por seguridad.")
                        break
                        
            except Exception as e:
                print(f"   -> Asiento Estándar: Agotado / Error ($0) - Detalles: {type(e).__name__}")
                if datos_equipaje.get("asiento_1") is None: datos_equipaje["asiento_1"] = 0
                if datos_equipaje.get("asiento_2") is None: datos_equipaje["asiento_2"] = 0

            # ---------------------------------------------------------
            # MODAL DE ASIENTO ALEATORIO
            try:
                short_wait = WebDriverWait(driver, 4)
                btn_aleatorio = short_wait.until(EC.element_to_be_clickable((By.ID, "buttonChooseLater")))
                driver.execute_script("arguments[0].click();", btn_aleatorio)
                print("   -> ✅ Modal 'Asiento aleatorio' saltado con éxito.")
            except TimeoutException:
                print("   -> ⏩ No apareció modal de asiento aleatorio (Tarifa Plus/Top o no aplica).")

            # ---------------------------------------------------------
            # EXTRACCIÓN DE EQUIPAJE (Sigue tu código normal)
            print("💰 Extrayendo precios de equipaje...")
            
            # Reutilizamos el short_wait de 4 segundos. 
            # Si el elemento está, lo lee en 0.1s. Si no está (Equipaje incluido), no perdemos 10s esperando.
            try:
                carry_on_label = short_wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "label[data-testid='carry-on--radio__label']")))
                datos_equipaje["carry_on"] = generals.clean_price(carry_on_label.get_attribute("textContent"))
                print(f"   -> Carry On: {datos_equipaje['carry_on']}")
            except: 
                print("   -> Carry On: Incluido / No disponible")

            try:
                li_23kg = short_wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, "li[data-testid='offer-baggage-23']")))
                price_23kg = li_23kg.find_element(By.CSS_SELECTOR, "[data-testid='next-price']").text
                datos_equipaje["maleta_23kg"] = generals.clean_price(price_23kg)
                print(f"   -> Maleta 23kg: {datos_equipaje['maleta_23kg']}")
            except: 
                print("   -> Maleta 23kg: Incluido / No disponible")

            all_ancillaries.append(datos_equipaje)
            checked_prices.append(current_price)
            print(f"✅ Vuelo {hora_salida} escavado. Precio ${current_price} guardado en memoria.")

        except Exception as e:
            print(f"❌ Error fatal procesando vuelo {hora_salida}: {e}")
            
    return all_ancillaries