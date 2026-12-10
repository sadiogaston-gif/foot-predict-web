"""
backend/worldcup26.py - Free Football Live Scores API (worldcup26.ir)

Source: https://github.com/rezarahiminia/livescoreFootball
API Base: https://worldcup26.ir/get/soccer/
No API key required. Free, open-source, MongoDB-backed.

Endpoints used:
- /get/soccer/leagues?kind=club&available=true - Liste des ligues disponibles
- /get/soccer/{league}/fixtures - Matchs à venir/résultats
- /get/soccer/{league}/standings - Classement
- /get/soccer/{league}/scoreboard?dates=YYYYMMDD - Live scores
- /get/soccer/{league}/summary?event={eventId} - Détails match
- /get/soccer/{league}/clubs - Clubs de la ligue
- /get/soccer/meta - Capacités du service

Mapping ligue slug -> code Football-Data:
  eng.1  -> E0  (Premier League)
  eng.2  -> E1  (Championship)
  esp.1  -> SP1 (La Liga)
  esp.2  -> SP2 (La Liga 2)
  de.1   -> D1  (Bundesliga)
  it.1   -> I1  (Serie A)
  fr.1   -> F1  (Ligue 1)
  nl.1   -> N1  (Eredivisie)
  pt.1   -> P1  (Primeira Liga)
  tur.1  -> T1  (Süper Lig)
  sco.1  -> SC0 (Scottish Premiership)
  bel.1  -> B1  (Belgian Pro League)
  aut.1  -> A1  (Austrian Bundesliga)
  por.1  -> P1  (Primeira Liga)
  arg.1  -> AR1 (Liga Profesional)
  bra.1  -> BR1 (Brasileirão)
  jpn.1  -> JP1 (J1 League)
  usa.1  -> MLS (MLS)
  mex.1  -> MX1 (Liga MX)
  ksa.1  -> SA1 (Saudi Pro League)
  jpn.1  -> JP1 (J1 League)
"""

from __future__ import annotations

import logging
import os
import time
from datetime import date, datetime
from typing import Any

import requests

BASE_URL = "https://worldcup26.ir/get/soccer"
REQUEST_TIMEOUT = 20
MAX_ATTEMPTS = 2
CACHE_TTL_SECONDS = 6 * 3600  # 6 heures

# Mapping slug worldcup26 -> code Football-Data
LEAGUE_SLUG_TO_CODE: dict[str, str] = {
    "eng.1": "E0",
    "eng.2": "E1",
    "eng.3": "E2",
    "eng.4": "E3",
    "esp.1": "SP1",
    "esp.2": "SP2",
    "de.1": "D1",
    "it.1": "I1",
    "fr.1": "F1",
    "nl.1": "N1",
    "pt.1": "P1",
    "tur.1": "T1",
    "sco.1": "SC0",
    "bel.1": "B1",
    "aut.1": "A1",
    "por.1": "P1",
    "arg.1": "AR1",
    "bra.1": "BR1",
    "jpn.1": "JP1",
    "usa.1": "MLS",
    "mex.1": "MX1",
    "ksa.1": "SA1",
    "jpn.1": "JP1",
}

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(ROOT, "data", "raw", "worldcup26")
os.makedirs(CACHE_DIR, exist_ok=True)


def _cache_path(name: str) -> str:
    return os.path.join(CACHE_DIR, f"{name}.json")


def _read_cache(name: str, allow_stale: bool = True) -> dict | None:
    path = _cache_path(name)
    if not os.path.exists(path):
        return None
    if not allow_stale and (time.time() - os.path.getmtime(path)) > CACHE_TTL_SECONDS:
        return None
    try:
        with open(path, "r", encoding="utf-8") as f:
            return __import__("json").load(f)
    except Exception as exc:
        logging.warning("[WORLDCUP26] Cache illisible %s : %s", path, exc)
        return None


def _write_cache(name: str, data: dict) -> None:
    path = _cache_path(name)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        __import__("json").dump(data, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _request(path: str, params: dict | None = None, allow_stale: bool = True) -> dict | None:
    """Requête HTTP avec retry et cache."""
    cache_key = path.replace("/", "_").strip("_") + ("_" + "_".join(f"{k}={v}" for k, v in sorted(params.items())) if params else "")
    
    cached = _read_cache(cache_key, allow_stale)
    if cached:
        logging.info("[WORLDCUP26] Cache hit pour %s", cache_key)
        return cached

    url = f"{BASE_URL}{path}"
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            resp = requests.get(url, params=params, timeout=REQUEST_TIMEOUT)
            resp.raise_for_status()
            data = resp.json()
            _write_cache(cache_key, data)
            return data
        except requests.RequestException as exc:
            logging.warning("[WORLDCUP26] Erreur réseau (tentative %d/%d) : %s", attempt, MAX_ATTEMPTS, exc)
            if attempt < MAX_ATTEMPTS:
                time.sleep(2 * attempt)
    return None


def fetch_leagues(available_only: bool = True) -> list[dict]:
    """
    Récupère la liste des ligues disponibles.
    Returns: liste de dicts avec id, slug, name, country, coverage, etc.
    """
    params = {"kind": "club"}
    if available_only:
        params["available"] = "true"
    data = _request("/leagues", params)
    if not data:
        return []
    return data.get("leagues", [])


def fetch_fixtures(league_slug: str, status: str = "all", from_date: str | None = None, to_date: str | None = None, limit: int = 100) -> list[dict]:
    """
    Récupère les matchs (fixtures) d'une ligue.
    status: all, live, finished, scheduled
    L'API retourne un objet avec clé "events" contenant la liste des matchs.
    """
    params = {"status": status, "limit": limit}
    if from_date:
        params["from"] = from_date
    if to_date:
        params["to"] = to_date
    data = _request(f"/{league_slug}/fixtures", params)
    if not data:
        return []
    # L'API retourne un objet avec "events" (liste des matchs)
    events = data.get("events", [])
    if not isinstance(events, list):
        return []
    # Normaliser chaque event au format interne simplifié
    normalized = []
    for event in events[:limit]:
        norm = _normalize_event(event)
        if norm:
            normalized.append(norm)
    return normalized


def _normalize_event(event: dict) -> dict | None:
    """
    Normalise un event worldcup26 au format interne simplifié.
    Structure: event -> competitions[0] -> competitors[home/away] -> team, score
    """
    try:
        competitions = event.get("competitions", [])
        if not competitions:
            return None
        comp = competitions[0]
        
        competitors = comp.get("competitors", [])
        if len(competitors) < 2:
            return None
        
        # Identifier home/away
        home_comp = next((c for c in competitors if c.get("homeAway") == "home"), None)
        away_comp = next((c for c in competitors if c.get("homeAway") == "away"), None)
        if not home_comp or not away_comp:
            # Fallback: premier = home, second = away
            home_comp = competitors[0]
            away_comp = competitors[1]
        
        home_team = home_comp.get("team", {}).get("name") if isinstance(home_comp.get("team"), dict) else home_comp.get("team")
        away_team = away_comp.get("team", {}).get("name") if isinstance(away_comp.get("team"), dict) else away_comp.get("team")
        
        if not home_team or not away_team:
            return None
        
        # Score
        home_score = home_comp.get("score")
        away_score = away_comp.get("score")
        try:
            home_score = int(home_score) if home_score is not None else None
        except (ValueError, TypeError):
            home_score = None
        try:
            away_score = int(away_score) if away_score is not None else None
        except (ValueError, TypeError):
            away_score = None
        
        # Statut
        status = comp.get("status", {}).get("type", {}).get("state", "pre")
        status_map = {
            "pre": "scheduled",
            "in": "live",
            "post": "finished",
        }
        mapped_status = status_map.get(status, "scheduled")
        
        # Date/heure UTC
        utc_str = event.get("date") or comp.get("date") or comp.get("startDate")
        if not utc_str:
            return None
        
        return {
            "id": event.get("id"),
            "event_id": event.get("id"),
            "utcTime": utc_str,
            "date": utc_str[:10] if len(utc_str) >= 10 else None,
            "homeTeam": home_team,
            "awayTeam": away_team,
            "homeScore": home_score,
            "awayScore": away_score,
            "status": mapped_status,
            "venue": comp.get("venue", {}).get("fullName") if isinstance(comp.get("venue"), dict) else None,
            "raw_event": event,  # Garder l'original pour détails
        }
    except Exception as exc:
        logging.warning("[WORLDCUP26] Erreur normalisation event %s : %s", event.get("id"), exc)
        return None


def fetch_standings(league_slug: str, season: int | None = None) -> list[dict]:
    """Récupère le classement d'une ligue."""
    params = {}
    if season:
        params["season"] = season
    data = _request(f"/{league_slug}/standings", params)
    if not data:
        return []
    if isinstance(data, list):
        return data
    # Structure: data -> children[0] -> standings -> entries
    children = data.get("children", [])
    if not children:
        return []
    standings = children[0].get("standings", {})
    return standings.get("entries", [])


def fetch_scoreboard(league_slug: str, dates: str | None = None) -> list[dict]:
    """Récupère les scores en direct pour une date (YYYYMMDD)."""
    params = {}
    if dates:
        params["dates"] = dates
    data = _request(f"/{league_slug}/scoreboard", params)
    if not data:
        return []
    if isinstance(data, list):
        return data
    return data.get("matches", [])


def fetch_match_summary(league_slug: str, event_id: str) -> dict | None:
    """Récupère le résumé complet d'un match (buteurs, stats, timeline)."""
    data = _request(f"/{league_slug}/summary", {"event": event_id})
    if not data:
        return None
    if isinstance(data, list) and data:
        return data[0]
    return data


def fetch_clubs(league_slug: str) -> list[dict]:
    """Récupère la liste des clubs d'une ligue."""
    data = _request(f"/{league_slug}/clubs")
    if not data:
        return []
    if isinstance(data, list):
        return data
    return data.get("clubs", [])


def fetch_all_leagues_fixtures(limit_per_league: int = 50) -> dict[str, list[dict]]:
    """
    Récupère les fixtures pour toutes les ligues disponibles.
    Returns: dict {league_code: [normalized_fixtures]}
    """
    leagues = fetch_leagues(available_only=True)
    results = {}
    for league in leagues:
        slug = league.get("slug")
        if not slug:
            continue
        code = LEAGUE_SLUG_TO_CODE.get(slug)
        if not code:
            logging.info("[WORLDCUP26] Ligue %s (%s) non mappée, ignorée", league.get("name"), slug)
            continue
        fixtures = fetch_fixtures(slug, status="scheduled", limit=limit_per_league)
        if fixtures:
            results[code] = fixtures
            logging.info("[WORLDCUP26] %s (%s) : %d fixtures à venir", league.get("name"), code, len(fixtures))
        time.sleep(0.2)  # Rate limiting courtois
    return results


# Mapping ligue -> fuseau horaire local
LEAGUE_TIMEZONES: dict[str, str] = {
    "E0": "Europe/London", "E1": "Europe/London", "E2": "Europe/London", "E3": "Europe/London",
    "SP1": "Europe/Madrid", "SP2": "Europe/Madrid",
    "F1": "Europe/Paris", "F2": "Europe/Paris",
    "D1": "Europe/Berlin", "D2": "Europe/Berlin",
    "I1": "Europe/Rome", "I2": "Europe/Rome",
    "N1": "Europe/Amsterdam",
    "P1": "Europe/Lisbon", "P2": "Europe/Lisbon",
    "T1": "Europe/Istanbul", "T2": "Europe/Istanbul",
    "SC0": "Europe/London",
    "G1": "Europe/Athens",
    "B1": "Europe/Brussels",
    "A1": "Europe/Vienna",
    "AR1": "America/Argentina/Buenos_Aires",
    "BR1": "America/Sao_Paulo",
    "JP1": "Asia/Tokyo",
    "MLS": "America/New_York",
    "MX1": "America/Mexico_City",
    "SA1": "Asia/Riyadh",
    "JP1": "Asia/Tokyo",
}


def normalize_fixture_for_pipeline(fixture: dict, league_code: str) -> dict | None:
    """
    Normalise un fixture worldcup26 (format normalisé par _normalize_event) 
    au format attendu par le pipeline (comme Football-Data).
    """
    try:
        # Mapping des statuts
        status_map = {
            "scheduled": "scheduled",
            "live": "live",
            "finished": "finished",
            "postponed": "postponed",
            "cancelled": "postponed",
        }
        
        # Date/heure UTC depuis l'API
        utc_str = fixture.get("utcTime") or fixture.get("date")
        if not utc_str:
            return None
        dt_utc = datetime.fromisoformat(utc_str.replace("Z", "+00:00"))
        
        home = fixture.get("homeTeam")
        away = fixture.get("awayTeam")
        
        if not home or not away:
            return None
        
        # Convertir UTC -> fuseau local de la ligue
        tz_name = LEAGUE_TIMEZONES.get(league_code, "Europe/Paris")
        from zoneinfo import ZoneInfo
        tz = ZoneInfo(tz_name)
        dt_local = dt_utc.astimezone(tz)
        
        return {
            "Div": league_code,
            "Date": dt_local.strftime("%d/%m/%Y"),
            "Time": dt_local.strftime("%H:%M"),  # Heure LOCALE de la ligue
            "HomeTeam": fixture.get("homeTeam"),
            "AwayTeam": fixture.get("awayTeam"),
            "B365H": None,
            "B365D": None,
            "B365A": None,
            "OriginalDate": dt_local.strftime("%Y-%m-%d"),
            "OddsSource": "worldcup26",
            "BookmakerCount": 0,
            "CommenceTimeUTC": dt_utc.strftime("%Y-%m-%dT%H:%M:%SZ"),  # UTC inchangé
            "Status": status_map.get(fixture.get("status", "").lower(), "scheduled"),
            "EventId": fixture.get("event_id") or fixture.get("id"),
        }
    except Exception as exc:
        logging.warning("[WORLDCUP26] Erreur normalisation fixture %s : %s", fixture.get("id"), exc)
        return None


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    
    # Test rapide
    print("=== Test ligues ===")
    leagues = fetch_leagues()
    print(f"Total ligues: {len(leagues)}")
    for l in leagues[:5]:
        print(f"  {l.get('slug')} - {l.get('name')} ({l.get('country')}) - matches: {l.get('coverage', {}).get('matches')}")
    
    print("\n=== Test fixtures La Liga ===")
    fixtures = fetch_fixtures("esp.1", status="scheduled", limit=5)
    for f in fixtures:
        print(f"  {f.get('homeTeam', {}).get('name')} vs {f.get('awayTeam', {}).get('name')} - {f.get('utcTime')}")