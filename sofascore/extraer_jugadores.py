# -*- coding: utf-8 -*-
import os, time, random, json
import pymysql
from typing import List, Dict, Any, Tuple
from playwright.sync_api import sync_playwright

# -------- Config DB (ajusta si ejecutas fuera de Docker) --------
DB_HOST = os.getenv("DB_HOST", "127.0.0.1")
DB_NAME = os.getenv("DB_NAME", "appdb")
DB_USER = os.getenv("DB_USER", "root")
DB_PASS = os.getenv("DB_PASS", "supersegura")  # <-- cámbiala o usa env

# -------- Playwright / anti-403 --------
HEADLESS = True
SLEEP_BETWEEN = (0.6, 1.1)
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/138.0.0.0 Safari/537.36")
X_REQUESTED_WITH = "9a9114"

def sleep_human():
    time.sleep(random.uniform(*SLEEP_BETWEEN))

# -------- DB helpers --------
def get_conn():
    return pymysql.connect(
        host=DB_HOST, user=DB_USER, password=DB_PASS,
        database=DB_NAME, charset="utf8mb4", autocommit=False
    )

def fetch_teams(conn) -> List[Tuple[int,int,str]]:
    # devuelve (id_equipo, id_sofascore, nombre)
    with conn.cursor() as cur:
        cur.execute("SELECT id, id_sofascore, nombre FROM sofascore_equipos ORDER BY id;")
        return list(cur.fetchall())

def upsert_player(conn, nombre: str, id_equipo: int, id_sofa_player: int):
    sql = """
    INSERT INTO sofascore_jugadores (nombre_jugador, id_equipo, id_sofascore_player)
    VALUES (%s, %s, %s)
    ON DUPLICATE KEY UPDATE
      nombre_jugador = VALUES(nombre_jugador),
      id_equipo = VALUES(id_equipo);
    """
    with conn.cursor() as cur:
        cur.execute(sql, (nombre, id_equipo, id_sofa_player))

# -------- Sofascore scraping (en contexto del navegador) --------
def fetch_team_players(page, team_sofa_id: int) -> List[Dict[str, Any]]:
    """
    Devuelve una lista de { 'id': <playerId>, 'name': <playerName> } para el equipo.
    Se hace la petición desde el propio navegador para heredar cookies y evitar 403.
    """
    # 1) “calentar” sesión y cargar la página del equipo
    page.goto("https://www.sofascore.com/", wait_until="domcontentloaded")
    sleep_human()
    page.goto(f"https://www.sofascore.com/team/football/x/{team_sofa_id}", wait_until="domcontentloaded")
    try:
        page.wait_for_load_state("networkidle", timeout=12000)
    except Exception:
        pass
    sleep_human()

    # 2) Llamada interna a la API de plantilla del equipo
    #    Nota: este endpoint es el que usa la propia web para la “Plantilla”.
    url = f"https://www.sofascore.com/api/v1/team/{team_sofa_id}/players"
    js = """
    async ({ url, xrw }) => {
      const r = await fetch(url, {
        credentials: 'include',
        headers: { 'Accept': '*/*', 'x-requested-with': xrw }
      });
      const text = await r.text();
      return { status: r.status, text };
    }
    """
    res = page.evaluate(js, {"url": url, "xrw": X_REQUESTED_WITH})
    if res["status"] != 200:
        raise RuntimeError(f"HTTP {res['status']} al pedir plantilla del equipo {team_sofa_id}")

    data = json.loads(res["text"]) or {}
    players = data.get("players") or data.get("squad") or []  # por si cambia la clave
    out = []
    for p in players:
        pid = p.get("id") or p.get("player", {}).get("id")
        name = p.get("name") or p.get("player", {}).get("name")
        if pid and name:
            out.append({"id": int(pid), "name": name})
    return out

# -------- Main --------
def main():
    with get_conn() as conn:
        teams = fetch_teams(conn)
        if not teams:
            print("No hay equipos en sofascore_equipos.")
            return

        inserted, updated, errors = 0, 0, 0

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=HEADLESS)
            ctx = browser.new_context(locale="es-ES", user_agent=UA)
            page = ctx.new_page()

            for id_equipo, id_sofa, nombre_equipo in teams:
                try:
                    jugadores = fetch_team_players(page, id_sofa)
                    print(f"[{nombre_equipo}] jugadores encontrados: {len(jugadores)}")
                    for j in jugadores:
                        before = conn.affected_rows()  # snapshot para diferenciar insert/update
                        upsert_player(conn, j["name"], id_equipo, j["id"])
                        # pymysql no da insert/update directo, pero podemos deducir con ROW_COUNT() si quisieras.
                    conn.commit()
                except Exception as e:
                    errors += 1
                    conn.rollback()
                    print(f"ERROR con {nombre_equipo} ({id_sofa}): {e}")
                sleep_human()

            browser.close()

    print("Finalizado.")

if __name__ == "__main__":
    main()
