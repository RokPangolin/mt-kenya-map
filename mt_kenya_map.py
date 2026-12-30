"""
Mt. Kenya and Nanyuki, A3 map for visitors arriving by car or small plane.

Run get_data.py first (double-click run.bat) to download the OpenStreetMap data.
Then in QGIS: Plugins > Python Console > Show Editor > open this file > Run.
It replaces whatever project is open, so start from an empty one.

What it writes, all in this folder:
  mt_kenya.gpkg                all the map data, saved in one file
  MtKenya.qgz                  the QGIS project, with two layouts (A3, and A3 with 3 mm bleed)
  mt-kenya-map.png / .pdf      A3, 300 dpi
  mt-kenya-map-bleed.pdf       A3 plus 3 mm bleed on every side, for a print shop
  mt-kenya-map-layers.svg      one layer per map layer and layout item

Fonts (install from Google Fonts): Bebas Neue, DM Sans.
"""
import json
import math
import os
import re

from qgis.core import (
    QgsBilinearRasterResampler, QgsHillshadeRenderer, QgsSvgMarkerSymbolLayer, QgsTextBackgroundSettings,
    Qgis, QgsCategorizedSymbolRenderer, QgsContrastEnhancement, QgsCoordinateReferenceSystem, QgsCoordinateTransform, QgsFeature,
    QgsField, QgsFillSymbol, QgsGeometry, QgsLabelLineSettings, QgsLayoutExporter, QgsLayoutItemLabel, QgsLayoutItemPicture, QgsLayoutItemShape, QgsRectangle, QgsRendererCategory, QgsLayoutItemMap,
    QgsApplication, QgsLayoutItemPage, QgsLayoutItemPolyline, QgsLayoutItemScaleBar, QgsLayoutPoint, QgsLayoutSize, QgsLineSymbol,
    QgsMarkerSymbol, QgsPalLayerSettings, QgsPointXY, QgsPrintLayout, QgsProject, QgsProperty,
    QgsPropertyCollection, QgsRasterLayer, QgsSingleSymbolRenderer, QgsTextBufferSettings,
    QgsTextFormat, QgsUnitTypes, QgsVectorFileWriter, QgsVectorLayer, QgsVectorLayerSimpleLabeling,
)
from qgis.PyQt.QtCore import QPointF, QSizeF, Qt, QVariant
from qgis.PyQt.QtGui import QColor, QFont, QPainter, QPolygonF


# ---------- settings ----------
BASE = os.environ.get("MTKENYA_DIR", os.path.join(os.path.expanduser("~"), "Documents", "GIS", "mt-kenya-map"))
GPKG = os.path.join(BASE, "mt_kenya.gpkg")
PROJECT_FILE = os.path.join(BASE, "MtKenya.qgz")
CRS = "EPSG:32737"                    # WGS 84 / UTM 37S
DISPLAY, BODY = "Bebas Neue", "DM Sans"
COL = {
    "land": "#f4efce", "water": "#c5dbf6", "river": "#2f74b5", "road": "#8a1212", "minor": "#8f8259",
    "ink": "#141414", "green": "#1f4d22", "park_edge": "#2f6b33", "water_label": "#23307a", "muted": "#4a463c",
    "paper": "#fbf8ea", "grid": "#2f74b5", "tan": "#cdbd8c",
}
MAIN = {"scale": 365000, "center": (37.250, -0.148), "mm": 0.00328}      # mm = degrees per printed millimeter
INSET = {"scale": 45000, "center": (37.0745, 0.0065), "mm": 0.000404}

# Places in the list. Icon files come with QGIS, so they all match.
# name, icon, lon, lat, side of the icon the name goes, map (m = main, i = inset), note for the list
PLACES = [
    ("Nanyuki equator marker", "tourist/tourist_view_point.svg", 37.0702, -0.0001, "L", "i", "Roadside sign on the A2, south of town"),
    ("Baden-Powell's cottage", "tourist/tourist_museum.svg", 36.9372, -0.4219, "R", "m", "Paxtu, at the Outspan Hotel in Nyeri. His grave is in town"),
    ("Ol Pejeta Conservancy", "tourist/tourist_zoo.svg", 36.912, 0.014, "T", "m", "Rhinos, game drives and a chimpanzee sanctuary"),
    ("Mount Kenya Wildlife Conservancy", "tourist/tourist_zoo.svg", 37.1240, -0.0520, "L", "m", "Animal orphanage and mountain bongo"),
    ("Sirimon Gate", "transport/barrier_lift_gate.svg", 37.2466, 0.0054, "L", "m", "Northwest way in, off the Nanyuki to Meru road"),
    ("Naro Moru Gate", "transport/barrier_lift_gate.svg", 37.1435, -0.1747, "B", "m", "West side, 17 km from Naro Moru town"),
    ("Chogoria Gate", "transport/barrier_lift_gate.svg", 37.4460, -0.1612, "B", "m", "East side, above Chogoria town"),
    ("Ngare Ndare canopy walk", "sport/sport_hillclimbing.svg", 37.3324, 0.1745, "L", "m", "Walkway through the treetops, with pools below"),
    ("Trout Tree Restaurant", "food/food_restaurant.svg", 37.0361, -0.1032, "R", "m", "Trout, served in a fig tree"),
    ("Fairmont Mount Kenya Safari Club", "accommodation/accommodation_hotel.svg", 37.1310, -0.0325, "L", "m", "Hotel on the lower slopes of the mountain"),
]
# Shorter names for the map, where the full one would cover something
MAP_NAME = {"Fairmont Mount Kenya Safari Club": "Fairmont Safari Club",
            "Mount Kenya Wildlife Conservancy": "Mt. Kenya Wildlife\nConservancy"}
PEAKS = [("Batian 5,199 m", 37.3084, -0.1515, "R"), ("Point Lenana 4,984 m", 37.3190, -0.1560, "L")]
HUTS = [("Old Moses", 37.2872, -0.0489, "R"), ("Shipton's Camp", 37.3148, -0.1414, "L"),
        ("Mackinder's Hut", 37.2933, -0.1672, "R"), ("Met Station", 37.2136, -0.1703, "T")]
# name, lon, lat, side, size
TOWNS = [
    ("Nanyuki", 37.0746, 0.0140, "R", 1), ("Nyeri", 36.9517, -0.4193, "L", 1), ("Meru", 37.6500, 0.0500, "R", 1),
    ("Naro Moru", 37.0212, -0.1691, "R", 2), ("Timau", 37.2389, 0.0859, "T", 2), ("Chogoria", 37.6320, -0.2289, "R", 2),
    ("Chuka", 37.6500, -0.3333, "R", 2), ("Embu", 37.4584, -0.5377, "R", 2), ("Karatina", 37.1252, -0.4822, "L", 2),
    ("Kerugoya", 37.2786, -0.4963, "L", 2), ("Mweiga", 36.9024, -0.3273, "R", 2), ("Nkubu", 37.6642, -0.0663, "R", 2),
]
TOWN_AT = {"Karatina": (37.133, -0.4705, "L")}
AREA_NAMES = [   # kind, text, lon, lat
    ("park", "Mount Kenya\nNational Park", 37.355, -0.055), ("reserve", "Mount Kenya\nNational Reserve", 37.33, -0.325),
    ("other", "Lewa", 37.45, 0.225), ("other", "Borana", 37.29, 0.245), ("other", "Solio", 36.93, -0.20),
    ("other", "Loldaiga Hills", 37.13, 0.215), ("other", "Aberdare\nNational Park", 36.812, -0.40), ("other", "Ol Jogi", 37.0, 0.30),
    ("equator", "Equator", 37.485, 0.0035), ("dest", "To Nairobi", 37.238, -0.612), ("dest", "To Rumuruti", 36.822, 0.121),
    ("dest", "To Isiolo", 37.50, 0.30), ("dest", "To Nyahururu", 36.824, -0.224),
]
# Road shields: number, near this point, map
SHIELDS = [("A2", 37.035, -0.245, "m"), ("A2", 37.155, 0.050, "m"), ("A2", 37.45, 0.14, "m"), ("A9", 37.655, -0.14, "m"),
           ("A9", 37.60, -0.42, "m"), ("B21", 36.90, -0.31, "m"), ("B6", 37.42, -0.58, "m"), ("C76", 36.93, 0.075, "m"),
           ("C70", 36.95, -0.56, "m"), ("A2", 37.0693, -0.0085, "i"), ("A2", 37.0835, 0.0225, "i"), ("C76", 37.062, 0.021, "i")]
# The airport is a symbol on the main map only, not a stop in the list
AIRPORTS = [("Nanyuki Airport", "transport/transport_airport.svg", 37.0424, -0.0622, "R")]
# Everyday services on the Nanyuki inset: text, icon, lon, lat, side
SERVICES = [
    ("Hospital", "health/health_hospital.svg", 37.0719, 0.0220, "L"), ("Buses and matatus", "transport/transport_bus_station.svg", 37.0773, 0.0161, "R"),
    ("Market", "shopping/shopping_supermarket.svg", 37.0696, 0.0147, "R"),
    ("Fuel", "transport/transport_fuel.svg", 37.0750, 0.0118, "R"), ("Banks", "money/money_bank2.svg", 37.0790, 0.0144, "L"),
    ("Railway station", "transport/transport_train_station.svg", 37.0704, 0.0074, "R"),
]


def E(cls, group, name):
    """Enum lookup that works in QGIS 3 and QGIS 4."""
    g = getattr(cls, group, None)
    return getattr(g, name) if g is not None and hasattr(g, name) else getattr(cls, name)


MM = E(QgsUnitTypes, "LayoutUnit", "LayoutMillimeters") if hasattr(QgsUnitTypes, "LayoutMillimeters") \
    else Qgis.LayoutUnit.Millimeters
MI = E(QgsUnitTypes, "DistanceUnit", "DistanceMiles") if hasattr(QgsUnitTypes, "DistanceMiles") \
    else Qgis.DistanceUnit.Miles
KM = E(QgsUnitTypes, "DistanceUnit", "DistanceKilometers") if hasattr(QgsUnitTypes, "DistanceKilometers") \
    else Qgis.DistanceUnit.Kilometers


def fmt(family, size, color, italic=False, spacing=0.0, halo=None, line=None, bold=False):
    f = QFont(family)
    f.setBold(bold)
    f.setItalic(italic)
    if spacing:
        f.setLetterSpacing(E(QFont, "SpacingType", "AbsoluteSpacing"), spacing)
    t = QgsTextFormat()
    t.setFont(f)
    t.setSize(size)
    t.setColor(QColor(color))
    if line:
        t.setLineHeight(line)
    if halo:
        b = QgsTextBufferSettings()
        b.setEnabled(True)
        b.setSize(0.55)
        c = QColor(halo)
        c.setAlpha(215)
        b.setColor(c)
        t.setBuffer(b)
    return t


def fill(lyr, **props):
    lyr.setRenderer(QgsSingleSymbolRenderer(QgsFillSymbol.createSimple(props)))


def pinned_labels(lyr, text_format):
    """Draw each label exactly at the lon/lat held in the layer, and never drop one."""
    s = QgsPalLayerSettings()
    s.fieldName = "label"
    s.setFormat(text_format)
    dd = QgsPropertyCollection()
    for prop, field in (("PositionX", "lon"), ("PositionY", "lat"), ("Hali", "side"), ("Vali", "vert")):
        dd.setProperty(E(QgsPalLayerSettings, "Property", prop), QgsProperty.fromField(field))
    s.setDataDefinedProperties(dd)
    ps = s.placementSettings()
    ps.setAllowDegradedPlacement(True)
    ps.setOverlapHandling(Qgis.LabelOverlapHandling.AllowOverlapAtNoCost)
    s.setPlacementSettings(ps)
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(s))
    lyr.setLabelsEnabled(True)


def curved_labels(lyr, field, text_format, on_line):
    """Set names along a line: on it for lakes and the sea, just above it for rivers."""
    s = QgsPalLayerSettings()
    s.fieldName = field
    s.setFormat(text_format)
    s.placement = Qgis.LabelPlacement.Curved
    s.dist = 0.7
    s.maxCurvedCharAngleIn, s.maxCurvedCharAngleOut = 35, -35
    ls = s.lineSettings()
    flag = Qgis.LabelLinePlacementFlag
    ls.setPlacementFlags(flag.OnLine if on_line else flag.AboveLine | flag.MapOrientation)
    ls.setMergeLines(True)
    if on_line:
        ls.setLineAnchorPercent(0.5)
        ls.setAnchorType(QgsLabelLineSettings.AnchorType.Strict)
    s.setLineSettings(ls)
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(s))
    lyr.setLabelsEnabled(True)
    return lyr


def save(mem, name):
    """Write a temporary layer into the GeoPackage and return the saved copy."""
    o = QgsVectorFileWriter.SaveVectorOptions()
    o.driverName = "GPKG"
    o.layerName = name
    o.actionOnExistingFile = E(QgsVectorFileWriter, "ActionOnExistingFile", "CreateOrOverwriteLayer") \
        if os.path.exists(GPKG) else E(QgsVectorFileWriter, "ActionOnExistingFile", "CreateOrOverwriteFile")
    res = QgsVectorFileWriter.writeAsVectorFormatV3(mem, GPKG, QgsProject.instance().transformContext(), o)
    if res[0] != 0:
        raise RuntimeError(f"Could not save {name}: {res[1]}")
    lyr = QgsVectorLayer(f"{GPKG}|layername={name}", name, "ogr")
    if not lyr.isValid():
        raise RuntimeError(f"Could not reload {name}")
    return lyr


def memory(geom, fields):
    lyr = QgsVectorLayer(f"{geom}?crs=EPSG:4326", "tmp", "memory")
    lyr.dataProvider().addAttributes([QgsField(n, t) for n, t in fields])
    lyr.updateFields()
    return lyr


def add(lyr, geom, values):
    f = QgsFeature(lyr.fields())
    f.setGeometry(geom)
    f.setAttributes(values)
    lyr.dataProvider().addFeatures([f])


def layer_from_gpkg(table, title, where=None):
    uri = f"{GPKG}|layername={table}" + (f"|subset={where}" if where else "")
    lyr = QgsVectorLayer(uri, title, "ogr")
    if not lyr.isValid():
        raise RuntimeError(f"Could not open {table}")
    return lyr


def svg(name, content):
    with open(os.path.join(BASE, name), "w", encoding="utf-8") as f:
        f.write(content)
    return os.path.join(BASE, name)




def osm(name):
    p = os.path.join(BASE, f"osm_{name}.json")
    if not os.path.exists(p):
        print(f"osm_{name}.json is missing, so that part of the map is left out. Run run.bat to get it.")
        return []
    with open(p, encoding="utf-8") as f:
        return json.load(f)["elements"]


def line_of(e):
    return [QgsPointXY(p["lon"], p["lat"]) for p in e.get("geometry") or [] if p]


def area_of(e):
    """A way or a multipolygon relation as one polygon."""
    if e["type"] == "way":
        pts = line_of(e)
        return QgsGeometry.fromPolygonXY([pts]).makeValid() if len(pts) > 3 and pts[0] == pts[-1] else None
    rings = {"outer": [], "inner": []}
    for m in e.get("members", []):
        pts = line_of(m)
        if len(pts) > 1:
            rings["inner" if m.get("role") == "inner" else "outer"].append(QgsGeometry.fromPolylineXY(pts))
    if not rings["outer"]:
        return None
    g = QgsGeometry.unaryUnion([p for p in QgsGeometry.polygonize(rings["outer"]).asGeometryCollection()] or [QgsGeometry()])
    if rings["inner"]:
        g = g.difference(QgsGeometry.unaryUnion(QgsGeometry.polygonize(rings["inner"]).asGeometryCollection() or [QgsGeometry()]))
    return None if g.isEmpty() else g.makeValid()


def curved_labels(lyr, field, text_format, on_line=False):
    s = QgsPalLayerSettings()
    s.fieldName = field
    s.setFormat(text_format)
    s.placement = Qgis.LabelPlacement.Curved
    s.dist = 0.5
    s.maxCurvedCharAngleIn, s.maxCurvedCharAngleOut = 35, -35
    ls = s.lineSettings()
    flag = Qgis.LabelLinePlacementFlag
    ls.setPlacementFlags(flag.OnLine if on_line else flag.AboveLine | flag.MapOrientation)
    ls.setMergeLines(True)
    s.setLineSettings(ls)
    lyr.setLabeling(QgsVectorLayerSimpleLabeling(s))
    lyr.setLabelsEnabled(True)
    return lyr


def layer_from_gpkg(table, title, where=None):
    lyr = QgsVectorLayer(f"{GPKG}|layername={table}" + (f"|subset={where}" if where else ""), title, "ogr")
    if not lyr.isValid():
        raise RuntimeError(f"Could not open {table}")
    return lyr


project = QgsProject.instance()
project.clear()
project.setCrs(QgsCoordinateReferenceSystem(CRS))
project.setTitle("Mt. Kenya and Nanyuki")
S, D, I = QVariant.String, QVariant.Double, QVariant.Int

# ---------- data: OpenStreetMap to one GeoPackage ----------
roads = memory("LineString", [("kind", S), ("ref", S)])
ref_points = {}
for e in osm("roads"):
    t, pts = e["tags"], line_of(e)
    if len(pts) < 2:
        continue
    kind = t["highway"].replace("_link", "")
    kind = "main" if kind in ("motorway", "trunk", "primary") else kind
    add(roads, QgsGeometry.fromPolylineXY(pts), [kind, t.get("ref")])
    if t.get("ref") and "_link" not in t["highway"]:
        ref_points.setdefault(t["ref"], []).extend(
            QgsPointXY(a.x() + (b.x() - a.x()) * k / 4, a.y() + (b.y() - a.y()) * k / 4) for a, b in zip(pts, pts[1:]) for k in range(4))
streets = memory("LineString", [("kind", S), ("name", S)])
buildings = memory("Polygon", [("id", I)])
for e in osm("nanyuki_streets"):
    t, pts = e["tags"], line_of(e)
    if "building" in t and len(pts) > 3:
        add(buildings, QgsGeometry.fromPolygonXY([pts]), [1])
    elif "highway" in t and len(pts) > 1 and t["highway"] != "track":
        add(streets, QgsGeometry.fromPolylineXY(pts), [t["highway"], t.get("name")])
rail = memory("LineString", [("kind", S)])
for e in osm("rail"):
    if len(line_of(e)) > 1 and not e["tags"].get("service"):
        add(rail, QgsGeometry.fromPolylineXY(line_of(e)), ["rail"])
rivers = memory("LineString", [("name", S)])
water = memory("MultiPolygon", [("kind", S)])
for e in osm("water") + [r for r in osm("areas") if r["tags"].get("natural") == "water"]:
    t = e["tags"]
    if t.get("waterway"):
        if len(line_of(e)) > 1:
            name = re.sub(r"^River | River$", "", t.get("name") or "")
            add(rivers, QgsGeometry.fromPolylineXY(line_of(e)), [name.replace("Ngare Ngiro", "Ngare Ngiro") or None])
    elif t.get("natural") == "water" or t.get("natural") == "glacier":
        g = area_of(e)
        if g:
            g.convertToMultiType()
            add(water, g, [t["natural"]])
protected = memory("MultiPolygon", [("name", S), ("kind", S)])
KIND = {"Hifadhi ya Taifa ya Mlima Kenya": "park", "Aberdares National Park": "park", "Mount Kenya National Reserve": "reserve"}
SHOW = ("Solio Ranch", "Loldaiga", "Ngare Ndare", "Ol Pejeta Cons", "Lewa Wild", "Borana Cons", "Ol Jogi Cons")
seen = set()
for e in osm("protected") + osm("areas"):
    n = e["tags"].get("name") or ""
    kind = KIND.get(n) or ("private" if any(w in n for w in SHOW) else None)
    g = area_of(e) if kind and n not in seen else None
    if g:
        seen.add(n)
        g.convertToMultiType()
        add(protected, g, [n, kind])
routes = memory("MultiLineString", [("name", S)])
for e in osm("areas"):
    if e["tags"].get("route") in ("hiking", "foot"):
        parts = [line_of(m) for m in e.get("members", []) if len(line_of(m)) > 1]
        if parts:
            add(routes, QgsGeometry.fromMultiPolylineXY(parts), [e["tags"].get("name")])

pin = [("label", S), ("lon", D), ("lat", D), ("side", S), ("vert", S), ("map", S)]
SIDE = {"L": "Left", "R": "Right", "C": "Center", "T": "Center", "B": "Center"}


def pin_values(text, lon, lat, side, w, gap):
    k = (MAIN if w == "m" else INSET)["mm"]
    dx, dy = {"L": (gap, 0), "R": (-gap, 0), "T": (0, gap + 1), "B": (0, -gap - 1), "C": (0, 0)}[side]
    return [text, lon + dx * k, lat + dy * k, SIDE[side], "Half", w]


sites = memory("Point", pin + [("icon", S)])
for name, icon, lon, lat, side, w, _ in PLACES:
    add(sites, QgsGeometry.fromPointXY(QgsPointXY(lon, lat)), pin_values(MAP_NAME.get(name, name), lon, lat, side, w, 2.9) + [icon])
services = memory("Point", pin + [("icon", S)])
for w, group in (("i", SERVICES), ("m", AIRPORTS)):
    for name, icon, lon, lat, side in group:
        add(services, QgsGeometry.fromPointXY(QgsPointXY(lon, lat)), pin_values(name, lon, lat, side, w, 2.5) + [icon])
towns = memory("Point", pin + [("size", I)])
for name, lon, lat, side, size in TOWNS:
    at = TOWN_AT.get(name)               # a hand-placed name, or one beside the dot
    add(towns, QgsGeometry.fromPointXY(QgsPointXY(lon, lat)), pin_values(name, *(at or (lon, lat, side)), "m", 0 if at else 1.7) + [size])
peaks = memory("Point", pin)
for name, lon, lat, side in PEAKS:
    add(peaks, QgsGeometry.fromPointXY(QgsPointXY(lon, lat)), pin_values(name, lon, lat, side, "m", 1.8))
huts = memory("Point", pin)
for name, lon, lat, side in HUTS:
    add(huts, QgsGeometry.fromPointXY(QgsPointXY(lon, lat)), pin_values(name, lon, lat, side, "m", 1.9))
names = memory("Point", [("kind", S)] + pin)
for kind, text, lon, lat in AREA_NAMES:
    add(names, QgsGeometry.fromPointXY(QgsPointXY(lon, lat)), [kind] + pin_values(text, lon, lat, "C", "m", 0))
shields = memory("Point", pin)
for ref, lon, lat, w in SHIELDS:
    near = min(ref_points.get(ref) or [QgsPointXY(lon, lat)], key=lambda q: (q.x() - lon) ** 2 + (q.y() - lat) ** 2)
    add(shields, QgsGeometry.fromPointXY(near), pin_values(ref, near.x(), near.y(), "C", w, 0))
equator = memory("LineString", [("label", S)])
add(equator, QgsGeometry.fromPolylineXY([QgsPointXY(36.6, 0), QgsPointXY(37.95, 0)]), ["Equator"])
for lyr, n in ((roads, "roads"), (streets, "streets"), (buildings, "buildings"), (rail, "railway"), (rivers, "rivers"),
               (water, "water"), (protected, "protected"), (routes, "routes"), (sites, "sites"), (services, "services"),
               (towns, "towns"), (peaks, "peaks"), (huts, "huts"), (names, "area_names"), (shields, "shields"), (equator, "equator")):
    save(lyr, n)
print(f"{roads.featureCount()} road pieces, {protected.featureCount()} protected areas, {routes.featureCount()} hiking routes, {sites.featureCount()} places")

# ---------- layers and styling ----------
svg_dir = os.path.join(QgsApplication.pkgDataPath(), "svg")
LINE = QgsLineSymbol.createSimple


def lines(table, title, where, **props):
    lyr = layer_from_gpkg(table, title, where)
    props = dict({"capstyle": "round", "joinstyle": "round"}, **props)
    lyr.setRenderer(QgsSingleSymbolRenderer(LINE(props)))
    return lyr


def polys(table, title, where, **props):
    lyr = layer_from_gpkg(table, title, where)
    fill(lyr, **props)
    return lyr


dem_file = os.path.join(BASE, "dem_mt_kenya.tif")
dem = QgsRasterLayer(dem_file, "Elevation")
# A smoothed copy of the elevation file in map coordinates, so the shading has no grid pattern
relief = QgsRasterLayer(os.path.join(BASE, "relief_mt_kenya.tif"), "Relief")
shade = QgsHillshadeRenderer(relief.dataProvider(), 1, 315, 45)
shade.setZFactor(1.7)
relief.setRenderer(shade)
relief.resampleFilter().setZoomedInResampler(QgsBilinearRasterResampler())
relief.brightnessFilter().setBrightness(68)
relief.brightnessFilter().setContrast(18)
relief.renderer().setOpacity(0.5)
relief.setBlendMode(E(QPainter, "CompositionMode", "CompositionMode_Multiply"))

STYLE = {
    "park": {"color": "108,150,84,150", "outline_color": COL["park_edge"], "outline_width": "0.5"},
    "reserve": {"color": "150,184,120,95", "outline_color": COL["park_edge"], "outline_width": "0.3"},
    "private": {"color": "205,189,140,120", "outline_color": "#7d6f3a", "outline_width": "0.25"},
}
areas = [polys("protected", t, f"\"kind\" = '{k}'", **STYLE[k]) for k, t in
         (("private", "Conservancies"), ("reserve", "National reserve"), ("park", "National parks"))]
water_l = polys("water", "Lakes and glaciers", None, color=COL["water"], outline_color=COL["river"], outline_width="0.15")
rivers_l = lines("rivers", "Rivers", None, color=COL["river"], width="0.22")
equator_l = lines("equator", "Equator line", None, color=COL["grid"], width="0.18")
rail_l = lines("railway", "Railway", None, color=COL["ink"], width="0.3")
ticks = lines("railway", "Railway ties", None, color=COL["ink"], width="1.3", use_custom_dash="1", customdash="0.25;3", capstyle="flat")
minor = lines("roads", "Local roads", "\"kind\" = 'tertiary'", color=COL["minor"], width="0.25")
second = lines("roads", "Secondary roads", "\"kind\" = 'secondary'", color=COL["road"], width="0.4")
casing = lines("roads", "Main roads, edge", "\"kind\" = 'main'", color="#ffffff", width="1.3")
main_r = lines("roads", "Main roads", "\"kind\" = 'main'", color=COL["road"], width="0.85")
routes_l = lines("routes", "Hiking routes", None, color=COL["ink"], width="0.4", use_custom_dash="1", customdash="1.4;1", capstyle="flat")
build_l = polys("buildings", "Buildings", None, color="#d8cda6", outline_style="no")
street_c = lines("streets", "Streets, edge", None, color="#b9ad84", width="0.75")
street_l = lines("streets", "Streets", None, color="#ffffff", width="0.5")
clear = LINE({"color": "0,0,0,0", "width": "0"})
river_names = layer_from_gpkg("rivers", "River names", "\"name\" IN ('Sagana', 'Ragati', 'Ngare Ndare', 'Nanyuki', 'Likii', 'Thiba', 'Isiolo', 'Timau', 'Rupingazi', 'Gura')")
river_names.setRenderer(QgsSingleSymbolRenderer(clear.clone()))
curved_labels(river_names, "name", fmt(BODY, 6.8, COL["water_label"], italic=True, spacing=0.2, halo=COL["land"]))
street_names = layer_from_gpkg("streets", "Street names", "\"name\" IS NOT NULL AND \"name\" NOT LIKE 'Senza%' AND \"name\" NOT LIKE 'Milimani%' AND \"name\" NOT LIKE '%Lane%' AND \"name\" <> 'Lumumba Road'")
street_names.setRenderer(QgsSingleSymbolRenderer(clear.clone()))
curved_labels(street_names, "name", fmt(BODY, 5.8, COL["muted"], halo="#ffffff"), True)

nothing = {"size": "0", "color": "0,0,0,0", "outline_style": "no"}


def points(table, title, where, style, symbol=None):
    lyr = layer_from_gpkg(table, title, where)
    lyr.setRenderer(QgsSingleSymbolRenderer(symbol or QgsMarkerSymbol.createSimple(nothing)))
    pinned_labels(lyr, style)
    return lyr


def icons(table, title, where, style, size):
    lyr = points(table, title, where, style)
    cats = []
    for icon in sorted({f["icon"] for f in lyr.getFeatures()}):
        sl = QgsSvgMarkerSymbolLayer(os.path.join(svg_dir, icon), size)
        sl.setFillColor(QColor(COL["ink"]))
        sl.setStrokeColor(QColor("#ffffff"))
        sl.setStrokeWidth(0)
        sym = QgsMarkerSymbol()
        sym.changeSymbolLayer(0, sl)
        cats.append(QgsRendererCategory(icon, sym, icon))
    lyr.setRenderer(QgsCategorizedSymbolRenderer("icon", cats))
    return lyr


def shield_format():
    f = fmt(BODY, 6.6, COL["ink"], bold=True)
    b = QgsTextBackgroundSettings()
    b.setEnabled(True)
    b.setType(QgsTextBackgroundSettings.ShapeType.ShapeRectangle)
    b.setSizeType(QgsTextBackgroundSettings.SizeType.SizeBuffer)
    b.setSize(QSizeF(0.7, 0.25))
    b.setRadii(QSizeF(0.6, 0.6))
    b.setFillColor(QColor("#ffffff"))
    b.setStrokeColor(QColor(COL["road"]))
    b.setStrokeWidth(0.3)
    f.setBackground(b)
    return f


simple = QgsMarkerSymbol.createSimple
dot = lambda z: simple({"name": "circle", "color": COL["ink"], "outline_style": "no", "size": str(z)})
tri = simple({"name": "triangle", "color": COL["ink"], "outline_style": "no", "size": "2.4"})
hut = simple({"name": "square", "color": "#ffffff", "outline_color": COL["ink"], "outline_width": "0.35", "size": "1.5"})
halo = COL["land"]
main_top = [
    points("area_names", "Area names", "\"kind\" IN ('other', 'reserve')", fmt(BODY, 8, COL["green"], italic=True, halo=halo)),
    points("area_names", "Park name", "\"kind\" = 'park'", fmt(BODY, 11, COL["green"], italic=True, bold=True, halo=halo)),
    points("area_names", "Equator name", "\"kind\" = 'equator'", fmt(BODY, 7.4, COL["ink"], spacing=0.5)),
    points("area_names", "Road destinations", "\"kind\" = 'dest'", fmt(BODY, 7.4, COL["road"], italic=True, halo=halo)),
    points("shields", "Road numbers", "\"map\" = 'm'", shield_format()),
    points("huts", "Mountain huts", None, fmt(BODY, 7, COL["ink"], halo=halo), hut),
    points("towns", "Smaller towns", "\"size\" = 2", fmt(BODY, 8.6, COL["ink"], halo=halo), dot(1.3)),
    points("towns", "Main towns", "\"size\" = 1", fmt(BODY, 12, COL["ink"], bold=True, halo=halo), dot(1.8)),
    points("peaks", "Mountains", None, fmt(BODY, 8.2, COL["ink"], bold=True, halo=halo), tri),
    icons("services", "Airport", "\"map\" = 'm'", fmt(BODY, 7.4, COL["ink"], halo=halo), 3.4),
    icons("sites", "Places to visit", "\"map\" = 'm'", fmt(BODY, 8.2, COL["ink"], bold=True, halo=halo), 4),
]
inset_top = [
    points("shields", "Road numbers (inset)", "\"map\" = 'i'", shield_format()),
    icons("services", "Services (inset)", "\"map\" = 'i'", fmt(BODY, 7.4, COL["ink"], halo="#ffffff"), 3.4),
    icons("sites", "Places to visit (inset)", "\"map\" = 'i'", fmt(BODY, 8.6, COL["ink"], bold=True, halo="#ffffff"), 4.2),
]
base_main = areas + [relief, water_l, rivers_l, equator_l, minor, rail_l, ticks, second, casing, main_r, routes_l, river_names]
base_inset = [build_l, water_l, rivers_l, equator_l, street_c, street_l, rail_l, ticks, second, casing, main_r, street_names]
ordered = []
for lyr in areas + [relief, build_l, water_l, rivers_l, equator_l, street_c, street_l] + base_main[4:] + [street_names] + inset_top + main_top:
    if lyr not in ordered:
        ordered.append(lyr)
        project.addMapLayer(lyr)

# ---------- title profile: Nanyuki over the summit to Chogoria ----------
SECTION = [(37.0746, 0.0140), (37.3084, -0.1521), (37.6320, -0.2289)]
prov = dem.dataProvider()
heights, dist, total = [], [], 0.0
for (ax, ay), (bx, by) in zip(SECTION, SECTION[1:]):
    km = math.hypot((bx - ax) * 111.32, (by - ay) * 110.57)
    n = int(km / 0.2)
    for k in range(n):
        q = QgsPointXY(ax + (bx - ax) * k / n, ay + (by - ay) * k / n)
        heights.append(prov.sample(q, 1)[0])
        dist.append(total + km * k / n)
    total += km
top_i = min(range(len(dist)), key=lambda i: abs(dist[i] - math.hypot((SECTION[1][0] - SECTION[0][0]) * 111.32, (SECTION[1][1] - SECTION[0][1]) * 110.57)))
heights[top_i] = 5199
FLOOR, BASE_Y, TOP_Y = 1200, 36.0, 8.5
K = (BASE_Y - TOP_Y) / (5199 - FLOOR)
PX = 141 / total
EXAGGERATION = round(K / PX * 1000 * 10) / 10
ridge = " ".join(f"{d * PX:.2f},{BASE_Y - (h - FLOOR) * K:.2f}" for d, h in zip(dist, heights))
last = BASE_Y - (heights[-1] - FLOOR) * K
with open(os.path.join(BASE, "mt-kenya-title-art.svg"), "w", encoding="utf-8") as f:
    f.write(f"""<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 -3 144 44" width="144mm" height="44mm">
<polygon fill="{COL['tan']}" points="0,{BASE_Y} {ridge} 144,{last:.2f} 144,{BASE_Y}"/>
<path stroke="{COL['ink']}" stroke-width=".2" d="M0 {BASE_Y} H144"/>
<polyline fill="none" stroke="{COL['road']}" stroke-width=".45" stroke-linejoin="round" points="{ridge} 144,{last:.2f}"/></svg>""")
with open(os.path.join(BASE, "mt-kenya-north.svg"), "w", encoding="utf-8") as f:
    f.write('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 10 14" width="10mm" height="14mm">'
            '<path fill="#141414" d="M5 0 L8.6 13 L5 10.4 Z"/><path fill="none" stroke="#141414" stroke-width=".5" '
            'stroke-linejoin="round" d="M5 .9 L1.6 12.6 L5 10.2 Z"/></svg>')

# ---------- layouts: A3 landscape ----------
W, H, PANEL = 420, 297, 141
to_map = QgsCoordinateTransform(QgsCoordinateReferenceSystem("EPSG:4326"), project.crs(), project)


def build(title, bleed):
    lay = QgsPrintLayout(project)
    lay.initializeDefaults()
    lay.setName(title)
    lay.pageCollection().page(0).setPageSize(QgsLayoutSize(W + 2 * bleed, H + 2 * bleed, MM))
    project.layoutManager().addLayout(lay)

    def put(item, x, y, w, h, name):
        item.attemptMove(QgsLayoutPoint(x + bleed, y + bleed, MM))
        item.attemptResize(QgsLayoutSize(w, h, MM))
        item.setId(name)
        lay.addLayoutItem(item)
        return item

    def box(x, y, w, h, name, kind="Rectangle", **style):
        r = QgsLayoutItemShape(lay)
        r.setShapeType(E(QgsLayoutItemShape, "Shape", kind))
        r.setSymbol(QgsFillSymbol.createSimple(style))
        return put(r, x, y, w, h, name)

    def rule(x, y, w, name, **style):
        r = QgsLayoutItemPolyline(QPolygonF([QPointF(x + bleed, y + bleed), QPointF(x + w + bleed, y + bleed)]), lay)
        r.setSymbol(LINE(style))
        r.setId(name)
        lay.addLayoutItem(r)

    def text(content, style, x, y, w, h, name, align="AlignLeft", valign="AlignTop"):
        t = QgsLayoutItemLabel(lay)
        t.setText(content)
        t.setTextFormat(style)
        t.setMarginX(0)
        t.setMarginY(0)
        t.setHAlign(E(Qt, "AlignmentFlag", align))
        t.setVAlign(E(Qt, "AlignmentFlag", valign))
        return put(t, x, y, w, h, name)

    def picture(path, x, y, w, h, name):
        p = QgsLayoutItemPicture(lay)
        p.setPicturePath(path)
        p.setSvgFillColor(QColor(COL["ink"]))
        p.setSvgStrokeWidth(0)
        return put(p, x, y, w, h, name)

    def add_map(layers, x, y, w, h, spec, name, shift=0):
        m = QgsLayoutItemMap(lay)
        put(m, x, y, w, h, name)
        m.setBackgroundColor(QColor(COL["land"]))
        m.setLayers(list(reversed(layers)))
        m.setKeepLayerSet(True)
        c = to_map.transform(QgsPointXY(*spec["center"]))
        dx, dy, off = w / 2000 * spec["scale"], h / 2000 * spec["scale"], shift / 1000 * spec["scale"]
        m.setExtent(QgsRectangle(c.x() - dx - off, c.y() - dy, c.x() + dx - off, c.y() + dy))
        return m

    def scalebar(link, step, segments, x, y, name, unit=KM, word="km"):
        sb = QgsLayoutItemScaleBar(lay)
        sb.setStyle("Line Ticks Up")
        sb.setLinkedMap(link)
        sb.applyDefaultSize(unit)
        sb.setUnits(unit)
        sb.setUnitsPerSegment(step)
        sb.setNumberOfSegments(segments)
        sb.setNumberOfSegmentsLeft(0)
        sb.setUnitLabel(word)
        sb.setHeight(1.6)
        sb.setTextFormat(fmt(BODY, 7, COL["ink"]))
        sb.update()
        z = sb.sizeWithUnits()
        put(sb, x, y - z.height(), z.width(), z.height(), name)

    m = add_map(base_main + main_top, -bleed, -bleed, W - PANEL + bleed, H + 2 * bleed, MAIN, "Main map", bleed / 2)
    px, pw = W - PANEL, PANEL - 18
    x = px + 9
    box(px, -bleed, PANEL + bleed, H + 2 * bleed, "Panel", color=COL["paper"], outline_style="no")
    picture(os.path.join(BASE, "mt-kenya-title-art.svg"), px, -3, PANEL + 3, 44, "Title profile")
    text("Batian, 5,199 m", fmt(BODY, 8, COL["ink"], bold=True), px + dist[top_i] * PX + 3, 7.6, 40, 4, "Profile Batian")
    text("Nanyuki", fmt(BODY, 7, COL["ink"]), x, BASE_Y - (heights[0] - FLOOR) * K - 5.6, 30, 3.6, "Profile Nanyuki")
    text("Chogoria", fmt(BODY, 7, COL["ink"]), W - 39, last - 7.2, 30, 3.6, "Profile Chogoria", "AlignRight")
    text(f"Nanyuki to Chogoria over the summit, {round(total)} km. Heights exaggerated {EXAGGERATION:g} times.",
         fmt(BODY, 6.4, COL["muted"]), x, 38.4, pw, 3.6, "Profile caption")
    text("Mt. Kenya\nand Nanyuki", fmt(DISPLAY, 40, COL["ink"], line=0.82), x, 47, pw, 27, "Title")

    iy, ih = 80, 105
    text("Nanyuki town", fmt(DISPLAY, 12, COL["ink"], spacing=0.4), x, iy, pw, 5, "Inset title")
    ins = add_map(base_inset + inset_top, x, iy + 5.6, pw, ih, INSET, "Inset map")
    ins.setFrameEnabled(True)
    ins.setFrameStrokeColor(QColor(COL["road"]))
    ov = m.overview()
    ov.setLinkedMap(ins)
    ov.setBlendMode(E(QPainter, "CompositionMode", "CompositionMode_SourceOver"))
    ov.setFrameSymbol(QgsFillSymbol.createSimple({"style": "no", "outline_color": COL["ink"], "outline_width": "0.3", "outline_style": "dash"}))
    box(x + pw - 35.5, iy + 5.6 + ih - 13.6, 35.3, 13.4, "Inset scale backing", color="255,255,255,215", outline_style="no")
    scalebar(ins, 0.5, 2, x + pw - 34, iy + 5.6 + ih - 1, "Inset scale bar")

    ly = 197
    text("Where to stop", fmt(DISPLAY, 15, COL["ink"], spacing=0.4), x, ly, pw, 6, "List title")
    for i, (name, icon, *_, note) in enumerate(PLACES):
        y = ly + 8.8 + i * 6.6
        picture(os.path.join(svg_dir, icon), x, y, 3.8, 3.8, f"Icon {i + 1}")
        text(name, fmt(BODY, 7.4, COL["ink"], bold=True), x + 6, y + 0.4, 50, 4, f"Name {i + 1}")
        text(note, fmt(BODY, 7.2, COL["ink"]), x + 54, y + 0.4, pw - 54, 4, f"Note {i + 1}")
    text("Map data © OpenStreetMap contributors, available under the Open Database License: openstreetmap.org/copyright. "
         "Peak heights: Kenya Wildlife Service. Relief and profile: produced using Copernicus WorldDEM-90 © DLR e.V. 2010-2014 and "
         "© Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA; all rights reserved. "
         "Map by Deron Bennett, December 2026.",
         fmt(BODY, 5.4, COL["muted"], line=0.95), x, 276, pw, 13, "Credits")

    # Key, lower right of the map
    kw, kh = 66, 58
    kx, ky = px - kw - 6, H - kh - 8
    box(kx, ky, kw, kh, "Key box", color=COL["paper"], outline_color=COL["ink"], outline_width="0.2")
    kx, ky = kx + 4, ky + 3.5
    text("Key", fmt(DISPLAY, 13, COL["ink"], spacing=0.4), kx, ky, 30, 5, "Key title")
    rows = [("line", "Main road", dict(color=COL["road"], width="0.85")), ("line", "Secondary road", dict(color=COL["road"], width="0.4")),
            ("line", "Local road", dict(color=COL["minor"], width="0.25")), ("line", "Hiking route", dict(color=COL["ink"], width="0.4", use_custom_dash="1", customdash="1.4;1")),
            ("line", "Railway", dict(color=COL["ink"], width="0.3"))]
    for i, (_, words, st) in enumerate(rows):
        y = ky + 8.4 + i * 5
        rule(kx, y, 8, f"Key {words}", **st)
        if words == "Railway":
            rule(kx + 0.4, y, 7.4, "Key railway ties", color=COL["ink"], width="1.3", use_custom_dash="1", customdash="0.25;2", capstyle="flat")
        text(words, fmt(BODY, 7.2, COL["ink"]), kx + 10, y - 2, 22, 4, f"Key text {words}", valign="AlignVCenter")
    for i, (kind, words) in enumerate((("park", "National park"), ("reserve", "National reserve"), ("private", "Conservancy"))):
        y = ky + 6.6 + i * 5
        box(kx + 33, y, 6, 3.6, f"Key backing {words}", color=COL["land"], outline_style="no")
        box(kx + 33, y, 6, 3.6, f"Key {words}", **STYLE[kind])
        text(words, fmt(BODY, 7.2, COL["ink"]), kx + 41, y - 0.2, 20, 4, f"Key text {words}", valign="AlignVCenter")
    y = ky + 6.6 + 15
    box(kx + 35, y + 0.8, 2.3, 2.1, "Key peak", "Triangle", color=COL["ink"], outline_style="no")
    text("Peak", fmt(BODY, 7.2, COL["ink"]), kx + 41, y - 0.2, 20, 4, "Key text peak", valign="AlignVCenter")
    box(kx + 35.3, y + 6, 1.5, 1.5, "Key hut", color="#ffffff", outline_color=COL["ink"], outline_width="0.35")
    text("Mountain hut", fmt(BODY, 7.2, COL["ink"]), kx + 41, y + 4.8, 20, 4, "Key text hut", valign="AlignVCenter")
    scalebar(m, 5, 2, kx - 1, ky + 45, "Scale bar, kilometers")
    scalebar(m, 5, 1, kx - 1, ky + 54.5, "Scale bar, miles", MI, "mi")
    picture(os.path.join(BASE, "mt-kenya-north.svg"), kx + 50, ky + 36, 6.4, 9, "North arrow")
    text("N", fmt(DISPLAY, 10, COL["ink"]), kx + 50, ky + 45.6, 6.4, 5, "North arrow letter", "AlignHCenter")

    return lay


a3 = build("Mt. Kenya A3", 0)
a3_bleed = build("Mt. Kenya A3 with bleed", 3)

# ---------- save and export ----------
project.writeEntryBool("Paths", "/Absolute", False)
if not project.write(PROJECT_FILE):
    raise RuntimeError("Could not save the project")
png = QgsLayoutExporter.ImageExportSettings()
png.dpi = 300
sv = QgsLayoutExporter.SvgExportSettings()
sv.exportAsLayers = sv.exportLabelsToSeparateLayers = sv.forceVectorOutput = True
sv.dpi = 300
out = lambda n: os.path.join(BASE, n)
results = [QgsLayoutExporter(a3).exportToImage(out("mt-kenya-map.png"), png),
           QgsLayoutExporter(a3).exportToPdf(out("mt-kenya-map.pdf"), QgsLayoutExporter.PdfExportSettings()),
           QgsLayoutExporter(a3_bleed).exportToPdf(out("mt-kenya-map-bleed.pdf"), QgsLayoutExporter.PdfExportSettings()),
           QgsLayoutExporter(a3).exportToSvg(out("mt-kenya-map-layers.svg"), sv)]
print("Export results (0 = success):", [int(r) for r in results])

# QGIS doesn't crop maps to their frames in a layered SVG, so add the crops here
with open(out("mt-kenya-map-layers.svg"), encoding="utf-8") as f:
    doc = f.read()
u = float(re.search(r'viewBox="0 0 (\d+)', doc).group(1)) / W
crops = ""
for key, name in (("main", "Main map"), ("inset", "Inset map")):
    it = a3.itemById(name)
    pos, size = it.positionWithUnits(), it.sizeWithUnits()
    crops += (f'<clipPath id="crop-{key}"><rect x="{pos.x() * u:.1f}" y="{pos.y() * u:.1f}" '
              f'width="{size.width() * u:.1f}" height="{size.height() * u:.1f}"/></clipPath>')
    doc = re.sub(rf'(<g )([^>]*id="{name}: (?!Frame)[^"]*")', rf'\1clip-path="url(#crop-{key})" \2', doc)
# keep the relief blending with the colors under it
doc = re.sub(r'(<g )([^>]*id="Main map: Relief")', r'\1style="mix-blend-mode:multiply" \2', doc)
doc = doc.replace("<defs/>", f"<defs>{crops}</defs>", 1).replace('version="1.2"', 'version="1.1"', 1).replace(' baseProfile="tiny"', "", 1)
with open(out("mt-kenya-map-layers.svg"), "w", encoding="utf-8") as f:
    f.write(doc)
print("Done. Files are in", BASE)
