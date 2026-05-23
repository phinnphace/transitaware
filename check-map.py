import json
import re
from pathlib import Path

import pandas as pd

from Homeicordinates import ORIGIN


RESULTS_CSV = Path("transit_matrix_results.csv")
ROUTE_POLYLINES_JSON = Path("route_polylines.json")
REDLINING_JSON = Path("mappinginequality.json")
OUTPUT_HTML = Path("transit_time_map.html")


def duration_to_minutes(duration: object) -> float | None:
    if pd.isna(duration):
        return None

    match = re.fullmatch(r"(\d+(?:\.\d+)?)s", str(duration).strip())
    if not match:
        return None

    return round(float(match.group(1)) / 60, 1)


def meters_to_miles(meters: object) -> float | None:
    if pd.isna(meters):
        return None
    return round(float(meters) / 1609.344, 2)


def color_for_minutes(minutes: float | None) -> str:
    if minutes is None:
        return "#6b7280"
    if minutes <= 45:
        return "#2a9d8f"
    if minutes <= 60:
        return "#e9c46a"
    if minutes <= 75:
        return "#f4a261"
    return "#e76f51"


def route_lookup() -> dict[int, dict]:
    if not ROUTE_POLYLINES_JSON.exists():
        return {}

    data = json.loads(ROUTE_POLYLINES_JSON.read_text(encoding="utf-8"))
    return {route["index"]: route for route in data.get("routes", [])}


def madison_redlining_features() -> dict:
    if not REDLINING_JSON.exists():
        return {"type": "FeatureCollection", "features": []}

    data = json.loads(REDLINING_JSON.read_text(encoding="utf-8"))
    features = [
        feature
        for feature in data.get("features", [])
        if feature.get("properties", {}).get("city") == "Madison"
        and feature.get("properties", {}).get("state") == "WI"
    ]
    return {"type": "FeatureCollection", "features": features}


def build_map_data(df: pd.DataFrame) -> list[dict]:
    routes_by_index = route_lookup()
    rows = []

    for index, row in df.iterrows():
        outbound_minutes = duration_to_minutes(row.get("outbound_duration"))
        return_minutes = duration_to_minutes(row.get("return_duration"))
        round_trip_minutes = (
            round(outbound_minutes + return_minutes, 1)
            if outbound_minutes is not None and return_minutes is not None
            else None
        )
        route = routes_by_index.get(index, {})

        rows.append(
            {
                "name": row["Name"],
                "address": row["Street Address"],
                "lat": float(row["lat"]),
                "lng": float(row["lng"]),
                "outboundMinutes": outbound_minutes,
                "returnMinutes": return_minutes,
                "roundTripMinutes": round_trip_minutes,
                "outboundMiles": meters_to_miles(row.get("outbound_distance_meters")),
                "returnMiles": meters_to_miles(row.get("return_distance_meters")),
                "condition": row.get("outbound_condition"),
                "returnCondition": row.get("return_condition"),
                "color": color_for_minutes(round_trip_minutes),
                "outboundPolyline": route.get("outbound", {}).get("encodedPolyline"),
                "returnPolyline": route.get("return", {}).get("encodedPolyline"),
            }
        )

    return rows


def write_html(restaurants: list[dict]) -> None:
    redlining = madison_redlining_features()
    routed_count = sum(
        1 for row in restaurants if row["outboundPolyline"] or row["returnPolyline"]
    )
    fastest = min(
        (r for r in restaurants if r["roundTripMinutes"] is not None),
        key=lambda r: r["roundTripMinutes"],
    )
    slowest = max(
        (r for r in restaurants if r["roundTripMinutes"] is not None),
        key=lambda r: r["roundTripMinutes"],
    )

    html = f"""<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8">
  <meta name="viewport" content="width=device-width, initial-scale=1">
  <title>Transit Time to Dinner</title>
  <link rel="stylesheet" href="https://unpkg.com/leaflet@1.9.4/dist/leaflet.css">
  <style>
    :root {{
      --ink: #1d1a16;
      --paper: #fbf7ef;
      --muted: #746c61;
      --line: #d6c9b8;
      --home: #264653;
    }}

    * {{ box-sizing: border-box; }}

    body {{
      margin: 0;
      color: var(--ink);
      background: var(--paper);
      font-family: Georgia, "Times New Roman", serif;
    }}

    .layout {{
      display: grid;
      grid-template-columns: minmax(310px, 390px) 1fr;
      min-height: 100vh;
    }}

    aside {{
      padding: 28px 26px;
      border-right: 1px solid var(--line);
      background:
        linear-gradient(180deg, rgba(255, 255, 255, 0.72), rgba(251, 247, 239, 0.95)),
        repeating-linear-gradient(0deg, rgba(29, 26, 22, 0.025), rgba(29, 26, 22, 0.025) 1px, transparent 1px, transparent 7px);
      overflow: auto;
    }}

    h1 {{
      margin: 0 0 10px;
      font-size: 38px;
      line-height: 0.95;
      font-weight: 700;
      letter-spacing: 0;
    }}

    .subtitle {{
      margin: 0 0 20px;
      color: var(--muted);
      font-size: 15px;
      line-height: 1.45;
    }}

    .stat-grid {{
      display: grid;
      grid-template-columns: 1fr 1fr;
      gap: 10px;
      margin-bottom: 18px;
    }}

    .stat {{
      border-top: 2px solid var(--ink);
      padding-top: 8px;
    }}

    .stat span {{
      display: block;
      color: var(--muted);
      font-size: 12px;
      text-transform: uppercase;
      letter-spacing: 0.08em;
    }}

    .stat strong {{
      display: block;
      margin-top: 4px;
      font-size: 20px;
      line-height: 1.05;
    }}

    .legend {{
      display: grid;
      gap: 8px;
      margin: 16px 0 18px;
      font-size: 14px;
    }}

    .legend-row {{
      display: flex;
      align-items: center;
      gap: 9px;
    }}

    .swatch {{
      width: 16px;
      height: 16px;
      border: 1px solid rgba(29, 26, 22, 0.25);
      border-radius: 50%;
    }}

    .note {{
      margin: 14px 0;
      color: var(--muted);
      font-size: 13px;
      line-height: 1.4;
    }}

    .restaurant-list {{
      display: grid;
      gap: 8px;
      margin-top: 16px;
    }}

    button.restaurant {{
      width: 100%;
      padding: 10px 0;
      border: 0;
      border-top: 1px solid var(--line);
      color: var(--ink);
      background: transparent;
      font: inherit;
      text-align: left;
      cursor: pointer;
    }}

    button.restaurant:hover,
    button.restaurant:focus-visible {{
      color: #a33b20;
      outline: none;
    }}

    button.restaurant strong {{
      display: block;
      font-size: 15px;
    }}

    button.restaurant span {{
      display: block;
      margin-top: 3px;
      color: var(--muted);
      font-size: 13px;
    }}

    #map {{
      width: 100%;
      height: 100vh;
      min-height: 620px;
    }}

    .leaflet-control-layers {{
      border-radius: 4px;
      box-shadow: 0 8px 24px rgba(0, 0, 0, 0.14);
      font: 13px/1.35 Georgia, "Times New Roman", serif;
    }}

    .leaflet-popup-content-wrapper {{
      border-radius: 4px;
      box-shadow: 0 10px 28px rgba(0, 0, 0, 0.18);
    }}

    .popup-title {{
      margin: 0 0 6px;
      font-size: 17px;
      font-weight: 700;
    }}

    .popup-meta {{
      margin: 0;
      color: #5d554c;
      font-size: 13px;
      line-height: 1.5;
    }}

    .leaflet-marker-icon.home-dot {{
      background: var(--home);
      border: 3px solid #ffffff;
      border-radius: 50%;
      box-shadow: 0 0 0 3px rgba(38, 70, 83, 0.28);
    }}

    @media (max-width: 800px) {{
      .layout {{ grid-template-columns: 1fr; }}
      aside {{
        border-right: 0;
        border-bottom: 1px solid var(--line);
      }}
      #map {{
        height: 72vh;
        min-height: 520px;
      }}
    }}
  </style>
</head>
<body>
  <main class="layout">
    <aside>
      <h1>Transit Time to Dinner</h1>
      <p class="subtitle">Round-trip bus time from home to ten Madison restaurants. Outbound assumes Wednesday 5:00 PM; return assumes Wednesday 8:00 PM.</p>

      <section class="stat-grid" aria-label="Transit summary">
        <div class="stat">
          <span>Fastest</span>
          <strong>{fastest["name"]}</strong>
          <span>{fastest["roundTripMinutes"]} min round trip</span>
        </div>
        <div class="stat">
          <span>Slowest</span>
          <strong>{slowest["name"]}</strong>
          <span>{slowest["roundTripMinutes"]} min round trip</span>
        </div>
      </section>

      <section class="legend" aria-label="Transit color legend">
        <div class="legend-row"><span class="swatch" style="background:#2a9d8f"></span>45 min or less</div>
        <div class="legend-row"><span class="swatch" style="background:#e9c46a"></span>46-60 min</div>
        <div class="legend-row"><span class="swatch" style="background:#f4a261"></span>61-75 min</div>
        <div class="legend-row"><span class="swatch" style="background:#e76f51"></span>More than 75 min</div>
      </section>

      <p class="note">Layer control is in the upper-right corner. Transit routes and points are on by default; HOLC polygons are off by default so they cannot hide the route layer.</p>
      <p class="note">{routed_count} restaurants have route geometry loaded from <code>route_polylines.json</code>.</p>

      <div class="restaurant-list" id="restaurantList"></div>
    </aside>
    <div id="map" aria-label="Layered map of transit routes, restaurants, and Madison HOLC areas"></div>
  </main>

  <script src="https://unpkg.com/leaflet@1.9.4/dist/leaflet.js"></script>
  <script>
    const home = {json.dumps({"name": ORIGIN.get("name", "Home"), "lat": ORIGIN["lat"], "lng": ORIGIN["lng"]})};
    const restaurants = {json.dumps(restaurants, indent=6)};
    const redlining = {json.dumps(redlining, indent=6)};

    const map = L.map("map", {{
      zoomControl: true,
      scrollWheelZoom: true
    }});

    const standardBaseMap = L.tileLayer("https://{{s}}.tile.openstreetmap.org/{{z}}/{{x}}/{{y}}.png", {{
      maxZoom: 19,
      attribution: "&copy; OpenStreetMap contributors"
    }});

    const mutedBaseMap = L.tileLayer("https://{{s}}.basemaps.cartocdn.com/light_all/{{z}}/{{x}}/{{y}}{{r}}.png", {{
      maxZoom: 20,
      attribution: "&copy; OpenStreetMap contributors &copy; CARTO"
    }});

    standardBaseMap.addTo(map);

    map.createPane("holcPane");
    map.getPane("holcPane").style.zIndex = 320;
    map.getPane("holcPane").style.pointerEvents = "auto";
    map.createPane("routePane");
    map.getPane("routePane").style.zIndex = 460;
    map.createPane("returnRoutePane");
    map.getPane("returnRoutePane").style.zIndex = 470;
    map.createPane("pointPane");
    map.getPane("pointPane").style.zIndex = 650;

    const holcLayer = L.layerGroup();
    const outboundRouteLayer = L.layerGroup().addTo(map);
    const returnRouteLayer = L.layerGroup().addTo(map);
    const fallbackLineLayer = L.layerGroup().addTo(map);
    const pointLayer = L.layerGroup().addTo(map);

    const markerByName = new Map();

    function minutesLabel(value) {{
      return value === null ? "No route" : `${{value}} min`;
    }}

    function holcColor(grade) {{
      const normalized = String(grade || "").trim();
      return {{
        A: "#76a865",
        B: "#4f8fc6",
        C: "#e6c65a",
        D: "#d45a4f"
      }}[normalized] || "#9ca3af";
    }}

    function holcStyle(feature) {{
      const color = holcColor(feature.properties.grade);
      return {{
        pane: "holcPane",
        color,
        weight: 1.2,
        fillColor: color,
        fillOpacity: 0.2,
        opacity: 0.82
      }};
    }}

    function holcPopup(feature, layer) {{
      const props = feature.properties || {{}};
      layer.bindPopup(`
        <p class="popup-title">HOLC ${{props.label || props.grade || "Area"}}</p>
        <p class="popup-meta">
          Grade: ${{props.grade || "Unknown"}}<br>
          Category: ${{props.category || "Unknown"}}
        </p>
      `);
    }}

    function decodePolyline(encoded) {{
      if (!encoded) {{
        return null;
      }}

      let index = 0;
      let lat = 0;
      let lng = 0;
      const coordinates = [];

      while (index < encoded.length) {{
        let result = 0;
        let shift = 0;
        let byte = null;

        do {{
          byte = encoded.charCodeAt(index++) - 63;
          result |= (byte & 0x1f) << shift;
          shift += 5;
        }} while (byte >= 0x20);

        lat += (result & 1) ? ~(result >> 1) : (result >> 1);
        result = 0;
        shift = 0;

        do {{
          byte = encoded.charCodeAt(index++) - 63;
          result |= (byte & 0x1f) << shift;
          shift += 5;
        }} while (byte >= 0x20);

        lng += (result & 1) ? ~(result >> 1) : (result >> 1);
        coordinates.push([lat / 1e5, lng / 1e5]);
      }}

      return coordinates;
    }}

    L.geoJSON(redlining, {{
      pane: "holcPane",
      style: holcStyle,
      onEachFeature: holcPopup
    }}).addTo(holcLayer);

    const homeIcon = L.divIcon({{
      className: "home-dot",
      iconSize: [20, 20],
      iconAnchor: [10, 10]
    }});

    const homeMarker = L.marker([home.lat, home.lng], {{
      icon: homeIcon,
      pane: "pointPane"
    }})
      .addTo(pointLayer)
      .bindPopup("<p class='popup-title'>Home</p><p class='popup-meta'>Origin and return destination</p>");

    const boundsMembers = [homeMarker];

    restaurants.forEach((restaurant) => {{
      const outboundRoute = decodePolyline(restaurant.outboundPolyline);
      const returnRoute = decodePolyline(restaurant.returnPolyline);

      if (outboundRoute) {{
        const route = L.polyline(outboundRoute, {{
          pane: "routePane",
          color: restaurant.color,
          weight: 4,
          opacity: 0.82
        }}).addTo(outboundRouteLayer);
        boundsMembers.push(route);
      }}

      if (returnRoute) {{
        const route = L.polyline(returnRoute, {{
          pane: "returnRoutePane",
          color: "#264653",
          weight: 3,
          opacity: 0.55,
          dashArray: "7 7"
        }}).addTo(returnRouteLayer);
        boundsMembers.push(route);
      }}

      if (!outboundRoute && !returnRoute) {{
        const fallback = L.polyline(
          [[home.lat, home.lng], [restaurant.lat, restaurant.lng]],
          {{
            pane: "routePane",
            color: restaurant.color,
            weight: 2,
            opacity: 0.5,
            dashArray: "4 6"
          }}
        ).addTo(fallbackLineLayer);
        boundsMembers.push(fallback);
      }}

      const marker = L.circleMarker([restaurant.lat, restaurant.lng], {{
        pane: "pointPane",
        radius: 9,
        color: "#1d1a16",
        weight: 1,
        fillColor: restaurant.color,
        fillOpacity: 0.95
      }}).addTo(pointLayer);

      marker.bindPopup(`
        <p class="popup-title">${{restaurant.name}}</p>
        <p class="popup-meta">
          ${{restaurant.address}}<br>
          Outbound: ${{minutesLabel(restaurant.outboundMinutes)}} · ${{restaurant.outboundMiles ?? "?"}} mi<br>
          Return: ${{minutesLabel(restaurant.returnMinutes)}} · ${{restaurant.returnMiles ?? "?"}} mi<br>
          Round trip: ${{minutesLabel(restaurant.roundTripMinutes)}}
        </p>
      `);

      markerByName.set(restaurant.name, marker);
      boundsMembers.push(marker);
    }});

    const baseLayers = {{
      "Street basemap": standardBaseMap,
      "Muted basemap": mutedBaseMap
    }};

    const overlayLayers = {{
      "HOLC redlining polygons": holcLayer,
      "Outbound transit routes": outboundRouteLayer,
      "Return transit routes": returnRouteLayer,
      "Fallback straight lines": fallbackLineLayer,
      "Home + restaurants": pointLayer
    }};

    L.control.layers(baseLayers, overlayLayers, {{
      collapsed: false
    }}).addTo(map);

    const group = L.featureGroup(boundsMembers);
    map.fitBounds(group.getBounds().pad(0.16));

    const list = document.getElementById("restaurantList");
    restaurants
      .slice()
      .sort((a, b) => (a.roundTripMinutes ?? 9999) - (b.roundTripMinutes ?? 9999))
      .forEach((restaurant) => {{
        const item = document.createElement("button");
        item.type = "button";
        item.className = "restaurant";
        item.innerHTML = `
          <strong>${{restaurant.name}}</strong>
          <span>${{minutesLabel(restaurant.roundTripMinutes)}} round trip · out ${{minutesLabel(restaurant.outboundMinutes)}} / back ${{minutesLabel(restaurant.returnMinutes)}}</span>
        `;
        item.addEventListener("click", () => {{
          const marker = markerByName.get(restaurant.name);
          map.setView([restaurant.lat, restaurant.lng], 14);
          marker.openPopup();
        }});
        list.appendChild(item);
      }});
  </script>
</body>
</html>
"""
    OUTPUT_HTML.write_text(html, encoding="utf-8")


def main() -> None:
    df = pd.read_csv(RESULTS_CSV)
    restaurants = build_map_data(df)
    write_html(restaurants)
    print(f"Saved {OUTPUT_HTML}")


if __name__ == "__main__":
    main()
