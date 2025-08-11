from playwright.sync_api import Page
from utils.logger import logger

def extraer_clasificacion_sync(page: Page) -> dict:
    try:
        # Ir a la página de clasificación
        page.goto("https://mister.mundodeportivo.com/standings")
        page.goto("https://mister.mundodeportivo.com/standings")
        print("➡️ Después de ir a /standings, URL actual:", page.url)
        page.screenshot(path="debug_standings.png", full_page=True)

        page.wait_for_selector("div.player-row", timeout=10000)
        logger.info("✅ Página de clasificación cargada correctamente")

        # Extraer número de jornada activa (si estuviera seleccionada)
        try:
            jornada_tab = page.query_selector('button.tab.active[data-tab="gameweek"]')
            jornada = jornada_tab.inner_text().strip() if jornada_tab else "General"
        except Exception:
            jornada = "General"

        # Extraer jugadores
        rows = page.query_selector_all("div.player-row")
        clasificacion = []

        for row in rows:
            try:
                a_tag = row.query_selector("a.user")
                url = a_tag.get_attribute("href") if a_tag else None
                nombre = row.query_selector(".name").inner_text().strip()
                datos = row.query_selector(".played").inner_text().strip()  # Ej: "15 jugadores · € 78.966.000"
                puntos = row.query_selector(".points").inner_text().strip().replace("Pts", "").strip()

                # Separar jugadores y millones
                jugadores, millones = datos.split("·")
                jugadores = jugadores.strip()
                millones = millones.strip().replace("€", "").replace(".", "").replace(",", ".")

                clasificacion.append({
                    "nombre": nombre,
                    "url": url,
                    "jugadores": jugadores,
                    "millones": float(millones),
                    "puntos": int(puntos) if puntos.isdigit() else 0
                })
            except Exception as e:
                logger.warning(f"⚠️ Error extrayendo fila de jugador: {e}")

        return {f"jornada_{jornada}": clasificacion}

    except Exception as e:
        logger.error(f"❌ Error al extraer la clasificación: {e}")
        return {"error": str(e)}
