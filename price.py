import generals
from datetime import date
import time
import re
from selenium.webdriver.common.by import By
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException


def normalize_brand_name(text):
    """Normaliza nombre de tarifa a Basic / Light / Full."""
    if not text:
        return None
    t = text.strip().lower()
    if "premium" in t:
        return None
    if re.search(r'\bbasic\b', t):
        return "Basic"
    if re.search(r'\blight\b', t):
        return "Light"
    if re.search(r'\b(full|plus|top)\b', t):
        return "Full"
    return None


def _clean_number(val):
    """Normaliza int/float a número limpio (evita residuos de punto flotante)."""
    if isinstance(val, bool) or val is None:
        return 0
    if isinstance(val, float):
        v = round(val, 2)
        return int(v) if v.is_integer() else v
    if isinstance(val, int):
        return val
    return 0


def parse_brand_price_text(text, currency=None):
    """
    Parsea texto de precio de brand.
    Retorna (valor, es_delta).
    Soporta:
      - "+ CLP 16.014", "+24.000", "+ US$ 24.50", "+ USD 24.50"
      - "36990 Pesos chilenos más 16014 Pesos chilenos adicionales"
      - "65.40 Dólares estadounidenses más 24.50 Dólares adicionales"
      - "CLP 36.990 + CLP 27.554" (toma el monto DESPUÉS de '+' o 'más')
      - "clp 36.990" / "USD 65.40" (absoluto)
    """
    if not text:
        return 0, False

    raw = text.strip()
    lower = raw.lower()

    # 1. Texto accesible con "más <monto>"
    m_mas = re.search(
        r'(?:más|mas)\s+((?:clp|usd|us\$|u\$s|\$)?\s*\d[\d\.\,]*(?:\s*(?:pesos|dólar(?:es)?|dolar(?:es)?|clp|usd))?)',
        lower,
    )
    if m_mas:
        return generals.clean_price(m_mas.group(1), default_currency=currency), True

    # 2. Signo '+' seguido de moneda opcional y monto
    m_plus = re.search(
        r'\+\s*((?:clp|usd|us\$|u\$s|\$)?\s*\d[\d\.\,]*(?:\s*(?:pesos|dólar(?:es)?|dolar(?:es)?|clp|usd))?)',
        lower,
    )
    if m_plus:
        return generals.clean_price(m_plus.group(1), default_currency=currency), True

    value = generals.clean_price(raw, default_currency=currency)
    return value, False


def _brand_from_price_testid(testid_or_id):
    if not testid_or_id:
        return None
    upper = testid_or_id.upper()
    if "PREMIUM" in upper:
        return None
    for name in ("BASIC", "LIGHT", "FULL"):
        if re.search(rf'(?:^|[-_]){name}(?:$|[-_])', upper):
            return name.capitalize()
    return None


def parse_brand_offers(flight_item, basic_fallback=0, currency=None):
    """
    Lee Basic / Light / Full desde la tarjeta expandida.
    Basic = absoluto; Light/Full = delta respecto a Basic.
    """
    result = {"Basic": 0, "Light_Delta": 0, "Full_Delta": 0}
    try:
        brand_list = flight_item.find_elements(By.CSS_SELECTOR, 'ol[aria-label="Tarifas disponibles."] > li')
        if not brand_list:
            brand_list = flight_item.find_elements(
                By.CSS_SELECTOR,
                'ol.brand-list-container > li, li[id*="WrapperBundleCard"]'
            )

        parsed = {}
        for brand_li in brand_list:
            try:
                name_text = ""
                for sel in [
                    './/span[contains(@class, "BrandName")]//span[@aria-hidden="true"]',
                    './/span[contains(@class, "BrandName")]',
                    './/span[contains(@class, "brandCabinstyles")]//span',
                ]:
                    els = brand_li.find_elements(By.XPATH, sel)
                    if els:
                        name_text = (els[0].get_attribute("textContent") or els[0].text or "").strip()
                        if name_text:
                            break

                price_nodes = brand_li.find_elements(
                    By.CSS_SELECTOR,
                    '[data-testid*="price-"], [id*="price-"]'
                )
                price_tid = ""
                if price_nodes:
                    price_tid = (
                        price_nodes[0].get_attribute("data-testid")
                        or price_nodes[0].get_attribute("id")
                        or ""
                    )

                brand = normalize_brand_name(name_text) or _brand_from_price_testid(price_tid)
                if not brand:
                    continue

                # Preferir precio diferencial para Light/Full; absoluto para Basic
                value, is_delta, price_text = 0, False, ""

                if brand != "Basic":
                    # 1. Buscar delta explícito ("más <N>" o "+ <N>") en contenedores de precio o en la tarjeta
                    for sel in [
                        '[id*="price-"]',
                        '[data-testid*="price-"]',
                        '[class*="DifferentialPrice"]',
                        '[class*="differentialPrice"]',
                    ]:
                        for node in brand_li.find_elements(By.CSS_SELECTOR, sel):
                            txt = (node.get_attribute("textContent") or node.text or "").strip()
                            if not txt:
                                continue
                            v, d = parse_brand_price_text(txt, currency=currency)
                            if d and v > 0:
                                value, is_delta, price_text = v, True, txt
                                break
                        if is_delta:
                            break

                    # 2. Fallback: texto completo de la tarjeta de tarifa si contiene "más <N>" o "+ <N>"
                    if not is_delta:
                        full_txt = (brand_li.get_attribute("textContent") or brand_li.text or "").strip()
                        v, d = parse_brand_price_text(full_txt, currency=currency)
                        if d and v > 0:
                            value, is_delta, price_text = v, True, full_txt

                    # 3. Fallback: si hay 2 montos (base + delta), el último es el diferencial
                    if not is_delta:
                        amt_nodes = brand_li.find_elements(By.CSS_SELECTOR, '[data-testid="wrapper-currency-amount"], .displayAmount')
                        if len(amt_nodes) >= 2:
                            txt = (amt_nodes[-1].get_attribute("textContent") or amt_nodes[-1].text or "").strip()
                            v = generals.clean_price(txt, default_currency=currency)
                            if v > 0:
                                value, is_delta, price_text = v, True, txt

                # Para Basic o fallback absoluto si Light/Full vino como precio total
                if value == 0:
                    for sel in [
                        '[id*="price-"]',
                        '[data-testid*="price-"]',
                        '[data-testid="wrapper-currency-amount"]',
                        '.displayAmount',
                    ]:
                        nodes = brand_li.find_elements(By.CSS_SELECTOR, sel)
                        if nodes:
                            price_text = (nodes[0].get_attribute("textContent") or nodes[0].text or "").strip()
                            if price_text:
                                value, is_delta = parse_brand_price_text(price_text, currency=currency)
                                break

                parsed[brand] = {"value": value, "is_delta": is_delta, "raw": price_text}
            except Exception:
                continue

        basic = parsed.get("Basic", {})
        basic_price = _clean_number(basic.get("value", 0) or basic_fallback or 0)
        result["Basic"] = basic_price

        for brand_key, delta_key in (("Light", "Light_Delta"), ("Full", "Full_Delta")):
            info = parsed.get(brand_key)
            if not info:
                result[delta_key] = 0
                continue
            if info.get("is_delta"):
                result[delta_key] = _clean_number(info["value"])
            else:
                abs_price = _clean_number(info["value"])
                if basic_price and abs_price and abs_price >= basic_price:
                    result[delta_key] = _clean_number(abs_price - basic_price)
                else:
                    result[delta_key] = abs_price

        return result
    except Exception as e:
        print(f"No se pudieron leer tarifas de productos: {e}")
        return result


def expand_flight_card(driver, flight_item):
    """Expande una tarjeta de vuelo haciendo click en el header."""
    try:
        header = None
        for sel in [
            './/div[@role="button" and (contains(@data-testid, "wrapper-card-header") or contains(@class, "WrapperCardHeader"))]',
            './/*[@data-testid="card-expander-0" or contains(@data-testid, "card-expander")]',
            './/div[contains(@class, "WrapperCardHeader")]',
        ]:
            els = flight_item.find_elements(By.XPATH, sel)
            if els:
                header = els[0]
                break
        if not header:
            return False

        expanded = header.get_attribute("aria-expanded")
        if expanded == "true":
            return True

        driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", header)
        time.sleep(0.15)
        driver.execute_script("arguments[0].click();", header)
        try:
            WebDriverWait(driver, 3.5).until(
                lambda d: len(
                    flight_item.find_elements(
                        By.CSS_SELECTOR,
                        'ol[aria-label="Tarifas disponibles."] > li, ol.brand-list-container > li, li[id*="WrapperBundleCard"]'
                    )
                ) > 0
            )
        except TimeoutException:
            pass
        return True
    except Exception as e:
        print(f"No se pudo expandir tarjeta: {e}")
        return False


def collapse_flight_card(driver, flight_item):
    """Colapsa la tarjeta si está expandida."""
    try:
        headers = flight_item.find_elements(
            By.XPATH,
            './/div[@role="button" and (contains(@data-testid, "wrapper-card-header") or contains(@class, "WrapperCardHeader"))]'
        )
        if not headers:
            return
        header = headers[0]
        if header.get_attribute("aria-expanded") == "true":
            driver.execute_script("arguments[0].click();", header)
            time.sleep(0.2)
    except Exception:
        pass


def parse_flight_item(item, idx, currency=None):
    """
    Extrae la hora de salida, precio y escalas de un elemento de vuelo (li).
    Soporta el diseño clásico y el nuevo diseño A/B de LATAM.
    """
    datos = {
        "hora_salida": "N",
        "precio": 0,
        "escalas": "N"
    }
    
    # ==========================================
    # 1. EXTRAER HORA DE SALIDA
    # ==========================================
    try:
        # PLAN A: Nuevo diseño (busca un div cuyo data-testid termine en "-origin")
        origen = item.find_element(By.XPATH, './/div[contains(@data-testid, "-origin")]//span[1]')
        datos["hora_salida"] = origen.text.strip()
    except:
        try:
            # PLAN B: Diseño clásico o genérico
            origen = item.find_element(By.XPATH, './/span[contains(@class, "flight-time")] | .//div[contains(@class, "departure")]//span')
            datos["hora_salida"] = origen.text.strip()
        except:
            print(f"⚠️ No se pudo extraer hora para vuelo #{idx}")

    # ==========================================
    # 2. EXTRAER PRECIO BASE (MÉTODO UNIVERSAL CLP / USD)
    # ==========================================
    try:
        # PLAN A: Contenedor completo de monto (soporta spans separados como USD + 65.40)
        amt_nodes = item.find_elements(
            By.CSS_SELECTOR,
            '[data-testid="wrapper-currency-amount"], .displayAmount'
        )
        parsed_price = 0
        for node in amt_nodes:
            txt = (node.get_attribute("textContent") or node.text or "").strip()
            if txt:
                v = generals.clean_price(txt, default_currency=currency)
                if v > 0:
                    parsed_price = v
                    break
        if parsed_price > 0:
            datos["precio"] = parsed_price
        else:
            raise ValueError("Sin monto en wrapper-currency-amount")
    except Exception:
        try:
            # PLAN B: Texto accesible con Pesos / Dólares / USD / CLP
            xpath_oculto = './/*[contains(text(), "Pesos") or contains(text(), "Dólar") or contains(text(), "Dolar") or contains(text(), "usd") or contains(text(), "USD") or contains(text(), "US$")]'
            precio_elem = item.find_element(By.XPATH, xpath_oculto)
            txt = precio_elem.get_attribute("textContent") or precio_elem.text or ""
            datos["precio"] = generals.clean_price(txt, default_currency=currency)
        except Exception:
            try:
                # PLAN C: Diseño clásico (solo el símbolo $)
                xpath_clasico = './/span[contains(@class, "price")] | .//span[contains(text(), "$")]'
                precio_elem = item.find_element(By.XPATH, xpath_clasico)
                txt = precio_elem.get_attribute("textContent") or precio_elem.text or ""
                datos["precio"] = generals.clean_price(txt, default_currency=currency)
            except Exception:
                print(f"⚠️ No se pudo extraer precio exacto para vuelo #{idx}")

    # ==========================================
    # 3. EXTRAER ESCALAS
    # ==========================================
    def _parse_stops_text(txt):
        if not txt:
            return "N"
        t = txt.lower()
        m = re.search(r'(\d+)\s*(?:parada|escala|stop)', t)
        if m:
            return int(m.group(1))
        if "cambio de aeropuerto" in t or "con escala" in t:
            return 1
        if re.search(r'\bdirecto\b', t) or "non-stop" in t or "nonstop" in t:
            return 0
        return "N"

    try:
        # PLAN A: Contenedores de itinerario (textContent completo, no solo 1er span)
        for xp in (
            './/a[contains(@id, "itinerary-modal")]',
            './/div[contains(@class, "ItineraryWrapper")]',
            './/span[contains(translate(., "PARADADIRECTOESCALA", "paradadirectoescala"), "parada") or contains(translate(., "PARADADIRECTOESCALA", "paradadirectoescala"), "directo") or contains(translate(., "PARADADIRECTOESCALA", "paradadirectoescala"), "escala")]',
        ):
            els = item.find_elements(By.XPATH, xp)
            for el in els:
                txt = (el.get_attribute("textContent") or el.text or "").strip()
                res = _parse_stops_text(txt)
                if res != "N":
                    datos["escalas"] = res
                    break
            if datos["escalas"] != "N":
                break

        # PLAN B: Fallback sobre el texto completo del header de la tarjeta
        if datos["escalas"] == "N":
            full_txt = (item.get_attribute("textContent") or item.text or "").strip()
            datos["escalas"] = _parse_stops_text(full_txt)
    except Exception:
        print(f"⚠️ No se pudo extraer escalas para vuelo #{idx}")

    return datos

def get_flights_list(driver, wait):
    try:
        # El selector de la lista OL parece correcto según tu HTML: <ol aria-label="Vuelos disponibles.">
        wait.until(EC.presence_of_element_located((By.CSS_SELECTOR, 'ol[aria-label="Vuelos disponibles."] li')))
    except TimeoutException:
        print("Timeout esperando vuelos o no hay vuelos disponibles.")
        return []

    # Buscamos los LI directos dentro del OL
    items = driver.find_elements(By.CSS_SELECTOR, 'ol[aria-label="Vuelos disponibles."] > li')

    results = []
    for idx, item in enumerate(items):
        if not item.is_displayed():
            continue
        data = parse_flight_item(item, idx)
        if data and not (
            data["hora_salida"] == "N" and
            (data["precio"] == "N" or data["precio"] == 0)
        ):
            results.append(data)
    return results

# 3️⃣ Procesar resultados de un solo día
def procesar_dia(driver, wait, current_date: date):
    driver.execute_script("window.scrollTo(0, 0);")
    time.sleep(1)
    
    flujo = generals.esperar_y_determinar_flujo(driver, wait)
    
    if flujo == "normal":
        day_results = generals.get_flights_list(driver, wait)
    elif flujo == "error":
        print("⚠️ Flujo de error - no hay vuelos, usando modificar búsqueda")
        day_results = []
    else:
        print("❌ Timeout - no se pudo determinar el estado")
        day_results = []
    
    fecha_display = f"{current_date.day:02d}/{current_date.month:02d}/{current_date.year}"
    
    return {
        "fecha": fecha_display,
        "vuelos": day_results,
        "flujo": flujo
    }

def getFlightInfo(origin: str, destiny: str, month: int, day: int, year: int, cantidad_de_dias):
    driver, wait = generals.iniciarDriver("https://www.latamairlines.com/cl/es")
    
    try:
        # Iniciamos la búsqueda normal (sin sleeps exagerados)
        generals.completeFirstInputs(wait, origin, destiny)
        generals.completeFirstSearch(wait, day, month, year)
        generals.close_extra_windows(driver, wait)
        
        all_results = []
        current_date = date(year, month, day)
        num_days = cantidad_de_dias + 1 
        
        for dia in range(num_days):
            
            # 1. Intentamos extraer la info
            resultado_dia = generals.procesar_dia(driver, wait, current_date)
            
            # ============================================================
            # LÓGICA DE "SALTO DEL DÍA 0"
            # ============================================================
            if dia == 0 and len(resultado_dia["vuelos"]) == 0:
                
                # Forzamos avance usando el flujo de error (calendario) o normal
                # Generalmente en el día 0, si falla, es mejor usar el método del calendario (error flow)
                siguiente = generals.avanzar_dia(driver, wait, "error", current_date)
                
                if siguiente:
                    current_date = siguiente
                    # OJO: No guardamos nada en all_results para no tener un día vacío
                    continue 
                else:
                    print("❌ No se pudo avanzar desde el día 0. Abortando.")
                    break
            # ============================================================

            # Guardar resultados (Si no es el día 0 fallido)
            all_results.append({
                "dia": dia,
                "fecha": resultado_dia["fecha"],
                "vuelos": resultado_dia["vuelos"]
            })
            
            # Avanzar al siguiente día si no es el último
            if dia < num_days - 1:
                siguiente = generals.avanzar_dia(driver, wait, resultado_dia["flujo"], current_date)
                if siguiente:
                    current_date = siguiente
                else:
                    break

    except Exception as e:
        print(f"❌ Error general en getFlightInfo: {e}")
    finally:
        driver.quit()

    return all_results