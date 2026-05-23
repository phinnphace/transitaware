# Transit Time to Dinner

Static Leaflet map for a design-board project comparing transit travel time from
home to ten Madison restaurants, with optional Madison HOLC redlining context.

## Published Map

GitHub Pages should serve `index.html` from the repository root.

The generated HTML embeds the restaurant data, transit route polylines, and
Madison HOLC polygons. It still loads Leaflet and basemap tiles from public CDNs.

## Regenerate

```bash
pixi run python ComputeRouteMatrix.py
pixi run python check-map.py
cp transit_time_map.html index.html
```

`ComputeRouteMatrix.py` calls Google Routes API and uses `MAPS_API_KEY` from
`.env` or `.env.txt`.

## Privacy Note

The published HTML contains the origin coordinate used for the map. Replace
`Homeicordinates.py` with an approximate/public origin before publishing if you
do not want the exact home coordinate online.
