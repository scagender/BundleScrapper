import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
import time
from datetime import date, timedelta
from selenium.common.exceptions import TimeoutException
import re
import subprocess
import platform
import shutil

def createChromeConfiguration():
    options = uc.ChromeOptions()
    options.add_argument("--no-first-run")
    options.add_argument("--disable-popup-blocking")
    options.add_argument("--disable-blink-features=AutomationControlled")
    options.add_argument("--start-maximized")
    options.add_argument("--force-device-scale-factor=1.1")
    options.page_load_strategy = 'eager'
    return options


def detect_chrome_major_version():
    """Detecta la versión mayor de Chrome instalada; None si no se puede."""
    candidates = []
    system = platform.system()
    if system == "Darwin":
        candidates.append("/Applications/Google Chrome.app/Contents/MacOS/Google Chrome")
    elif system == "Windows":
        candidates.extend([
            r"C:\Program Files\Google\Chrome\Application\chrome.exe",
            r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        ])
    else:
        for name in ("google-chrome", "google-chrome-stable", "chromium", "chromium-browser"):
            path = shutil.which(name)
            if path:
                candidates.append(path)

    for chrome_path in candidates:
        try:
            out = subprocess.check_output([chrome_path, "--version"], stderr=subprocess.STDOUT, text=True)
            match = re.search(r'(\d+)\.', out)
            if match:
                return int(match.group(1))
        except Exception:
            continue
    return None


def iniciarDriver(url: str, options=None, tiempo_espera: int = 40):
    if options is None:
        options = createChromeConfiguration()

    version_main = detect_chrome_major_version()
    if version_main:
        print(f"Chrome detectado: versión mayor {version_main}")
        driver = uc.Chrome(options=options, version_main=version_main)
    else:
        print("No se detectó versión de Chrome; dejando que undetected_chromedriver la resuelva...")
        driver = uc.Chrome(options=options)

    wait = WebDriverWait(driver, tiempo_espera)
    time.sleep(2)
    target = url or "https://www.latamairlines.com/cl/es"
    driver.get(target)
    return driver, wait

def clear_and_type(driver_or_element, text, driver=None):
    """Limpia un input y escribe texto. Acepta (element, text) o usa driver para JS focus."""
    element = driver_or_element
    drv = driver or getattr(element, "_parent", None)
    modifier = Keys.COMMAND if platform.system() == "Darwin" else Keys.CONTROL
    try:
        if drv:
            drv.execute_script("arguments[0].scrollIntoView({block:'center'}); arguments[0].focus();", element)
            drv.execute_script("arguments[0].click();", element)
        else:
            element.click()
    except Exception:
        if drv:
            drv.execute_script("arguments[0].focus();", element)
    element.send_keys(modifier, "a")
    element.send_keys(Keys.BACKSPACE)
    time.sleep(0.1)
    element.send_keys(text)
    time.sleep(0.3)

def select_suggestion(wait, iata_code):
    driver = wait._driver
    code = iata_code.lower()
    short_wait = WebDriverWait(driver, 2.5)
    xpaths = [
        f'//span[contains(@data-testid, "{code}_") and contains(@data-testid, "_airport")]',
        f'//*[contains(@data-testid, "{code}") and contains(@data-testid, "airport")]',
        f'//li[contains(@data-testid, "{code}")]//span',
        f'//button[contains(@data-testid, "{code}")]//span',
        f'//ul[@role="listbox"]//li[.//*[contains(translate(., "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "{code}")]]',
        f'//li[@role="option"][.//*[contains(translate(., "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "{code}")]]',
        f'//span[contains(translate(text(), "ABCDEFGHIJKLMNOPQRSTUVWXYZ", "abcdefghijklmnopqrstuvwxyz"), "{code}")]',
    ]
    last_err = None
    for idx, xpath in enumerate(xpaths):
        try:
            if idx < 2:
                suggestion = short_wait.until(EC.presence_of_element_located((By.XPATH, xpath)))
            else:
                found = driver.find_elements(By.XPATH, xpath)
                if not found:
                    continue
                suggestion = found[0]
            driver.execute_script("arguments[0].click();", suggestion)
            time.sleep(0.25)
            return
        except Exception as e:
            last_err = e
            continue

    # Último recurso: Enter / flecha abajo + Enter
    try:
        active = driver.switch_to.active_element
        active.send_keys(Keys.ARROW_DOWN)
        time.sleep(0.15)
        active.send_keys(Keys.ENTER)
        time.sleep(0.25)
        return
    except Exception:
        pass

    print(f"No se encontró sugerencia de aeropuerto para {iata_code}: {last_err}")
    raise TimeoutException(f"Airport suggestion not found for {iata_code}")

def open_one_way_and_calendar(wait):
    driver = wait._driver
    one_way_button = wait.until(EC.presence_of_element_located((By.ID, "fsb-one-way")))
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", one_way_button)
    driver.execute_script("arguments[0].click();", one_way_button)
    time.sleep(0.25)


def seleccionar_dia(driver, date):
    # Construir label en el mismo formato que el aria-label
    label = date.strftime("%A, %-d de %B de %Y")  # ej: "martes, 26 de agosto de 2025"
    
    # Buscar el <td> con ese aria-label
    day_cell = driver.find_element(By.CSS_SELECTOR, f'td[aria-label="{label}"]')
    day_cell.click()


def select_month(wait, month, year):
    MONTHS_ES = {
        1: "enero", 2: "febrero", 3: "marzo", 4: "abril", 5: "mayo", 6: "junio",
        7: "julio", 8: "agosto", 9: "septiembre", 10: "octubre",
        11: "noviembre", 12: "diciembre"
    }
    month_name = MONTHS_ES[month]
    mes_actual = "diciembre"  # TODO: detectar mes actual dinámicamente

    full_month_button = wait.until(EC.element_to_be_clickable((By.ID, f"{month}-{year}")))
    full_month_button.click()

    month_button = wait.until(EC.element_to_be_clickable((By.ID, f"month-{month_name}")))
    month_button.click()


def ensure_search_form_expanded(driver, wait):
    """Asegura que el formulario de búsqueda (fsb-form) esté expandido."""
    try:
        dep = driver.find_elements(By.ID, "fsb-departure--text-field")
        if dep and dep[0].is_displayed():
            return
        toggle = driver.find_elements(By.ID, "fsb-form-toggle")
        if toggle and toggle[0].is_displayed():
            driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", toggle[0])
            driver.execute_script("arguments[0].click();", toggle[0])
            time.sleep(0.8)
    except Exception:
        pass


def select_day(wait, day, month, year):
    driver = wait._driver
    ensure_search_form_expanded(driver, wait)
    date_input = wait.until(EC.presence_of_element_located((By.ID, "fsb-departure--text-field")))
    driver.execute_script("arguments[0].scrollIntoView({block: 'center'});", date_input)
    driver.execute_script("arguments[0].click();", date_input)

    # 1. Pausa breve para que el calendario termine de montar
    time.sleep(0.5)

    day_str = f"{year}-{month:02d}-{day:02d}"
    day_xpath = f'//button[@id="date-{day_str}"]'

    # Si la fecha está varios meses adelante, avanzar el calendario si es necesario
    day_span = None
    for _ in range(12):
        found = driver.find_elements(By.XPATH, day_xpath)
        if found:
            day_span = found[0]
            break
        next_btns = driver.find_elements(
            By.XPATH,
            '//div[contains(@id,"calendar") or contains(@data-testid,"calendar") or @role="dialog"]'
            '//button[contains(@aria-label,"siguiente") or contains(@aria-label,"Siguiente") '
            'or contains(@aria-label,"Avanzar") or contains(@aria-label,"Next") '
            'or contains(@data-testid,"next")]'
        )
        clicked_next = False
        for btn in next_btns:
            if btn.is_displayed() and btn.is_enabled():
                driver.execute_script("arguments[0].click();", btn)
                time.sleep(0.4)
                clicked_next = True
                break
        if not clicked_next:
            break

    if day_span is None:
        day_span = wait.until(EC.presence_of_element_located((By.XPATH, day_xpath)))

    # 2. El clic invencible
    driver.execute_script("arguments[0].click();", day_span)

    # 3. Pausa breve para que LATAM registre la fecha antes de presionar Buscar
    time.sleep(0.5)


def click_search_button(wait):
    driver = wait._driver
    dismiss_cookies_and_banners(driver)
    search_button = wait.until(EC.presence_of_element_located((By.ID, "fsb-search-flights")))
    driver.execute_script("arguments[0].click();", search_button)


def completeFirstSearch(wait, day, month, year):
    ##select_month(wait, month, year)
    select_day(wait, day, month, year)
    click_search_button(wait)

def dismiss_cookies_and_banners(driver):
    """Cierra solo banners de cookies / popups de login y tooltips informativos sin tocar el buscador."""
    selectors = [
        (By.ID, "country-suggestion-reject-change"),
        (By.CSS_SELECTOR, "[data-testid='country-suggestion-reject-change--button']"),
        (By.XPATH, "//button[contains(., 'Continuar en LATAM')]"),
        (By.ID, "onetrust-accept-btn-handler"),
        (By.CSS_SELECTOR, "button#onetrust-accept-btn-handler"),
        (By.CSS_SELECTOR, "[data-testid='cookie-banner-accept']"),
        (By.XPATH, "//*[contains(text(), 'Nueva forma de viajar')]/ancestor::*[.//button][1]//button"),
    ]
    for by, sel in selectors:
        try:
            els = driver.find_elements(by, sel)
            for el in els[:2]:
                if el.is_displayed():
                    driver.execute_script("arguments[0].click();", el)
                    time.sleep(0.3)
        except Exception:
            continue

    # Remover overlays de login / cookies / backdrops residuales del DOM sin disparar clics peligrosos
    try:
        driver.execute_script("""
            const ids = ['login-incentive-popper', 'onetrust-banner-sdk'];
            ids.forEach(id => { const n = document.getElementById(id); if (n) n.remove(); });
            document.querySelectorAll('[data-testid="login-incentive-popper--card"]').forEach(n => n.remove());
        """)
    except Exception:
        pass


def _fill_airport_field(driver, wait, field_id, iata_code):
    """Llena un input de aeropuerto y verifica que quedó seleccionado."""
    for intento in range(2):
        ensure_search_form_expanded(driver, wait)
        dismiss_cookies_and_banners(driver)
        field = wait.until(EC.visibility_of_element_located((By.ID, field_id)))
        clear_and_type(field, iata_code, driver=driver)
        select_suggestion(wait, iata_code)
        time.sleep(0.4)
        val = (field.get_attribute("value") or "").strip()
        if val and iata_code.upper() in val.upper():
            return
        if intento == 0:
            time.sleep(0.6)


def completeFirstInputs(wait, origin, destiny):
    driver = wait._driver
    dismiss_cookies_and_banners(driver)
    time.sleep(0.4)

    # Asegurar el buscador expandido ANTES de interactuar con los inputs
    ensure_search_form_expanded(driver, wait)
    dismiss_cookies_and_banners(driver)

    # Solo ida primero para evitar overlays del dropdown de origen
    open_one_way_and_calendar(wait)
    ensure_search_form_expanded(driver, wait)

    _fill_airport_field(driver, wait, "fsb-origin--text-field", origin)
    _fill_airport_field(driver, wait, "fsb-destination--text-field", destiny)
    time.sleep(0.2)
    ensure_search_form_expanded(driver, wait)

def close_extra_windows(driver, wait, timeout=5.0):
    """Cierra ventanas extra (ej. booking.com en LATAM PE) y deja activa la pestaña de ofertas-vuelos."""
    end = time.time() + timeout
    while time.time() < end:
        if len(driver.window_handles) >= 2:
            break
        try:
            if "ofertas-vuelos" in (driver.current_url or ""):
                return
        except Exception:
            pass
        time.sleep(0.25)

    if len(driver.window_handles) < 2:
        return

    # Esperar breve instante para que se resuelvan las URLs de las pestañas (ofertas vs booking.com)
    time.sleep(1.0)

    handles = list(driver.window_handles)
    flight_window = None

    # 1. Prioridad máxima: la pestaña que tiene ofertas-vuelos
    for handle in handles:
        driver.switch_to.window(handle)
        url = driver.current_url or ""
        if "latamairlines.com" in url and ("ofertas-vuelos" in url or "origin=" in url):
            flight_window = handle
            break

    # 2. Si aún está cargando, preferir la pestaña más nueva de latamairlines.com (la vieja suele redirigir a booking.com)
    if not flight_window:
        for handle in reversed(handles):
            driver.switch_to.window(handle)
            url = driver.current_url or ""
            if "latamairlines.com" in url:
                flight_window = handle
                break

    if not flight_window:
        flight_window = handles[-1]

    for handle in handles:
        if handle != flight_window:
            try:
                driver.switch_to.window(handle)
                driver.close()
            except Exception:
                pass

    driver.switch_to.window(flight_window)

def try_click_next_day_carousel(driver, wait):
    """
    Intenta hacer click en el carrusel para avanzar al siguiente día
    """
    carousel_selectors = [
        "#date-carousel-item-4",
        "//button[@id='date-carousel-item-4']",
        "//div[@id='date-carousel-item-4']",
        "//*[contains(@class, 'carousel')]//button[contains(@class, 'next')]",
        "//*[contains(@data-testid, 'next-day')]"
    ]
    
    for selector in carousel_selectors:
        try:
            if selector.startswith("//"):
                next_day_btn = driver.find_element(By.XPATH, selector)
            else:
                next_day_btn = driver.find_element(By.CSS_SELECTOR, selector)
            
            if next_day_btn.is_enabled():
                driver.execute_script("arguments[0].click();", next_day_btn)
                time.sleep(2)
                return True
        except:
            continue
    
    print("⚠️ No se pudo hacer click en el carrusel")
    return False

def select_next_day_in_error_flow(driver, wait, start_day, month, year, ciclo=0):
    """
    Maneja el flujo cuando no hay vuelos disponibles, optimizando la detección del formulario.
    """
    try:
        
        # Calcular fecha objetivo (día inicial + ciclos transcurridos + 1)
        current_date = date(year, month, start_day)
        target_date = current_date + timedelta(days=ciclo + 1)

        # Definir selectores para los inputs de fecha y botón de modificar búsqueda
        date_input_ids = ["departureDate", "fsb-departure--text-field", "departure-date"]
        modificar_selectors = [
            "//div[@role='link' and .//span[text()='Modificar búsqueda']]",
            "//button[contains(text(), 'Modificar búsqueda')]",
            "//a[contains(text(), 'Modificar búsqueda')]",
            "//*[contains(text(), 'Modificar búsqueda')]",
            "//div[contains(text(), 'Modificar búsqueda')]"
        ]

        # Función para buscar el primer elemento disponible (input de fecha o botón de modificar)
        def find_form_or_button(driver):
            for input_id in date_input_ids:
                elements = driver.find_elements(By.ID, input_id)
                if elements and elements[0].is_displayed() and elements[0].is_enabled():
                    return elements[0], "date_input"
            for selector in modificar_selectors:
                elements = driver.find_elements(By.XPATH, selector)
                if elements and elements[0].is_displayed() and elements[0].is_enabled():
                    return elements[0], "modificar_busqueda"
            return None, None

        # Esperar hasta que se encuentre un input de fecha o un botón de modificar
        try:
            element, element_type = wait.until(lambda d: find_form_or_button(d))
            if element_type == "date_input":
                date_input = element
            elif element_type == "modificar_busqueda":
                driver.execute_script("arguments[0].click();", element)
                time.sleep(2)
                # Buscar input de fecha tras abrir formulario
                date_input = None
                for input_id in date_input_ids:
                    try:
                        date_input = wait.until(EC.element_to_be_clickable((By.ID, input_id)))
                        break
                    except TimeoutException:
                        continue
                if not date_input:
                    print("❌ No se encontró el input de fecha tras clic en 'Modificar búsqueda'")
                    return target_date.day, target_date.month, target_date.year
            else:
                print("❌ No se encontró ni input de fecha ni botón 'Modificar búsqueda'")
                return target_date.day, target_date.month, target_date.year
        except TimeoutException:
            print("❌ Timeout: No se encontró ni input de fecha ni botón 'Modificar búsqueda'")
            return target_date.day, target_date.month, target_date.year

        # Clic en el input de fecha para abrir el calendario
        date_input.click()
        time.sleep(1)

        # Construir aria_label para el calendario
        DAYS_ES = {
            0: "lunes", 1: "martes", 2: "miércoles", 3: "jueves", 4: "viernes",
            5: "sábado", 6: "domingo"
        }
        MONTHS_ES = {
            1: "enero", 2: "febrero", 3: "marzo", 4: "abril", 5: "mayo", 6: "junio",
            7: "julio", 8: "agosto", 9: "septiembre", 10: "octubre", 11: "noviembre", 12: "diciembre"
        }

        # Función auxiliar para generar el aria-label rápidamente
        def get_aria_label_base(date_obj):
            weekday_name = DAYS_ES[date_obj.weekday()]
            month_name = MONTHS_ES[date_obj.month]
            return f"{weekday_name}, {date_obj.day} de {month_name} de {date_obj.year}"
        
        # 1. Construir xpath del día objetivo
        aria_label_target = get_aria_label_base(target_date)
        day_xpath_target = f'//td[@role="button" and @aria-label="{aria_label_target}"]'

        # 2. Seleccionar el día en el calendario con la nueva lógica
        try:
            # Usamos 'presence_of_element_located' porque si está seleccionado, 
            # Selenium podría considerarlo "no interactuable" temporalmente.
            day_cell = wait.until(EC.presence_of_element_located((By.XPATH, day_xpath_target)))
            
            # Chequeamos si está seleccionado leyendo el aria-selected o si el aria-label cambió
            aria_actual = day_cell.get_attribute("aria-label").lower()
            is_selected = day_cell.get_attribute("aria-selected") == "true" or "seleccionad" in aria_actual
            
            if is_selected:
                print(f"⚠️ El día {target_date.day} ya estaba seleccionado. Clickeando el día siguiente primero...")
                
                # Calcular el día siguiente
                next_date = target_date + timedelta(days=1)
                aria_label_next = get_aria_label_base(next_date)
                day_xpath_next = f'//td[contains(@aria-label, "{aria_label_next}")]'
                
                # Buscar y forzar clic en el día siguiente usando JavaScript 
                # (JS click evita errores de "elemento no clickeable" o interceptado)
                next_day_cell = wait.until(EC.presence_of_element_located((By.XPATH, day_xpath_next)))
                driver.execute_script("arguments[0].click();", next_day_cell)
                time.sleep(1.5) # Pausa vital para que el frontend reaccione
                
                # Volver a buscar nuestro día original (el DOM se refrescó, hay que buscarlo de nuevo)
                day_cell = wait.until(EC.presence_of_element_located((By.XPATH, day_xpath_target)))
                driver.execute_script("arguments[0].click();", day_cell)
            else:
                # Clic normal forzado con JS
                driver.execute_script("arguments[0].click();", day_cell)

        except TimeoutException:
            print(f"❌ No se encontró el día en calendario ni siquiera con contains: {aria_label_target}")
            return target_date.day, target_date.month, target_date.year

        time.sleep(2)

        # Buscar y clicar botón de búsqueda
        search_selectors = [
            "//button[@id='btnSearchCTA']",
            "//button[@data-testid='btnSearchCTA--button']",
            "//button[.//span[contains(text(), 'Buscar')]]",
            "//button[.//span[contains(text(), 'Buscar vuelos')]]"
        ]

        search_button = None
        for selector in search_selectors:
            try:
                search_button = wait.until(EC.element_to_be_clickable((By.XPATH, selector)))
                break
            except TimeoutException:
                continue

        if search_button:
            driver.execute_script("arguments[0].click();", search_button)
            time.sleep(3)
        else:
            print("⚠️ No se encontró el botón de búsqueda")

        return target_date.day, target_date.month, target_date.year

    except Exception as e:
        print(f"❌ Error en flujo de error: {e}")
        return target_date.day, target_date.month, target_date.year

# 4️⃣ Avanzar al siguiente día
def avanzar_dia(driver, wait, flujo, current_date: date):
    if flujo == "normal":
        advanced = try_click_next_day_carousel(driver, wait)
        if advanced:
            return current_date + timedelta(days=1)
        else:
            return None
    else:
        next_day, next_month, next_year = select_next_day_in_error_flow(
            driver, wait, current_date.day, current_date.month, current_date.year, ciclo=0
        )
        return date(next_year, next_month, next_day)


def esperar_y_determinar_flujo(driver, wait, timeout=30):
    def _has_visible_error(d):
        candidates = d.find_elements(
            By.XPATH,
            "//*[not(self::script) and not(self::style) and "
            "(contains(text(), 'No encontramos vuelos') or contains(text(), 'no flights found') "
            "or contains(text(), 'No hay vuelos disponibles'))]"
        )
        return any(el.is_displayed() for el in candidates)

    def _has_loaded_flights(d):
        # Esperar tarjetas reales (no solo skeletons dentro de CenterWrapperBodyFlights)
        cards = d.find_elements(By.CSS_SELECTOR, 'ol[aria-label="Vuelos disponibles."] > li')
        if any(c.is_displayed() for c in cards):
            return True
        headers = d.find_elements(By.CSS_SELECTOR, '[data-testid^="wrapper-card-header"]')
        return any(h.is_displayed() for h in headers)

    try:
        local_wait = WebDriverWait(driver, timeout)
        estado = local_wait.until(
            lambda d: "normal" if _has_loaded_flights(d) else ("error" if _has_visible_error(d) else False)
        )
        if estado == "error":
            print("⚠️ Página indica que no hay vuelos, flujo especial.")
        return estado
    except TimeoutException:
        print("❌ Timeout esperando que cargue el contenido de vuelos.")
        return "error"
    

def click_element(wait, by, selector, description, timeout=5):
    """Intenta hacer click esperando a que el elemento sea clickable."""
    try:
        element = wait.until(
            EC.element_to_be_clickable((by, selector))
        )
        element.click()
        time.sleep(2) # Pausa técnica para animaciones de LATAM
        return True
    except TimeoutException:
        print(f"⚠️ No apareció o no fue clickable: {description} (Saltando o falló)")
        return False
    except Exception as e:
        print(f"❌ Error en {description}: {e}")
        return False
    
def clean_price(text, default_currency=None):
    """
    Extrae y convierte cualquier precio (CLP o USD) de un texto a número puro (int o float).
    Ej: "clp 101.254" -> 101254 (int)
    Ej: "US$ 24.90" / "USD 1,200.50" / "USD 1.200,50" -> 24.9 / 1200.5 (float)
    """
    if not text:
        return 0
    text = text.lower()

    # 1. Identificar si es USD o CLP explícitamente
    is_usd = any(x in text for x in ["usd", "us$", "dólar", "dolar", "u$s"])
    is_clp = any(x in text for x in ["clp", "pesos", "chilenos"])

    if not is_usd and not is_clp and default_currency:
        if default_currency.upper() == "USD":
            is_usd = True
        elif default_currency.upper() == "CLP":
            is_clp = True

    # 2. Extraer solo la parte numérica (dígitos, puntos y comas)
    match = re.search(r'\d[\d\,\.]*', text)
    if not match:
        return 0
    raw_num = match.group(0).rstrip('.,')

    # 3. Inferencia si no hay moneda explícita
    if not is_usd and not is_clp:
        if re.search(r'[\.\,]\d{2}$', raw_num):
            is_usd = True
        else:
            is_clp = True

    # 4. Parseo final de la moneda
    if is_usd:
        if ',' in raw_num and '.' in raw_num:
            # Si la coma está al final ("1.200,50"), punto es miles y coma es decimal
            if raw_num.rfind(',') > raw_num.rfind('.'):
                raw_num = raw_num.replace('.', '').replace(',', '.')
            else:
                raw_num = raw_num.replace(',', '')
        elif ',' in raw_num:
            if re.search(r'\,\d{1,2}$', raw_num):
                raw_num = raw_num.replace(',', '.')
            else:
                raw_num = raw_num.replace(',', '')
        elif '.' in raw_num:
            # Si es "1.200" (3 dígitos exactos tras punto), es separador de miles en locale ES
            if re.search(r'\.\d{3}$', raw_num):
                raw_num = raw_num.replace('.', '')
        try:
            val = round(float(raw_num), 2)
            return int(val) if val.is_integer() else val
        except Exception:
            return 0
    else:
        raw_num = raw_num.replace('.', '').replace(',', '')
        try:
            return int(raw_num)
        except Exception:
            return 0