"""
Builds docs/maps/density.html: population density of London's boroughs
overlaid with the London Fire Brigade fire stations.

Usage (from the repository root):
    pip install folium
    python maps/build_density_map.py
"""

import csv
import json
import math
from pathlib import Path

import folium
from folium.plugins import Fullscreen, HeatMap

ROOT = Path(__file__).resolve().parent.parent
BOROUGHS = ROOT / "data" / "reference" / "london_boroughs_density_1999.geojson"
STATIONS = ROOT / "data" / "reference" / "stations.csv"
CENSUS_2021 = ROOT / "data" / "reference" / "census_2021_boroughs.csv"
OUTPUT = ROOT / "docs" / "maps" / "density.html"

DENSITY_1999 = "Population_per_square_kilometre"
DENSITY_2021 = "density_2021"


def ring_centroid(ring):
    """Centroid (polygon formula) of a ring [[lon, lat], ...]."""
    area = cx = cy = 0.0
    for (x0, y0), (x1, y1) in zip(ring, ring[1:] + ring[:1]):
        cross = x0 * y1 - x1 * y0
        area += cross
        cx += (x0 + x1) * cross
        cy += (y0 + y1) * cross
    area *= 0.5
    if area == 0:
        xs, ys = zip(*ring)
        return sum(ys) / len(ys), sum(xs) / len(xs)
    return cy / (6 * area), cx / (6 * area)


def feature_centroid(geometry):
    """Centroid of the largest outer ring (lat, lon)."""
    polys = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polys = [polys]
    outer = max((p[0] for p in polys), key=len)
    return ring_centroid([tuple(pt[:2]) for pt in outer])


def load_stations():
    with STATIONS.open(newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def load_census_2021():
    with CENSUS_2021.open(newline="", encoding="utf-8") as f:
        return {r["code"]: r for r in csv.DictReader(f)}


def add_choropleth(m, boroughs, field, label, show):
    """Density layer with a detailed tooltip."""
    layer = folium.Choropleth(
        geo_data=boroughs,
        data={f["properties"]["NAME"]: f["properties"][field] for f in boroughs["features"]},
        key_on="feature.properties.NAME",
        fill_color="YlOrRd",
        bins=[0, 4000, 7000, 10000, 13000, 16000],
        fill_opacity=0.65,
        line_opacity=0.4,
        legend_name="Population density (people per km²)",
        name=label,
        show=show,
    ).add_to(m)
    folium.GeoJsonTooltip(
        fields=["NAME", "zone", DENSITY_2021, DENSITY_1999, "population_2021", "stations_actives"],
        aliases=["Borough:", "Area:", "Density 2021 (people/km²):", "Density 1999 (people/km²):",
                 "Population 2021:", "Active fire stations:"],
        localize=True,
    ).add_to(layer.geojson)
    return layer


def main():
    boroughs = json.loads(BOROUGHS.read_text(encoding="utf-8"))
    stations = load_stations()
    census = load_census_2021()

    # Number of active stations per borough, added to the properties for the tooltip
    active_by_borough = {}
    for s in stations:
        if s["status"] == "active":
            active_by_borough[s["borough"]] = active_by_borough.get(s["borough"], 0) + 1
    for feat in boroughs["features"]:
        props = feat["properties"]
        props["stations_actives"] = active_by_borough.get(props["NAME"], 0)
        props["zone"] = "Inner London" if props.get("ONS_INNER") == "T" else "Outer London"
        c2021 = census[props["GSS_CODE"]]
        props[DENSITY_2021] = float(c2021["density_2021_per_km2"])
        props["population_2021"] = int(c2021["population_2021"])

    m = folium.Map(location=[51.49, -0.10], zoom_start=10, tiles=None, control_scale=True)
    folium.TileLayer("OpenStreetMap", name="OpenStreetMap").add_to(m)

    # 1. Density layers (2021 shown by default, 1999 for comparison).
    #    Same colour classes for both years, a single legend.
    add_choropleth(m, boroughs, DENSITY_2021, "Density 2021 (census)", show=True)
    old = add_choropleth(m, boroughs, DENSITY_1999, "Density 1999", show=False)
    for key in list(old._children):
        if key.startswith("color_map"):
            del old._children[key]

    # 2. Heatmap (log of density at each borough centroid)
    heat_points = []
    for feat in boroughs["features"]:
        lat, lon = feature_centroid(feat["geometry"])
        heat_points.append([lat, lon, math.log(feat["properties"][DENSITY_2021])])
    HeatMap(heat_points, name="Density heatmap 2021", radius=25, blur=25,
            min_opacity=0.2, show=False).add_to(m)

    # 3. LFB fire stations
    active_stations = folium.FeatureGroup(name="Active fire stations")
    closed_stations = folium.FeatureGroup(name="Stations closed in 2014")
    for s in stations:
        closed = s["status"] != "active"
        folium.CircleMarker(
            location=[float(s["latitude"]), float(s["longitude"])],
            radius=5 if closed else 3.5,
            color="#b00020" if closed else "#1f3b73",
            fill=True,
            fill_opacity=0.9,
            weight=1,
            popup=folium.Popup(
                f"<b>{s['station']}</b><br>{s['address']}<br>{s['borough']}"
                + ("<br><i>Closed in 2014</i>" if closed else ""),
                max_width=260,
            ),
            tooltip=s["station"],
        ).add_to(closed_stations if closed else active_stations)
    active_stations.add_to(m)
    closed_stations.add_to(m)

    title = """
    <div style="position:fixed;top:12px;left:60px;z-index:9999;background:rgba(255,255,255,.92);
                padding:10px 14px;border-radius:8px;box-shadow:0 1px 4px rgba(0,0,0,.25);
                font-family:system-ui,sans-serif;max-width:340px">
      <div style="font-weight:700;font-size:15px">London population density and fire stations</div>
      <div style="font-size:12px;color:#555;margin-top:3px">
        Population density by borough (2021 census, compared with 1999) and the
        113 London Fire Brigade stations, including the 10 closed in 2014.
      </div>
      <div style="font-size:12px;margin-top:6px"><a href="../" style="color:#b3261e">&larr; Back to the analysis</a> &middot; <a href="./" style="color:#b3261e">All maps</a></div>
    </div>"""
    m.get_root().html.add_child(folium.Element(title))
    m.get_root().header.add_child(folium.Element(
        "<title>London population density and fire stations</title>"))

    Fullscreen().add_to(m)
    folium.LayerControl(collapsed=False).add_to(m)
    m.save(OUTPUT)
    print(f"Map written to {OUTPUT}")


if __name__ == "__main__":
    main()
