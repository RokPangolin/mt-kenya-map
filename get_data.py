"""
Downloads OpenStreetMap data for the Mt. Kenya and Nanyuki visitor map.
Double-click run.bat to run it. Files it already has are skipped, so it is safe to run again.
Data: (c) OpenStreetMap contributors, ODbL.
"""
import json
import os
import sys
import time
import urllib.error
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
SERVERS = [os.environ["OVERPASS"]] if "OVERPASS" in os.environ else [
    "https://overpass-api.de/api/interpreter",
    "https://overpass.private.coffee/api/interpreter",
]
AREA = "-0.65,36.70,0.35,37.85"          # south, west, north, east
TOWN = "-0.04,37.02,0.07,37.13"          # Nanyuki, for the inset

QUERIES = {
    "osm_roads": f'way["highway"~"^(motorway|trunk|primary|secondary|tertiary)(_link)?$"]({AREA});out tags geom;',
    "osm_nanyuki_streets": f'(way["highway"~"^(unclassified|residential|living_street|service|track|pedestrian)$"]({TOWN});'
                           f'way["building"]({TOWN});way["landuse"]({TOWN});way["leisure"]({TOWN}););out tags geom;',
    "osm_rail": f'way["railway"~"^(rail|narrow_gauge)$"]({AREA});out tags geom;',
    "osm_water": f'(way["waterway"="river"]({AREA});way["waterway"="stream"]["name"]({AREA});'
                 f'way["natural"~"^(water|glacier)$"]({AREA});rel["natural"="water"]({AREA}););out tags geom;',
    "osm_forest": f'(way["landuse"="forest"]({AREA});rel["landuse"="forest"]({AREA});'
                  f'way["natural"="wood"]({AREA});rel["natural"="wood"]({AREA}););out tags geom;',
    "osm_protected": f'(way["boundary"~"^(national_park|protected_area)$"]({AREA});rel["boundary"~"^(national_park|protected_area)$"]({AREA});'
                     f'way["leisure"="nature_reserve"]({AREA});rel["leisure"="nature_reserve"]({AREA}););out tags geom;',
    "osm_trails": f'(way["highway"~"^(path|footway|track|steps)$"](-0.32,37.10,0.10,37.60);'
                  f'rel["route"~"^(hiking|foot)$"]({AREA}););out tags geom;',
    # Outlines of areas and hiking routes that are stored as relations ("out geom" keeps their members)
    "osm_areas": f'(rel["boundary"~"^(national_park|protected_area)$"]({AREA});rel["leisure"="nature_reserve"]({AREA});'
                 f'rel["route"~"^(hiking|foot)$"]({AREA});rel["natural"~"^(water|wood)$"]({AREA});'
                 f'rel["landuse"="forest"]({AREA}););out geom;',
    "osm_places": f'node["place"~"^(city|town|village|suburb)$"]({AREA});out;',
    "osm_points": f'(nwr["tourism"]({AREA});nwr["historic"]({AREA});nwr["natural"~"^(peak|waterfall|cave_entrance)$"]({AREA});'
                  f'nwr["waterway"="waterfall"]({AREA});nwr["aeroway"="aerodrome"]({AREA});nwr["railway"~"^(station|halt)$"]({AREA});'
                  f'nwr["amenity"~"^(hospital|fuel|bus_station|marketplace|police|bank)$"]["name"]({AREA});'
                  f'nwr["amenity"~"^(restaurant|cafe|place_of_worship)$"]["name"]({AREA});'
                  f'nwr["name"~"gate|equator|trout|orphanage|conservancy|museum|paxtu|baden|canopy|sirimon|chogoria",i]({AREA}););out tags center;',
}


def fetch(query):
    body = urllib.parse.urlencode({"data": f"[out:json][timeout:180];{query}"}).encode()
    last = None
    for attempt in range(6):
        url = SERVERS[attempt % len(SERVERS)]
        try:
            req = urllib.request.Request(url, body, {"User-Agent": "RokPangolin-MtKenyaMap/1.0 (rokpangolin.github.io)"})
            with urllib.request.urlopen(req, timeout=240) as r:
                data = json.loads(r.read().decode("utf-8"))
            if "remark" in data and "error" in data["remark"].lower():
                raise RuntimeError(data["remark"])
            return data
        except (urllib.error.URLError, OSError, ValueError, RuntimeError) as e:
            last = e
            wait = 15 * (attempt + 1) if "OVERPASS" not in os.environ else 0
            print(f"    server busy or unreachable ({e}); trying again in {wait} seconds", flush=True)
            time.sleep(wait)
    raise RuntimeError(last)


def main():
    failed = []
    for i, (name, query) in enumerate(QUERIES.items(), 1):
        path = os.path.join(HERE, name + ".json")
        if os.path.exists(path):
            print(f"[{i}/{len(QUERIES)}] {name}: already here", flush=True)
            continue
        print(f"[{i}/{len(QUERIES)}] {name}: downloading...", flush=True)
        try:
            data = fetch(query)
        except RuntimeError as e:
            print(f"    FAILED: {e}", flush=True)
            failed.append(name)
            continue
        with open(path + ".part", "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
        os.replace(path + ".part", path)
        print(f"    {len(data.get('elements', []))} items, {os.path.getsize(path) / 1e6:.1f} MB", flush=True)
        time.sleep(3 if "OVERPASS" not in os.environ else 0)
    print("\nMISSING: " + ", ".join(failed) + ". Run this again in a few minutes." if failed
          else "\nALL DONE. Go back to the chat and tell Claude it finished.", flush=True)
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
