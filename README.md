# Mt. Kenya and Nanyuki

**Live page:** https://rokpangolin.github.io/mt-kenya-map/

An A3 visitor map of Mt. Kenya and Nanyuki: the roads in, the three main park gates, hiking routes, and ten places to stop, with a street map of Nanyuki and a profile of the mountain. It is an overview map, not for navigation.

## Run it yourself

You need Python 3, QGIS 3.40 or newer, and the free fonts Bebas Neue and DM Sans.

1. Put this folder at `Documents/GIS/mt-kenya-map`, or set `MTKENYA_DIR` to wherever it is.
2. Run `python get_data.py` to download the OpenStreetMap data. On Windows with a conda environment named `gis`, double-click `run.bat`.
3. In QGIS, start from an empty project, open `mt_kenya_map.py` in the Python Console editor and run it.

It writes the data (`mt_kenya.gpkg`), the QGIS project, and PNG, PDF, print-shop PDF with bleed, and layered SVG versions. The text on the map is in the lists at the top of the script.

## Files

| File | What it is |
| --- | --- |
| `get_data.py`, `run.bat` | Download the OpenStreetMap data |
| `mt_kenya_map.py` | Builds the map in QGIS |
| `dem_mt_kenya.tif` | Elevation data for the relief and profile |
| `mt-kenya-map.pdf`, `mt-kenya-map.png` | The finished A3 map |
| `index.html`, `*.webp`, `og.jpg` | The web page and its images |

## Sources

- Map data: © OpenStreetMap contributors, Open Database License (https://www.openstreetmap.org/copyright)
- Peak heights: Kenya Wildlife Service
- Elevation: produced using Copernicus WorldDEM-90 © DLR e.V. 2010-2014 and © Airbus Defence and Space GmbH 2014-2018, provided under COPERNICUS by the European Union and ESA; all rights reserved

Map by Deron Bennett. Portfolio: https://rokpangolin.github.io/
