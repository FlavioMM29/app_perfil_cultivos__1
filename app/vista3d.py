"""Vistas 3D con Pydeck (deck.gl): columnas, polígonos extruidos, hexágonos y arcos comerciales.

Se dibujan sin mapa base de terceros (los estilos de CARTO ya exigen clave): el contexto geográfico lo dan
los propios polígonos del Perú / del mundo.  En la app se muestran con `st.pydeck_chart` (deck.gl incluido en
Streamlit); `a_html` queda solo como respaldo, porque ese HTML descarga deck.gl de un CDN dentro de un iframe
y en Streamlit Community Cloud puede quedarse en negro.
"""
import math

import numpy as np
import pandas as pd
import pydeck as pdk
from pydeck.types import String

from common import bonito

BG = "#0a1020"
FONT = "'Source Sans 3','Segoe UI',Arial,sans-serif"
PERU_LONLAT = [-77.1, -12.05]          # Callao / Lima: puerto de salida de las exportaciones
COLORES_HEX = [[42, 15, 92], [122, 31, 120], [201, 60, 75], [245, 138, 31], [248, 209, 74], [255, 251, 208]]

TOOLTIP_STYLE = {"backgroundColor": "rgba(10,20,32,.95)", "color": "#fff", "fontFamily": FONT, "fontSize": "12.5px",
                 "borderRadius": "9px", "padding": "8px 11px", "boxShadow": "0 2px 10px rgba(0,0,0,.5)", "lineHeight": "1.35"}


# ───────────────────────── utilidades ─────────────────────────
def rgb(hexcolor, a=235):
    h = hexcolor.lstrip("#")
    return [int(h[i:i + 2], 16) for i in (0, 2, 4)] + [a]


def vista(bounds, pitch=50, bearing=0, w=1000, h=640):
    """bounds = [[lat_min, lon_min], [lat_max, lon_max]] -> ViewState centrada con zoom aproximado."""
    (la0, lo0), (la1, lo1) = bounds
    lon_span, lat_span = max(lo1 - lo0, 1e-3), max(la1 - la0, 1e-3)
    zx = math.log2((w / 256) * 360 / lon_span)
    zy = math.log2((h / 256) * 360 / (lat_span * 1.25))
    zoom = max(min(zx, zy) - 0.35 - pitch / 160, 1.0)
    return pdk.ViewState(latitude=(la0 + la1) / 2, longitude=(lo0 + lo1) / 2, zoom=zoom, pitch=pitch, bearing=bearing)


def _fc(features):
    return {"type": "FeatureCollection", "features": features}


def base_peru(dep_features):
    """Siluetas de los departamentos como contexto (oscuras, con borde tenue)."""
    fe = [{"type": "Feature", "geometry": f["geometry"], "properties": {}} for f in dep_features if f.get("geometry")]
    return pdk.Layer("GeoJsonLayer", _fc(fe), stroked=True, filled=True, get_fill_color=[19, 29, 47, 255], get_line_color=[74, 94, 130, 255],
                     line_width_min_pixels=1, pickable=False)


def _etiquetas(df, col_texto="label", size=13):
    return pdk.Layer("TextLayer", df, get_position="pos3d", get_text=col_texto, get_size=size, get_color=[255, 255, 255, 255],
                     get_alignment_baseline="'bottom'", get_text_anchor="'middle'", get_pixel_offset=[0, -6],
                     font_family=String("Source Sans 3, Segoe UI, Arial, sans-serif"), font_weight=700, character_set=String("auto"),
                     font_settings={"sdf": True}, outline_width=2, outline_color=[10, 16, 32, 255], billboard=True, pickable=False)


def _tip(html):
    return {"html": html, "style": TOOLTIP_STYLE}


# ───────────────────────── vistas ─────────────────────────
def columnas(feats, esc, cent, nivel, clave_altura, mult_ancho, mult_alto, dep_features, view, top_n=10):
    rows = []
    for f in feats:
        p = f["properties"]
        k, hv = p["k"], p.get(clave_altura)
        if k not in cent[nivel] or hv is None or hv <= 0 or p["v"] is None:
            continue
        la, lo = cent[nivel][k]
        rows.append(dict(lon=lo, lat=la, hv=float(hv), color=rgb(esc.color(p["v"]), 240), n=p["n"], ctx=p["ctx"], prod=p["prod"],
                         valor=p["valor"], rend=p["rend"], prec=p["prec"], var=p["var"], part=p["part"]))
    if not rows:
        return None
    df = pd.DataFrame(rows)
    h0 = {"dep": 260000, "prov": 125000, "dist": 62000}[nivel]
    df["h"] = (df.hv / df.hv.max()) ** 0.75 * h0 * mult_alto
    radio = {"dep": 24000, "prov": 9800, "dist": 3700}[nivel] * mult_ancho
    capa = pdk.Layer("ColumnLayer", df, get_position="[lon, lat]", get_elevation="h", elevation_scale=1, radius=radio,
                     get_fill_color="color", extruded=True, pickable=True, auto_highlight=True, disk_resolution=14, coverage=0.92)
    top = df.nlargest(top_n, "hv").copy()
    top["pos3d"] = top.apply(lambda r: [r.lon, r.lat, r.h], axis=1)
    top["label"] = top.n
    tip = _tip("<b>{n}</b><br/><span style='opacity:.7'>{ctx}</span><br/>Producción: <b>{prod}</b><br/>Valor: {valor}<br/>"
               "Rendimiento: {rend}<br/>Precio chacra: {prec}<br/>Var.: {var} · Part.: {part}")
    return pdk.Deck(layers=[base_peru(dep_features), capa, _etiquetas(top)], initial_view_state=view, tooltip=tip,
                    map_provider=None, map_style=None)


def poligonos(feats, esc, clave_altura, mult_alto, nivel, dep_features, view):
    vals = [f["properties"].get(clave_altura) or 0 for f in feats]
    mx = max(vals) if vals and max(vals) > 0 else 1.0
    h0 = {"dep": 260000, "prov": 125000, "dist": 62000}[nivel]
    out = []
    for f, hv in zip(feats, vals):
        p = f["properties"]
        c = rgb(esc.color(p["v"]), 240) if (p["v"] is not None and hv > 0) else [44, 55, 76, 255]
        h = (hv / mx) ** 0.75 * h0 * mult_alto if hv > 0 else 0.0
        props = {**p, "r": c[0], "g": c[1], "b": c[2], "a": c[3], "h": h}
        top = {k: p[k] for k in ("n", "ctx", "prod", "valor", "rend", "prec", "var", "part")}   # también al nivel raíz para el tooltip
        out.append({"type": "Feature", "geometry": f["geometry"], "properties": props, **top})
    capa = pdk.Layer("GeoJsonLayer", _fc(out), extruded=True, wireframe=False, stroked=True, filled=True, pickable=True, auto_highlight=True,
                     get_fill_color="[properties.r, properties.g, properties.b, properties.a]", get_elevation="properties.h",
                     get_line_color=[255, 255, 255, 70], line_width_min_pixels=0.5, highlight_color=[255, 255, 255, 90])
    tip = _tip("<b>{n}</b><br/><span style='opacity:.7'>{ctx}</span><br/>Producción: <b>{prod}</b><br/>Valor: {valor}<br/>"
               "Rendimiento: {rend}<br/>Precio chacra: {prec}<br/>Var.: {var} · Part.: {part}")
    return pdk.Deck(layers=[base_peru(dep_features), capa], initial_view_state=view, tooltip=tip, map_provider=None, map_style=None)


def hexagonos(pts, radio_m, mult_alto, unidad, dep_features, view):
    """pts: DataFrame con lon, lat, w (peso entero)."""
    if pts is None or pts.empty:
        return None
    capa = pdk.Layer("HexagonLayer", pts, get_position="[lon, lat]", radius=int(radio_m), elevation_range=[0, 170000 * mult_alto],
                     elevation_scale=1, extruded=True, coverage=0.92, pickable=True, auto_highlight=True,
                     get_elevation_weight="w", elevation_aggregation=String("SUM"), get_color_weight="w", color_aggregation=String("SUM"),
                     color_range=COLORES_HEX, upper_percentile=100)
    tip = _tip(f"<b>Concentración productiva</b><br/>Total en la celda: <b>{{elevationValue}}</b> {unidad}<br/>Distritos agrupados: {{count}}")
    return pdk.Deck(layers=[base_peru(dep_features), capa], initial_view_state=view, tooltip=tip, map_provider=None, map_style=None)


def arcos(gp, xy, flujo, world_geo, esc, unidad, view, top_n=12):
    """gp: Serie país -> valor. xy: dict país -> {lat, lon}. Dibuja arcos entre el Perú y cada país."""
    gp = gp[gp > 0].sort_values(ascending=False)
    rows = []
    mx = float(gp.max()) if len(gp) else 1.0
    for pais, v in gp.items():
        if pais not in xy or pais == "PERU":
            continue
        dst = [xy[pais]["lon"], xy[pais]["lat"]]
        src, tgt = (PERU_LONLAT, dst) if flujo == "Exportaciones" else (dst, PERU_LONLAT)
        rows.append(dict(src=src, dst=tgt, punto=dst, pais=bonito(pais), valor=float(v), txt=f"{v:,.1f} {unidad}",
                         w=1.2 + 11 * math.sqrt(v / mx), r=30000 + 260000 * math.sqrt(v / mx),
                         color=rgb(esc.color(v), 235), pos3d=dst + [0], label=bonito(pais)))
    if not rows:
        return None
    df = pd.DataFrame(rows)
    # países coloreados según el valor
    color_por_pais = {p: rgb(esc.color(v), 235) for p, v in gp.items()}
    fe = []
    for f in world_geo["features"]:
        key = f["properties"].get("key")
        orig = next((p for p in gp.index if p in xy and xy[p].get("key") == key), None) if key else None
        c = color_por_pais.get(orig, [29, 40, 62, 255])
        fe.append({"type": "Feature", "geometry": f["geometry"], "properties": {"r": c[0], "g": c[1], "b": c[2], "a": c[3]}})
    mundo = pdk.Layer("GeoJsonLayer", _fc(fe), stroked=True, filled=True, get_fill_color="[properties.r, properties.g, properties.b, properties.a]",
                      get_line_color=[84, 104, 140, 255], line_width_min_pixels=0.5, pickable=False)
    capa_arcos = pdk.Layer("ArcLayer", df, get_source_position="src", get_target_position="dst", get_width="w", width_min_pixels=1.2,
                           get_source_color=[224, 165, 38, 230], get_target_color=[63, 220, 140, 235], great_circle=True, pickable=True,
                           auto_highlight=True)
    puntos = pdk.Layer("ScatterplotLayer", df, get_position="punto", get_radius="r", radius_min_pixels=3, radius_max_pixels=26,
                       get_fill_color=[255, 214, 102, 210], get_line_color=[255, 255, 255, 220], stroked=True, line_width_min_pixels=1, pickable=True)
    top = df.nlargest(top_n, "valor")
    etiquetas = _etiquetas(top, size=12)
    tip = _tip("<b>{pais}</b><br/>{txt}")
    return pdk.Deck(layers=[mundo, capa_arcos, puntos, etiquetas], initial_view_state=view, tooltip=tip, map_provider=None, map_style=None)


def _celda_h3(lat, lon, res):
    import h3
    return h3.latlng_to_cell(lat, lon, res) if hasattr(h3, "latlng_to_cell") else h3.geo_to_h3(lat, lon, res)


def h3_hexagonos(pts, res, mult_alto, unidad, esc_factory, dep_features, view):
    """Agrupa los puntos (lon, lat, w) en celdas H3 (índice jerárquico de Uber) y las extruye según la suma de `w`."""
    if pts is None or pts.empty:
        return None
    df = pts.copy()
    df["hex"] = [_celda_h3(la, lo, int(res)) for la, lo in zip(df.lat, df.lon)]
    g = df.groupby("hex").agg(w=("w", "sum"), n=("w", "size")).reset_index()
    esc = esc_factory(list(g.w))
    g["color"] = [rgb(esc.color(x), 235) for x in g.w]
    g["h"] = (g.w / g.w.max()) ** 0.75 * 170000 * mult_alto
    g["txt"] = [f"{x:,.0f} {unidad}" for x in g.w]
    capa = pdk.Layer("H3HexagonLayer", g, get_hexagon="hex", get_elevation="h", get_fill_color="color", extruded=True, pickable=True,
                     auto_highlight=True, coverage=0.94, elevation_scale=1)
    tip = _tip("<b>Celda H3</b> (resolución " + str(int(res)) + ")<br/>Total: <b>{txt}</b><br/>Distritos en la celda: {n}")
    return pdk.Deck(layers=[base_peru(dep_features), capa], initial_view_state=view, tooltip=tip, map_provider=None, map_style=None), esc


# ───────────────────────── salida HTML ─────────────────────────
def a_html(deck, titulo, subtitulo, leyenda_html=None):
    html = deck.to_html(as_string=True, css_background_color=BG)
    overlay = (f'<div style="position:absolute;top:12px;left:50%;transform:translateX(-50%);z-index:20;pointer-events:none;text-align:center;'
               f'background:rgba(10,18,32,.82);color:#fff;border:1px solid rgba(120,150,200,.28);border-radius:12px;padding:8px 20px;'
               f'font-family:{FONT};box-shadow:0 2px 12px rgba(0,0,0,.5);backdrop-filter:blur(4px)">'
               f'<div style="font-weight:700;font-size:15px">{titulo}</div><div style="font-size:11.5px;opacity:.72">{subtitulo}</div></div>'
               f'<div style="position:absolute;bottom:12px;right:14px;z-index:20;pointer-events:none;color:rgba(255,255,255,.55);font:11px {FONT}">'
               f'Pydeck · deck.gl · clic y arrastra: mover · clic derecho o Ctrl+arrastrar: girar/inclinar · rueda: zoom</div>')
    if leyenda_html:
        overlay += f'<div style="position:absolute;bottom:34px;left:12px;z-index:20">{leyenda_html}</div>'
    return html.replace("</body>", overlay + "</body>", 1)
