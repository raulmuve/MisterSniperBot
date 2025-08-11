# -*- coding: utf-8 -*-
"""
Consulta SofaScore como un navegador con Playwright y saca la tabla:
Jugador | Competición | ... | 11 Titular?
"""

import time, random, json
from typing import Dict, Any, List, Optional
from playwright.sync_api import sync_playwright

# --- Config ---
HEADLESS = True
SLEEP_BETWEEN = (0.6, 1.2)
UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
      "AppleWebKit/537.36 (KHTML, like Gecko) "
      "Chrome/138.0.0.0 Safari/537.36")
X_REQUESTED_WITH = "9a9114"

JUGADORES = {
    "Nico Williams": 1085400,
    "Iñaki Aspas": 19356,
    "Rodrygo": 910536,
    "Pépé": 593526,
    "Karrikaburu": 1099175,
    "M. Arambarri": 385888,
    "Camavinga": 973887,
    "Jon Guridi": 788141,
    "Joan Jordan": 591750,
    "Zakharyan": 1066045,
    "Cervi": 557008,
    "Ratlu": 965031,
    "Luis Gayà": 227922,
    "Alderete": 805137,
    "Firpo": 914835,
    "Pubill": 1094106,
    "Cruz": 897902,
    "Yaakobishvill": 1471513,
    "Rubio (español)": 934351,
    "Unai Eguiluz": 1391374
}


# --- Utilidades ---
def sleep_human():
    time.sleep(random.uniform(*SLEEP_BETWEEN))

def media_rating(total_rating: float, count_rating: float) -> float:
    return round((total_rating or 0.0) / count_rating, 2) if count_rating else 0.0

def temporada_liga_o_liga2(seasons: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    """Devuelve la temporada más reciente de LaLiga o LaLiga 2."""
    if not seasons:
        return None
    club = [s for s in seasons if not (s.get("team") or {}).get("national", False)]
    club = [s for s in club if (s.get("uniqueTournament") or {}).get("name", "") in ("LaLiga", "LaLiga 2")]
    if not club:
        return None
    club.sort(key=lambda s: ((s.get("startYear") or 0), (s.get("endYear") or 0)), reverse=True)
    return club[0]

def fetch_matchtype_overall(page, player_id: int) -> Dict[str, Any]:
    page.goto("https://www.sofascore.com/", wait_until="domcontentloaded")
    sleep_human()
    page.goto(f"https://www.sofascore.com/es/football/player/x/{player_id}", wait_until="domcontentloaded")
    try:
        page.wait_for_load_state("networkidle", timeout=12000)
    except Exception:
        pass
    sleep_human()

    url = f"https://www.sofascore.com/api/v1/player/{player_id}/statistics/match-type/overall"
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
        raise RuntimeError(f"HTTP {res['status']} en match-type/overall")
    return json.loads(res["text"])

def procesar_estadisticas(st: Dict[str, Any], name: str, comp: str) -> Dict[str, Any]:
    appearances = int(st.get("appearances") or 0)
    minutes = int(st.get("minutesPlayed") or 0)
    avg = media_rating(st.get("totalRating") or 0, st.get("countRating") or 0)
    goles = int(st.get("goals") or 0)
    asist = int(st.get("assists") or 0)

    amarillas = int(st.get("yellowCards") or 0)
    am_roja = int(st.get("yellowRedCards") or 0)
    rojas = int(st.get("redCards") or 0)
    min_goal = st.get("minutesPerGoal") or "-"
    min_asist = st.get("minutesPerAssist") or "-"
    tiros = int(st.get("totalShots") or 0)
    tiros_puerta = int(st.get("shotsOnTarget") or 0)
    duelos_g = int(st.get("duelsWon") or 0)
    duelos_t = int(st.get("duelsTotal") or 0)
    entradas = int(st.get("tackles") or 0)
    intercep = int(st.get("interceptions") or 0)
    pases_clave = int(st.get("keyPasses") or 0)
    ocas_creadas = int(st.get("bigChancesCreated") or 0)
    pen_gol = int(st.get("penaltyGoals") or 0)
    pen_fall = int(st.get("penaltyMissed") or 0)
    port_0 = int(st.get("cleanSheets") or 0)
    goles_enc = int(st.get("goalsConceded") or 0)
    cambio_on = int(st.get("substitutionsOn") or 0)
    cambio_off = int(st.get("substitutionsOff") or 0)

    titular = "Sí" if (avg >= 6.8 and minutes >= 900) else "No"

    return {
        "Jugador": name,
        "Competición": comp,
        "Partidos": appearances,
        "Minutos": minutes,
        "Media": avg,
        "Goles": goles,
        "Asistencias": asist,
        "Amarillas": amarillas,
        "Amarilla+Roja": am_roja,
        "Rojas": rojas,
        "Min/Goal": min_goal,
        "Min/Assist": min_asist,
        "Tiros": tiros,
        "Tiros a puerta": tiros_puerta,
        "Duelos ganados": duelos_g,
        "Duelos totales": duelos_t,
        "Entradas": entradas,
        "Intercepciones": intercep,
        "Pases clave": pases_clave,
        "Grandes ocasiones creadas": ocas_creadas,
        "Penaltis gol": pen_gol,
        "Penaltis fallados": pen_fall,
        "Portería a 0": port_0,
        "Goles encajados": goles_enc,
        "Cambio ON": cambio_on,
        "Cambio OFF": cambio_off,
        "11 Titular?": titular
    }

def analizar(name: str, pid: int, page) -> Dict[str, Any]:
    data = fetch_matchtype_overall(page, pid)
    seasons = data.get("seasons", []) or []
    temporada = temporada_liga_o_liga2(seasons)
    if not temporada:
        raise RuntimeError(f"Competición no válida o no encontrada")
    st = temporada.get("statistics", {}) or {}
    comp = (temporada.get("uniqueTournament") or {}).get("name", "")
    return procesar_estadisticas(st, name, comp)

def main():
    header = (
        f"{'Jugador':22} | {'Comp.':10} | {'Part.':5} | {'Minutos':7} | {'Media':5} | {'G':2} | {'A':2} | "
        f"{'Amarillas':9} | {'Am+Roja':8} | {'Rojas':5} | {'Min/Goal':8} | {'Min/Asist':9} | "
        f"{'Tiros':5} | {'Tiros a p.':10} | {'Duel.g':6} | {'Duel.t':6} | {'Entr.':5} | {'Inter.':6} | "
        f"{'Pases clave':11} | {'Ocas. creadas':13} | {'Pen. gol':8} | {'Pen. fall.':10} | "
        f"{'Port.0':6} | {'Goles enc.':10} | {'On':3} | {'Off':4} | {'11 Titular?':10}"
    )
    print(header)
    print("-" * len(header))

    with sync_playwright() as p:
        browser = p.chromium.launch(headless=HEADLESS)
        ctx = browser.new_context(locale="es-ES", user_agent=UA)
        page = ctx.new_page()

        for name, pid in JUGADORES.items():
            try:
                res = analizar(name, pid, page)
                print(
                    f"{res['Jugador']:22} | {res['Competición'][:10]:10} | "
                    f"{int(res['Partidos']):5d} | {int(res['Minutos']):7d} | {float(res['Media']):5.2f} | "
                    f"{int(res['Goles']):2d} | {int(res['Asistencias']):2d} | "
                    f"{int(res['Amarillas']):9d} | {int(res['Amarilla+Roja']):8d} | {int(res['Rojas']):5d} | {res['Min/Goal']:8} | {res['Min/Assist']:9} | "
                    f"{int(res['Tiros']):5d} | {int(res['Tiros a puerta']):10d} | {int(res['Duelos ganados']):6d} | {int(res['Duelos totales']):6d} | "
                    f"{int(res['Entradas']):5d} | {int(res['Intercepciones']):6d} | {int(res['Pases clave']):11d} | {int(res['Grandes ocasiones creadas']):13d} | "
                    f"{int(res['Penaltis gol']):8d} | {int(res['Penaltis fallados']):10d} | {int(res['Portería a 0']):6d} | {int(res['Goles encajados']):10d} | "
                    f"{int(res['Cambio ON']):3d} | {int(res['Cambio OFF']):4d} | {res['11 Titular?']:10}"
                )
            except Exception as e:
                print(f"{name:22} | {'-':10} | {'-':5} | {'-':7} | {'-':5} | {'-':2} | {'-':2} | "
                      f"{'-':9} | {'-':8} | {'-':5} | {'-':8} | {'-':9} | {'-':5} | {'-':10} | {'-':6} | {'-':6} | "
                      f"{'-':5} | {'-':6} | {'-':11} | {'-':13} | {'-':8} | {'-':10} | {'-':6} | {'-':10} | {'-':3} | {'-':4} | ERROR: {e}")
            sleep_human()

        browser.close()

if __name__ == "__main__":
    main()
