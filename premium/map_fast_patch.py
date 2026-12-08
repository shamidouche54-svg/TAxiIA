"""V2.3: prioritize base-map rendering, reduce traffic tile requests.

Executed last, after V2.2. No new Flutter dependencies or API keys required.
"""
from pathlib import Path

root=Path(__file__).resolve().parents[1]
dart=root/"taxispot_ai/mobile/lib/main.dart"
source=dart.read_text(encoding="utf-8")

def change(before,after):
    global source
    count=source.count(before)
    if count!=1:
        raise RuntimeError(f"V2.3 expected one map anchor, got {count}: {before[:90]}")
    source=source.replace(before,after,1)

# Existing OSM France raster requests can remain stalled while TomTom
# proxy traffic lines arrive. Prefer the standard direct OSM endpoint;
# switch to the France endpoint only for a tile-level HTTP failure.
# Keep visible-only tile fetching, and honor the host's HTTP cache.
change(
    """TileLayer(
             urlTemplate:'https://a.tile.openstreetmap.fr/osmfr/{z}/{x}/{y}.png',
             userAgentPackageName:'fr.taxispot.taxispot_ai',
             maxNativeZoom:20),""",
    """TileLayer(
             // Load the street map before the optional traffic overlay.
             // No custom headers/URL cache-busting; honor tile host caching.
             urlTemplate:'https://tile.openstreetmap.org/{z}/{x}/{y}.png',
             fallbackUrl:'https://a.tile.openstreetmap.fr/osmfr/{z}/{x}/{y}.png',
             userAgentPackageName:'fr.taxispot.taxispot_ai',
             maxNativeZoom:19,
             panBuffer:0,
             keepBuffer:2),"""
)

# TomTom traffic used to request the full visible map + a perimeter
# at every zoom, including retina-high tiles. With the relay on Render
# this competes with the base map. At high zoom, reuse Z15 image tiles.
# Do not change the route/status monitoring or simulate road colors.
change(
    """TileLayer(
               urlTemplate:
                 '$api/traffic/tiles/{z}/{x}/{y}.png?v=$trafficTileEpoch',
               userAgentPackageName:'fr.taxispot.taxispot_ai',
               maxNativeZoom:18),""",
    """TileLayer(
               urlTemplate:'$api/traffic/tiles/{z}/{x}/{y}.png',
               userAgentPackageName:'fr.taxispot.taxispot_ai',
               minZoom:10,
               maxNativeZoom:15,
               panBuffer:0,
               keepBuffer:1),"""
)
dart.write_text(source,encoding="utf-8")

# A lower-cost cached tile is not a guarantee of higher freshness. 
# Keep the TomTom server's 90-second cache policy coherent with the app.
backend=root/"taxispot_ai/backend/main.py"
api=backend.read_text(encoding="utf-8")
old="'Cache-Control':'public, max-age=60'"
if api.count(old)!=1:
    raise RuntimeError("V2.3 cannot locate traffic cache header")
api=api.replace(old,"'Cache-Control':'public, max-age=90'",1)
backend.write_text(api,encoding="utf-8")
print("V2.3 fast-map patch applied")
