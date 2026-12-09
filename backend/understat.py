"""
backend/understat.py - Source xG (Expected Goals) GRATUITE et SANS CLÉ API.

Understat (understat.com) publie des données xG, xGA, xPTS, tirs, tirs cadrés
par équipe et par match pour les grands championnats européens.

Source : https://understat.com/league/La_liga (exemple)
Données disponibles via scraping de la page ou endpoints JSON internes.

Utilisation : enrichir le modèle d'entraînement avec features xG pour améliorer
la prédiction Poisson (lambda_home/away basés sur xG réels vs buts marqués).

Cache local : data/raw/understat/{league}_{season}.json (TTL 24h)
"""

from __future__ import annotations

import json
import logging
import os
import re
import time
from datetime import date

import requests

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CACHE_DIR = os.path.join(ROOT, "data", "raw", "understat")
CACHE_TTL_SECONDS = 24 * 3600
REQUEST_TIMEOUT = 30
MAX_ATTEMPTS = 2

# Mapping code Football-Data -> slug Understat
LEAGUE_SLUGS: dict[str, str] = {
    "E0": "EPL",
    "F1": "Ligue_1",
    "D1": "Bundesliga",
    "I1": "Serie_A",
    "SP1": "La_liga",
    "P1": "Primeira_Liga",
    "N1": "Eredivisie",
    "T1": "Süper_Lig",
    "SC0": "Premiership",
    "G1": "Super_League",
    # Pas de couverture Understat pour: F2, D2, I2, SP2, P2, T2, E1, B1
}

BASE_URL = "https://understat.com/league"

def current_season_label(today: date | None = None) -> str:
    """Saison courante format Understat: '2026' pour 2026/2027."""
    today = today or date.today()
    start_year = today.year if today.month >= 7 else today.year - 1
    return str(start_year)


def _cache_path(league_code: str, season: str) -> str:
    return os.path.join(CACHE_DIR, f"{league_code}_{season}.json")


def _read_cache(league_code: str, season: str, allow_stale: bool) -> dict | None:
    path = _cache_path(league_code, season)
    if not os.path.exists(path):
        return None
    if not allow_stale and (time.time() - os.path.getmtime(path)) > CACHE_TTL_SECONDS:
        return None
    try:
        with open(path, "r", encoding="utf-8") as handle:
            return json.load(handle)
    except Exception as exc:
        logging.warning("[UNDERSTAT] Cache illisible %s : %s", path, exc)
        return None


def _write_cache(league_code: str, season: str, data: dict) -> None:
    os.makedirs(CACHE_DIR, exist_ok=True)
    path = _cache_path(league_code, season)
    tmp = f"{path}.{os.getpid()}.tmp"
    with open(tmp, "w", encoding="utf-8") as handle:
        json.dump(data, handle, ensure_ascii=False, indent=2)
    os.replace(tmp, path)


def _download_league(league_slug: str, season: str) -> dict | None:
    """Télécharge les données xG d'une ligue pour une saison via l'endpoint JSON d'Understat."""
    url = f"{BASE_URL}/{league_slug}/{season}"
    
    for attempt in range(1, MAX_ATTEMPTS + 1):
        try:
            response = requests.get(url, timeout=REQUEST_TIMEOUT)
            if response.status_code == 404:
                logging.info("[UNDERSTAT] %s/%s indisponible (404)", league_slug, season)
                return None
            response.raise_for_status()
            
            # Understat embarque les données dans une variable JS: datesData = [...]
            html = response.text
            match = re.search(r"datesData\s*=\s*JSON\.parse\('(.+?)'\)", html)
            if not match:
                match = re.search(r"teamsData\s*=\s*JSON\.parse\('(.+?)'\)", html)
            if not match:
                logging.warning("[UNDERSTAT] Données JSON non trouvées dans la page %s", url)
                return None
            
            # Le JSON est encodé avec des échappements
            json_str = match.group(1).encode().decode('unicode_escape')
            data = json.loads(json_str)
            
            return {
                "league_slug": league_slug,
                "season": season,
                "fetched_at": date.today().isoformat(),
                "teams": data,  # Liste des équipes avec xG, xGA, etc.
            }
            
        except requests.RequestException as exc:
            logging.warning("[UNDERSTAT] Erreur réseau (tentative %d/%d) : %s", 
                          attempt, MAX_ATTEMPTS, exc)
            if attempt < MAX_ATTEMPTS:
                time.sleep(2 * attempt)
        except Exception as exc:
            logging.exception("[UNDERSTAT] Erreur inattendue : %s", exc)
            return None
    return None


def fetch_league_xg(league_code: str, season: str | None = None, allow_stale: bool = True) -> dict | None:
    """
    Récupère les données xG pour un championnat et une saison.
    
    Returns:
        dict avec clés: league_code, season, teams[], fetched_at
        ou None si indisponible.
    """
    slug = LEAGUE_SLUGS.get(league_code.upper())
    if not slug:
        logging.info("[UNDERSTAT] Championnat %s non supporté par Understat", league_code)
        return None
    
    season = season or current_season_label()
    
    # Essayer le cache d'abord
    cached = _read_cache(league_code, season, allow_stale)
    if cached:
        logging.info("[UNDERSTAT] Cache hit pour %s %s", league_code, season)
        return cached
    
    # Télécharger
    logging.info("[UNDERSTAT] Téléchargement %s %s...", league_code, season)
    data = _download_league(slug, season)
    if data:
        _write_cache(league_code, season, data)
        return data
    
    return None


def fetch_all_leagues_xg(season: str | None = None, allow_stale: bool = True) -> dict[str, dict]:
    """
    Récupère xG pour tous les championnats supportés.
    Returns dict {league_code: data_dict}
    """
    results = {}
    for league_code in LEAGUE_SLUGS.keys():
        data = fetch_league_xg(league_code, season, allow_stale)
        if data:
            results[league_code] = data
        time.sleep(0.5)  # Rate limiting courtois
    return results


def get_team_xg(league_code: str, team_name: str, season: str | None = None) -> dict | None:
    """
    Extrait les stats xG d'une équipe spécifique.
    Returns: {xG, xGA, xPTS, matches, wins, draws, loses, ...} ou None
    """
    data = fetch_league_xg(league_code, season)
    if not data or "teams" not in data:
        return None
    
    # Normaliser le nom pour matching fuzzy
    target = team_name.lower().strip()
    
    for team_data in data["teams"]:
        if isinstance(team_data, dict):
            title = team_data.get("title", "").lower().strip()
            if title == target or target in title or title in target:
                return {
                    "xG": team_data.get("xG"),
                    "xGA": team_data.get("xGA"), 
                    "xPTS": team_data.get("xpts"),
                    "matches": team_data.get("matches"),
                    "wins": team_data.get("wins"),
                    "draws": team_data.get("draws"),
                    "loses": team_data.get("loses"),
                    "pts": team_data.get("pts"),
                    "npxG": team_data.get("npxG"),
                    "ppda": team_data.get("ppda"),
                    "ppda_allowed": team_data.get("ppda_allowed"),
                }
    
    return None


if __name__ == "__main__":
    import sys
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s - %(message)s")
    
    # Test rapide
    if len(sys.argv) > 1:
        league = sys.argv[1]
        result = fetch_league_xg(league)
        print(json.dumps(result, indent=2, ensure_ascii=False, default=str))
    else:
        # Test toutes ligues
        results = fetch_all_leagues_xg()
        for code, data in results.items():
            print(f"{code}: {len(data.get('teams', []))} équipes")