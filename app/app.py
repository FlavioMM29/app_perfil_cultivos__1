"""
Perfil productivo y competitivo de los principales cultivos del Perú
Streamlit + Folium + Plotly  ·  Fuentes: SISAGRI, SISAP, SISCOMEX, VBP (MIDAGRI)
"""
import contextlib, io, json, math, sys
from pathlib import Path

import folium
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st
import streamlit.components.v1 as components
from plotly.subplots import make_subplots
from streamlit_folium import st_folium

BASE = Path(__file__).parent
sys.path.insert(0, str(BASE))
from common import norm, bonito  # noqa: E402
import mapas  # noqa: E402
import vista3d  # noqa: E402

st.set_page_config(page_title="Perfil productivo de cultivos · Perú", page_icon="🌾",
                   layout="wide", initial_sidebar_state="expanded")

# ───────────────────────────── Estilo ─────────────────────────────
VERDE, VERDE2, HOJA, ORO, TERRA, GRIS = "#0E3B2E", "#1F6F4A", "#3FA66B", "#E0A526", "#B5523B", "#6B7A72"
CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Fraunces:opsz,wght@9..144,600;9..144,700&family=Source+Sans+3:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stSelectbox, .stRadio {{ font-family: 'Source Sans 3', sans-serif; }}
.block-container {{ padding-top: 1.2rem; max-width: 1500px; }}
.hero {{ background: linear-gradient(105deg,{VERDE} 0%,{VERDE2} 62%,#2a8a57 100%); border-radius: 16px;
        padding: 22px 28px 18px; color: #fff; position: relative; overflow: hidden; margin-bottom: 14px; }}
.hero:after {{ content:""; position:absolute; left:0; right:0; bottom:0; height:6px;
        background: linear-gradient(90deg,{ORO} 0 33%, {TERRA} 33% 66%, {HOJA} 66% 100%); }}
.hero h1 {{ font-family:'Fraunces',serif; font-weight:700; font-size:1.75rem; margin:0 0 4px; letter-spacing:-.01em; color:#fff; }}
.hero p {{ margin:0; opacity:.88; font-size:.98rem; }}
.hero .pill {{ display:inline-block; background:rgba(255,255,255,.16); border-radius:99px; padding:2px 12px;
        margin:8px 6px 0 0; font-size:.84rem; font-weight:600; }}
.kpi {{ background:#fff; border:1px solid #e3e9e4; border-radius:14px; padding:14px 16px 12px; height:100%;
        box-shadow:0 1px 2px rgba(14,59,46,.05); border-top:4px solid {HOJA}; }}
.kpi.oro {{ border-top-color:{ORO}; }} .kpi.terra {{ border-top-color:{TERRA}; }} .kpi.verde {{ border-top-color:{VERDE2}; }}
.kpi .lb {{ font-size:.82rem; color:{GRIS}; font-weight:600; }}
.kpi .vl {{ font-family:'Fraunces',serif; font-size:1.65rem; color:{VERDE}; font-weight:700; line-height:1.15; margin-top:2px; }}
.kpi .vl small {{ font-size:.8rem; color:{GRIS}; font-family:'Source Sans 3'; font-weight:600; }}
.kpi .dl {{ font-size:.82rem; margin-top:4px; font-weight:600; }}
.up {{ color:#1b8a4b; }} .down {{ color:#c0392b; }} .nd {{ color:#9aa5a0; font-weight:500; }}
.sec {{ font-family:'Fraunces',serif; color:{VERDE}; font-size:1.15rem; margin:6px 0 2px; font-weight:700; }}
.note {{ font-size:.8rem; color:{GRIS}; }}
.comp {{ background:#fff; border:1px solid #e3e9e4; border-left:6px solid #9aa5a0; border-radius:12px; padding:12px 14px; height:100%; }}
.comp.verde {{ border-left-color:#3fa66b; }} .comp.amarillo {{ border-left-color:#f2b134; }} .comp.rojo {{ border-left-color:#d64541; }}
.comp .t {{ font-size:.82rem; color:{GRIS}; font-weight:600; }} .comp .v {{ font-family:'Fraunces',serif; font-size:1.45rem; color:{VERDE}; font-weight:700; }}
.comp .i {{ font-size:.8rem; color:#4d5c54; margin-top:3px; line-height:1.3; }}
.insight {{ background:#f3f8f4; border-left:4px solid {HOJA}; border-radius:8px; padding:10px 14px; font-size:.95rem; color:#26372f; }}
div[data-testid="stSidebar"] {{ background:#f4f7f4; border-right:1px solid #e0e8e2; }}
button[data-baseweb="tab"] {{ font-weight:600; }}
iframe {{ border-radius:14px; }}
.deck3d {{ background:linear-gradient(100deg,#0a1020 0%,#13223c 100%); color:#fff; border:1px solid rgba(120,150,200,.25);
        border-radius:14px; padding:9px 18px 8px; text-align:center; }}
.deck3d .t {{ font-weight:700; font-size:.95rem; }}
.deck3d .s {{ font-size:.76rem; opacity:.72; }}
.deck3d-lg {{ margin-top:6px; }}
</style>
"""
st.markdown(CSS, unsafe_allow_html=True)

MESES_ABR = ["Ene", "Feb", "Mar", "Abr", "May", "Jun", "Jul", "Ago", "Sep", "Oct", "Nov", "Dic"]
MESES_NOM = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]
PRETTY = {"CAFE": "Café", "ARANDANO": "Arándano", "ESPARRAGO": "Espárrago", "MAIZ": "Maíz", "LIMON": "Limón", "PLATANO": "Plátano",
          "MANI": "Maní", "AJI": "Ají", "AZUCAR": "Azúcar", "LUCUMA": "Lúcuma", "BROCOLI": "Brócoli", "MARACUYA": "Maracuyá",
          "MELOCOTON": "Melocotón", "OREGANO": "Orégano", "GUANABANA": "Guanábana", "BETARRAGA": "Betarraga", "PIÑA": "Piña",
          "ARANDANO)": "Arándano)", "MARAÑON": "Marañón", "TE": "Té", "ALGODON": "Algodón", "CAÑIHUA": "Cañihua", "COL": "Col",
          "AJONJOLI": "Ajonjolí", "ROCOTO": "Rocoto", "CAMU-CAMU": "Camu-camu", "ACHIOTE": "Achiote", "PIMIENTO": "Pimiento"}
PALETA_VERDE = ["#f7fcb9", "#c7e9b4", "#7fcdbb", "#41b6c4", "#2c7fb8", "#253494"]   # amarillo→azul: legible también con daltonismo
PALETA_ORO = ["#fff8e6", "#fde7a8", "#f6c85f", "#e0a526", "#b5702c", "#7a3b1d"]


def pretty(s: str) -> str:
    return " ".join(PRETTY.get(w, w.capitalize()) for w in str(s).split(" ")).replace("De Azucar", "de Azúcar").replace(" De ", " de ")


def fmt(x, d=0, suf=""):
    if x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x))):
        return "N/D"
    return f"{x:,.{d}f}{suf}"


def fmt_big(x, unidad=""):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "N/D"
    a = abs(x)
    if a >= 1e9: return f"{x/1e9:,.2f} mil M{unidad}"
    if a >= 1e6: return f"{x/1e6:,.2f} M{unidad}"
    if a >= 1e3: return f"{x/1e3:,.1f} mil{unidad}"
    return f"{x:,.1f}{unidad}"


def md2html(t):
    """Convierte **negrita** y *cursiva* a HTML (dentro de un <div> HTML, st.markdown no interpreta Markdown)."""
    import re as _re
    t = _re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", t)
    return _re.sub(r"(?<!\*)\*(?!\*)(.+?)\*", r"<i>\1</i>", t)


def pc(fig, **kw):
    try:
        st.plotly_chart(fig, width="stretch", **kw)
    except TypeError:
        st.plotly_chart(fig, use_container_width=True, **kw)


def mostrar_mapa(m, height, key, clic=False):
    """Muestra un mapa folium. Con clic=True devuelve el último territorio pulsado. Si streamlit-folium falla, usa HTML puro."""
    import streamlit.components.v1 as components
    if not st.session_state.get("modo_compat", False):
        try:
            objs = ["last_active_drawing"] if clic else []
            try:
                return st_folium(m, height=height, use_container_width=True, returned_objects=objs, key=key)
            except TypeError:
                return st_folium(m, height=height, returned_objects=objs, key=key)
        except Exception as e:  # noqa: BLE001
            st.warning(f"El componente de mapas falló ({type(e).__name__}); se usa el modo compatible.")
    components.html(m.get_root().render(), height=height + 10, scrolling=False)
    return None


def deck3d(deck, titulo, sub, leyenda=None, height=660):
    """Muestra un Deck de Pydeck con el componente nativo de Streamlit.

    No se usa `deck.to_html()` + `components.html`: ese HTML carga deck.gl desde un CDN dentro de
    un iframe y en Streamlit Community Cloud la carga puede fallar, dejando el recuadro negro.
    El componente nativo trae deck.gl incluido y se dibuja sin depender de internet.
    La opción «Vistas 3D como HTML» (Ajustes avanzados) permite volver al HTML si hiciera falta.
    """
    if st.session_state.get("deck3d_html", False):
        components.html(vista3d.a_html(deck, titulo, sub, leyenda), height=height + 20, scrolling=False)
        return
    st.markdown(f'<div class="deck3d"><div class="t">{titulo}</div><div class="s">{sub}</div></div>', unsafe_allow_html=True)
    try:
        try:
            st.pydeck_chart(deck, width="stretch", height=height)
        except TypeError:                                   # Streamlit antiguo sin width=
            st.pydeck_chart(deck, use_container_width=True, height=height)
    except Exception as e:                                  # noqa: BLE001
        st.warning(f"El visor 3D nativo falló ({type(e).__name__}); se usa el HTML de Pydeck (necesita internet).")
        components.html(vista3d.a_html(deck, titulo, sub, leyenda), height=height + 20, scrolling=False)
    if leyenda:
        st.markdown(f'<div class="deck3d-lg">{leyenda}</div>', unsafe_allow_html=True)


def tabla(df, **kw):
    try:
        st.dataframe(df, width="stretch", **kw)
    except TypeError:
        st.dataframe(df, use_container_width=True, **kw)


def style(fig, h=340, legend=True):
    fig.update_layout(height=h, margin=dict(l=8, r=8, t=36, b=8), template="plotly_white",
                      font=dict(family="Source Sans 3, sans-serif", size=13, color="#26372f"),
                      paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)", showlegend=legend,
                      legend=dict(orientation="h", yanchor="bottom", y=1.0, x=0, bgcolor="rgba(0,0,0,0)"),
                      hoverlabel=dict(font_family="Source Sans 3"))
    fig.update_xaxes(showgrid=False, linecolor="#d5ddd7")
    fig.update_yaxes(gridcolor="#eaf0ec", zeroline=False)
    return fig


def titulo_graf(txt):
    st.markdown(f'<div class="sec">{txt}</div>', unsafe_allow_html=True)


# ───────────────────────────── Carga de datos (carpeta datos/) ─────────────────────────────
import datos as DAT  # noqa: E402

if not DAT.existe():
    st.error("Todavía no hay datos cargados.")
    st.markdown("1. Copia los Excel (**SISAGRI, SISAGRI_OTROS_CULTIVOS, SISAP, SISCOMEX, DATA_VBP**) en la carpeta `entrada/`.\n"
                "2. Ejecuta en una terminal: `python actualizar.py --reconstruir`\n3. Vuelve a abrir la app.")
    st.stop()
MANIFIESTO = DAT.leer_manifiesto()
VERSION = MANIFIESTO.get("version", "0")          # al actualizar los datos cambia la versión y se limpia la memoria (caché)


@st.cache_data(show_spinner=False)
def _catalogo(version):
    c = DAT.leer_catalogo()
    c["etiqueta"] = c.cultivo.map(pretty)
    return c


@st.cache_data(show_spinner=False)
def _ubigeo(version):
    return DAT.leer_ubigeo()


@st.cache_data(show_spinner="Cargando cultivo…")
def _cultivo(cultivo, nivel, version):
    return DAT.leer_cultivo(cultivo, nivel)


@st.cache_data(show_spinner=False)
def _tabla(nombre, version):
    return DAT.leer_tabla(nombre)


def cargar_catalogo(): return _catalogo(VERSION)
def cargar_ub(): return _ubigeo(VERSION)
def cargar_cultivo(cultivo, nivel): return _cultivo(cultivo, nivel, VERSION)
def cargar_vbp(): return _tabla("vbp", VERSION)
def cargar_sisap(): return _tabla("sisap", VERSION)
def cargar_comercio(): return _tabla("comercio", VERSION)


@st.cache_resource(show_spinner=False)
def cargar_geo(nombre):
    with open(BASE / f"geo/{nombre}.geojson", encoding="utf-8") as f:
        return json.load(f)


@st.cache_resource(show_spinner=False)
def cargar_paises_xy():
    with open(BASE / "geo/paises_xy.json", encoding="utf-8") as f:
        return json.load(f)


CAT = cargar_catalogo()

# ───────────────────────────── Filtros globales (barra lateral) ─────────────────────────────
METRICAS = ["Producción (t)", "Valor de la producción (millones S/)", "Rendimiento (t/ha)", "Precio chacra (S/kg)", "Variación % vs año anterior", "Cosecha (ha)"]
METRICAS_CORTAS = {"Producción (t)": "Producción", "Valor de la producción (millones S/)": "Valor", "Rendimiento (t/ha)": "Rendimiento",
                   "Precio chacra (S/kg)": "Precio", "Variación % vs año anterior": "Variación", "Cosecha (ha)": "Cosecha"}
metrica = st.session_state.get("metrica") or "Producción (t)"
nivel_map = st.session_state.get("nivel_map", "Automático")


def _pop(*ks):
    for k in ks:
        st.session_state.pop(k, None)


def _cambio_cultivo(): _pop("f_dep", "f_prov", "f_dist")
def _cambio_anio(): _pop("f_mes")             # al cambiar de año, el corte vuelve al último mes disponible de ese año
def _cambio_dep(): _pop("f_prov", "f_dist")
def _cambio_prov(): _pop("f_dist")
def _restablecer(): _pop("f_cultivo", "f_anio", "f_nac", "f_mes", "f_dep", "f_prov", "f_dist", "metrica", "nivel_map", "vista_terr")


def _ir(cultivo_, dep_="Todos"):
    """Ejemplos rápidos: cambia cultivo y ubicación de una vez."""
    _pop("f_anio", "f_nac", "f_mes", "f_prov", "f_dist")
    st.session_state["f_cultivo"], st.session_state["f_dep"] = cultivo_, dep_


_pend = st.session_state.pop("_ir_a", None)          # selección pedida con un clic en el mapa
if _pend:
    for _k, _v in _pend.items():
        st.session_state[_k] = _v

_fx = lambda x: x if x == "Todos" else bonito(x)  # noqa: E731

with st.sidebar:
    st.markdown("### 🌾 Filtros")
    lista = CAT.cultivo.tolist()
    if st.session_state.get("f_cultivo") not in lista:
        st.session_state["f_cultivo"] = "CACAO" if "CACAO" in lista else lista[0]
    cultivo = st.selectbox("Cultivo", lista, key="f_cultivo", on_change=_cambio_cultivo, format_func=lambda c: f"{mapas.icono(c)} {pretty(c)}",
                           help=f"Ordenados por valor bruto de producción {MANIFIESTO.get('ref_anio_vbp', '')}. Escribe para buscar.")
    info = CAT[CAT.cultivo == cultivo].iloc[0]
    DF = cargar_cultivo(cultivo, info.nivel)
    es_dist = info.nivel == "distrito"

    anios = sorted(int(y) for y in DF.ANIO.unique())
    if st.session_state.get("f_anio") not in anios:
        st.session_state["f_anio"] = anios[-1]
    anio = st.selectbox("Año", anios[::-1], key="f_anio", on_change=_cambio_anio, help="Año de análisis (por defecto, el más reciente).")
    if st.session_state.get("f_nac") not in (1, 2, 3, 5):
        st.session_state["f_nac"] = 1
    n_ac = st.segmented_control("Años a acumular", [1, 2, 3, 5], key="f_nac", format_func=lambda n: "Solo este año" if n == 1 else f"{n} años",
                                help="Con más de un año se suman los años que terminan en el elegido y se comparan con el bloque anterior de igual duración.") or 1
    anios_sel = [y for y in range(anio - n_ac + 1, anio + 1) if y in anios] or [anio]
    meses_disp = sorted(int(m) for m in DF[DF.ANIO == anio].MES.unique())
    if st.session_state.get("f_mes") not in meses_disp:
        st.session_state["f_mes"] = meses_disp[-1]
    corte = st.selectbox("Hasta el mes", meses_disp, key="f_mes", format_func=lambda m: MESES_NOM[m - 1].capitalize(),
                         help="Corte acumulado: de enero hasta este mes, en cada año. Si eliges varios años, el corte se aplica a todos para comparar períodos equivalentes.")
    if meses_disp[-1] < 12:
        st.caption(f"ℹ️ {anio} tiene datos hasta **{MESES_NOM[meses_disp[-1] - 1]}**. Elige un año anterior para ver el año completo (enero–diciembre).")

    st.markdown("**📍 Ubicación**")
    deps = ["Todos"] + sorted(DF.DEPARTAMENTO.dropna().unique())
    if st.session_state.get("f_dep") not in deps:
        st.session_state["f_dep"] = "Todos"
    dep = st.selectbox("Departamento", deps, key="f_dep", on_change=_cambio_dep, format_func=_fx)
    prov = dist = "Todos"
    if es_dist:
        d1 = DF if dep == "Todos" else DF[DF.DEPARTAMENTO == dep]
        provs = ["Todos"] + sorted(d1.PROVINCIA.dropna().unique())
        if st.session_state.get("f_prov") not in provs:
            st.session_state["f_prov"] = "Todos"
        prov = st.selectbox("Provincia", provs, key="f_prov", on_change=_cambio_prov, disabled=dep == "Todos", format_func=_fx)
        if dep != "Todos" and prov != "Todos":
            dists = ["Todos"] + sorted(d1[d1.PROVINCIA == prov].DISTRITO.dropna().unique())
            if st.session_state.get("f_dist") not in dists:
                st.session_state["f_dist"] = "Todos"
            dist = st.selectbox("Distrito", dists, key="f_dist", format_func=_fx)
        else:
            st.session_state["f_dist"] = "Todos"
            st.selectbox("Distrito", ["Todos"], disabled=True, key="f_dist_off")
    else:
        st.caption("ℹ️ Este cultivo solo tiene detalle **departamental** en la fuente.")

    st.button("↺ Restablecer filtros", on_click=_restablecer, use_container_width=True)
    with st.expander("⚙️ Ajustes avanzados"):
        nivel_map = st.selectbox("Nivel del mapa", ["Automático", "Departamento", "Provincia", "Distrito"], key="nivel_map", disabled=not es_dist,
                                 help="«Automático» baja de nivel según la ubicación elegida.")
        st.checkbox("Modo compatible de mapas", key="modo_compat", help="Actívalo solo si no ves los mapas: los dibuja como HTML puro.")
        st.checkbox("Vistas 3D como HTML", key="deck3d_html",
                    help="Actívalo solo si el visor 3D nativo no se ve: dibuja las vistas 3D con el HTML de Pydeck (requiere internet).")
    _hasta = MANIFIESTO.get("fuentes", {}).get("sisagri", {}).get("hasta", "—")
    st.caption(f"Datos de producción hasta **{_hasta}** · actualizado {MANIFIESTO.get('actualizado', '—')}")

# ───────────────────────────── Cálculos base ─────────────────────────────
ult_anio = int(DF.ANIO.max())
ult_mes = int(DF[DF.ANIO == ult_anio].MES.max())


def txt_anios(ys):
    ys = sorted(ys)
    return str(ys[0]) if len(ys) == 1 else (f"{ys[0]}–{ys[-1]}" if ys[-1] - ys[0] + 1 == len(ys) else ", ".join(map(str, ys)))


anios_txt = txt_anios(anios_sel)
span = anio - anios_sel[0] + 1
prev_anios = [y - span for y in anios_sel]                # bloque anterior equivalente
prev_txt = txt_anios(prev_anios)
prev = anio - 1                                            # para gráficos año contra año
prev_ok = min(prev_anios) >= 2016                          # 2015 inicia en febrero -> no comparable en acumulados desde enero
anios_comp = [y for y in anios_sel if not (y == ult_anio and ult_mes < 12)]   # cosecha/rendimiento solo con años cerrados
anio_incompleto = len(anios_comp) == 0


def filtrar_geo(df):
    if dep != "Todos": df = df[df.DEPARTAMENTO == dep]
    if prov != "Todos": df = df[df.PROVINCIA == prov]
    if dist != "Todos": df = df[df.DISTRITO == dist]
    return df


DG = filtrar_geo(DF)  # cultivo en la geografía elegida (todas las fechas)
nac = DF              # cultivo nacional


def resumen(d, dc=None):
    """dc = subconjunto de años cerrados, usado para cosecha y rendimiento."""
    dc = d if dc is None else dc
    prod, sie = d.PRODUCCION.sum(), d.SIEMBRA.sum()
    pxp, prp = d.PXP.sum(), d.PRODP.sum()
    cos = dc.COSECHA.sum()
    return dict(prod=float(prod), cos=float(cos), sie=float(sie), precio=(pxp / prp if prp > 0 else np.nan),
                rend=(dc.PRODUCCION.sum() / cos if cos > 0 else np.nan))


def per(d, ys):
    ys = [int(ys)] if np.isscalar(ys) else [int(y) for y in ys]
    return d[d.ANIO.isin(ys) & (d.MES <= corte)]


cur = resumen(per(DG, anios_sel), per(DG, anios_comp))
ant = resumen(per(DG, prev_anios), per(DG, [y - span for y in anios_comp])) if prev_ok else None
cur_nac = resumen(per(nac, anios_sel))


def delta(a, b):
    if b is None or b is np.nan or (isinstance(b, float) and (math.isnan(b) or b == 0)) or a is None or (isinstance(a, float) and math.isnan(a)):
        return None
    return (a / b - 1) * 100


def chip(dv, pts=False):
    if dv is None: return '<span class="nd">vs año anterior: N/D</span>'
    cls, ar = ("up", "▲") if dv >= 0 else ("down", "▼")
    return f'<span class="{cls}">{ar} {abs(dv):,.1f}% <span class="nd">vs {prev_txt}</span></span>'


def kpi(col, label, value, unit="", sub="", cls="", tip=""):
    _t = f' title="{tip}"' if tip else ""
    _i = ' <span class="nd">ⓘ</span>' if tip else ""
    col.markdown(f'<div class="kpi {cls}"{_t}><div class="lb">{label}{_i}</div><div class="vl">{value} <small>{unit}</small></div>'
                 f'<div class="dl">{sub}</div></div>', unsafe_allow_html=True)


# verde actual (superficie instalada) al mes de corte
def verde(d, y):
    m = d[(d.ANIO == y) & (d.MES <= corte)]
    if m.empty: return np.nan
    mm = m.MES.max()
    return float(m[m.MES == mm].VERDE_ACTUAL.sum())


# ───────────────────────────── Encabezado y KPIs (funciones; cada página decide si los muestra) ─────────────────────────────
geo_txt = " · ".join([x for x in [bonito(dep) if dep != "Todos" else "Perú", bonito(prov) if prov != "Todos" else None, bonito(dist) if dist != "Todos" else None] if x])
dv_prod = delta(cur["prod"], ant["prod"] if ant else None)
part = cur["prod"] / cur_nac["prod"] * 100 if cur_nac["prod"] > 0 else np.nan


def encabezado():
    st.markdown(f"""
<div class="hero">
  <h1>{mapas.icono(cultivo)} {pretty(cultivo)}</h1>
  <p>Perfil productivo y competitivo del sector agrario peruano</p>
  <span class="pill">📅 Enero – {MESES_NOM[corte-1].capitalize()} · {anios_txt}</span>
  <span class="pill">📍 {geo_txt}</span>
  <span class="pill">🌱 {'Permanente' if info.permanente else 'Transitorio'}</span>
  <span class="pill">🗂️ Detalle {info.nivel}</span>
</div>""", unsafe_allow_html=True)
    if ult_anio == anio and meses_disp[-1] < 12:
        st.caption(f"Datos de este cultivo disponibles hasta **{MESES_NOM[ult_mes-1]} de {ult_anio}**.")


def bloque_kpis():
    c1, c2, c3, c4 = st.columns(4)
    kpi(c1, "Producción acumulada", fmt(cur["prod"], 0), "t", chip(dv_prod), tip="Toneladas producidas entre enero y el mes elegido, sumando los años seleccionados.")
    if anio_incompleto:
        kpi(c2, "Cosecha*", "N/D", "ha", '<span class="nd">* se consolida al final del año</span>', "oro", tip="Superficie cosechada. En el año en curso aún no está consolidada.")
        kpi(c3, "Rendimiento*", "N/D", "t/ha", '<span class="nd">* se consolida al final del año</span>', "oro", tip="Toneladas por hectárea cosechada.")
    else:
        nota_c = "" if len(anios_comp) == len(anios_sel) else f' <span class="nd">(solo años cerrados: {txt_anios(anios_comp)})</span>'
        kpi(c2, "Superficie cosechada", fmt(cur["cos"], 0), "ha", chip(delta(cur["cos"], ant["cos"] if ant else None)) + nota_c, "oro", tip="Hectáreas efectivamente cosechadas en el período.")
        kpi(c3, "Rendimiento", fmt(cur["rend"], 2), "t/ha", chip(delta(cur["rend"], ant["rend"] if ant else None)) + nota_c, "oro", tip="Producción ÷ superficie cosechada: mide la eficiencia del cultivo.")
    kpi(c4, "Precio en chacra", fmt(cur["precio"], 2), "S/ por kg", chip(delta(cur["precio"], ant["precio"] if ant else None)), "terra", tip="Promedio ponderado por producción de lo que recibe el agricultor en su campo.")
    c5, c6, c7, c8 = st.columns(4)
    v_cur, v_prev = verde(DG, anio), verde(DG, anio - span) if prev_ok else np.nan
    kpi(c5, "Superficie instalada (verde)", fmt(v_cur, 0), "ha", chip(delta(v_cur, v_prev)), "verde", tip="Hectáreas con el cultivo en pie al último mes del período (es un stock, no se suma entre meses).")
    kpi(c6, "Siembras del período", fmt(cur["sie"], 0), "ha", chip(delta(cur["sie"], ant["sie"] if ant else None)), "verde", tip="Hectáreas sembradas en el período.")
    if es_dist:
        nd = per(DG, anios_sel).groupby("UBIGEO").PRODUCCION.sum()
        kpi(c7, "Distritos productores", fmt(int((nd > 0).sum()), 0), "distritos", f'<span class="nd">de {nd.shape[0]:,} con registro</span>', "verde", tip="Distritos con producción mayor a cero en el período.")
    else:
        kpi(c7, "Departamentos productores", fmt(int((per(DG, anios_sel).groupby("DEPARTAMENTO").PRODUCCION.sum() > 0).sum()), 0), "dptos.", "", "verde")
    kpi(c8, "Participación nacional", fmt(part, 1), "%", f'<span class="nd">del total nacional de {pretty(cultivo)}</span>', "verde", tip="Parte de la producción nacional del cultivo que corresponde a la ubicación elegida.")


# ───────────────────────────── Funciones de mapa ─────────────────────────────
PAL_REND = ["#d7191c", "#fdae61", "#f2e98f", "#a6d96a", "#1a9641"]


@st.cache_resource(show_spinner=False)
def cargar_cent():
    with open(BASE / "geo/centroides.json", encoding="utf-8") as f:
        return json.load(f)


@st.cache_resource(show_spinner=False)
def nombres_dist():
    ub = cargar_ub()
    return {r.UBIGEO: (r.DISTRITO, r.PROVINCIA, r.DEPARTAMENTO) for r in ub.itertuples()}


@st.cache_data(show_spinner="Cargando todos los cultivos del año…")
def _todos(anios_t, version):
    c = DAT.leer_catalogo()
    return DAT.leer_todos(anios_t, excluir=c[c.nivel == "departamento"].cultivo)


def todos_anio(anios_t):
    """Producción/valor por distrito y cultivo (todos los cultivos con detalle distrital) para los años dados."""
    return _todos(tuple(anios_t), VERSION)


def codigos_area():
    dep_code = None
    if dep != "Todos":
        dep_code = next((f["properties"]["FIRST_IDDP"] for f in cargar_geo("dep")["features"] if f["properties"]["NOMBDEP"] == dep), None)
    prov_code = dist_sel = None
    if es_dist and prov != "Todos":
        sub = DF[(DF.DEPARTAMENTO == dep) & (DF.PROVINCIA == prov)]
        prov_code = sub.UBIGEO.iloc[0][:4] if len(sub) else None
    if dist != "Todos":
        sub = DF[(DF.DEPARTAMENTO == dep) & (DF.PROVINCIA == prov) & (DF.DISTRITO == dist)]
        dist_sel = sub.UBIGEO.iloc[0] if len(sub) else None
    return dep_code, prov_code, dist_sel


def tabla_territorio(nivel):
    """Agrega por territorio el período actual y el anterior."""
    d_cur, d_ant = per(DG, anios_sel).copy(), (per(DG, prev_anios).copy() if prev_ok else DG.iloc[0:0].copy())
    d_comp = per(DG, anios_comp).copy() if anios_comp else DG.iloc[0:0].copy()
    keyf = {"dep": lambda d: d.DEPARTAMENTO, "prov": lambda d: d.UBIGEO.str[:4], "dist": lambda d: d.UBIGEO}[nivel] if (es_dist or nivel == "dep") else (lambda d: d.DEPARTAMENTO)
    out = []
    for d in (d_cur, d_ant):
        d["K"] = keyf(d) if len(d) else []
        g = d.groupby("K").agg(PRODUCCION=("PRODUCCION", "sum"), COSECHA=("COSECHA", "sum"), PXP=("PXP", "sum"),
                               PRODP=("PRODP", "sum"), SIEMBRA=("SIEMBRA", "sum"))
        out.append(g)
    g, ga = out
    d_comp["K"] = keyf(d_comp) if len(d_comp) else []
    gc = d_comp.groupby("K").agg(PC=("PRODUCCION", "sum"), CC=("COSECHA", "sum"))
    g["COSECHA"] = gc.CC.reindex(g.index)
    g["rend"] = np.where(g.COSECHA > 0, gc.PC.reindex(g.index) / g.COSECHA, np.nan)
    g["precio"] = np.where(g.PRODP > 0, g.PXP / g.PRODP, np.nan)
    g["valor"] = g.PXP / 1000.0     # miles de S/ -> millones de S/
    g["var"] = np.nan
    if len(ga):
        j = g.join(ga[["PRODUCCION"]].rename(columns={"PRODUCCION": "prod_ant"}), how="left")
        g["var"] = np.where(j.prod_ant > 0, (j.PRODUCCION / j.prod_ant - 1) * 100, np.nan)
    if anio_incompleto:
        g["COSECHA"], g["rend"] = np.nan, np.nan
    g["part"] = g.PRODUCCION / max(g.PRODUCCION.sum(), 1e-9) * 100
    return g.reset_index()


def nivel_efectivo():
    if not es_dist: return "dep"
    if nivel_map != "Automático":
        return {"Departamento": "dep", "Provincia": "prov", "Distrito": "dist"}[nivel_map]
    if prov != "Todos" or dist != "Todos": return "dist"
    return "prov" if dep != "Todos" else "dep"


MET_COL = {"Producción (t)": "PRODUCCION", "Valor de la producción (millones S/)": "valor", "Rendimiento (t/ha)": "rend",
           "Precio chacra (S/kg)": "precio", "Variación % vs año anterior": "var", "Cosecha (ha)": "COSECHA"}
MET_FMT = {"PRODUCCION": lambda v: f"{v:,.0f}", "valor": lambda v: f"{v:,.1f}", "rend": lambda v: f"{v:,.1f}",
           "precio": lambda v: f"{v:,.2f}", "var": lambda v: f"{v:+,.0f}%", "COSECHA": lambda v: f"{v:,.0f}"}


def preparar_capa(nivel, g, esc_ext=None):
    """Une la tabla agregada con los polígonos y calcula la escala de color (la usan los mapas 2D y 3D)."""
    geo = cargar_geo({"dep": "dep", "prov": "prov", "dist": "dist"}[nivel])
    cent = cargar_cent()
    prop_key = {"dep": "NOMBDEP", "prov": "FIRST_IDPR", "dist": "IDDIST"}[nivel]
    ub = cargar_ub()
    nombres = {}
    if nivel == "prov":
        nombres = ub.assign(k=ub.UBIGEO.str[:4]).drop_duplicates("k").set_index("k")[["PROVINCIA", "DEPARTAMENTO"]].to_dict("index")
    if nivel == "dist":
        nombres = ub.set_index("UBIGEO")[["DISTRITO", "PROVINCIA", "DEPARTAMENTO"]].to_dict("index")
    mcol = MET_COL[metrica]
    gi = g.set_index("K")
    dep_code, prov_code, dist_sel = codigos_area()

    feats = []
    for f in geo["features"]:
        p = f["properties"]
        if not f.get("geometry"): continue
        if nivel == "prov":
            if dep_code and p["FIRST_IDPR"][:2] != dep_code: continue
        elif nivel == "dist":
            if dep_code and p["IDDPTO"] != dep_code: continue
            if prov_code and p["IDPROV"] != prov_code: continue
        k = p[prop_key]
        row = gi.loc[k] if k in gi.index else None
        nm = k if nivel == "dep" else (nombres.get(k, {}).get("PROVINCIA") if nivel == "prov" else nombres.get(k, {}).get("DISTRITO")) or p.get("NOMBDIST", p.get("NOMBPROV", k))
        ctx = "" if nivel == "dep" else (nombres.get(k, {}).get("DEPARTAMENTO", p.get("NOMBDEP", p.get("FIRST_NOMB", ""))))
        v = None if row is None else row[mcol]
        v = None if (v is None or (isinstance(v, float) and np.isnan(v))) else float(v)
        sel = (nivel == "dep" and dep != "Todos" and k == dep) or (nivel == "dist" and dist_sel == k) or (nivel == "prov" and prov_code == k)
        pr = 0.0 if row is None or np.isnan(row["PRODUCCION"]) else float(row["PRODUCCION"])
        feats.append({"type": "Feature", "geometry": f["geometry"], "properties": {
            "k": k, "n": bonito(nm), "ctx": bonito(ctx), "v": v, "sel": sel, "pr": pr,
            "vn": 0.0 if row is None or np.isnan(row["valor"]) else float(row["valor"]),
            "prod": fmt(None if row is None else row["PRODUCCION"], 1, " t"),
            "valor": fmt(None if row is None else row["valor"], 2, " M S/"),
            "rend": fmt(None if row is None else row["rend"], 2, " t/ha"),
            "prec": fmt(None if row is None else row["precio"], 2, " S/kg"),
            "var": fmt(None if row is None else row["var"], 1, "%"),
            "part": fmt(None if row is None else row["part"], 1, "%")}})
    vals = [x["properties"]["v"] for x in feats]
    if mcol == "var":
        arr = np.abs([x for x in vals if x is not None]) if any(x is not None for x in vals) else np.array([10.0])
        esc = mapas.EscalaDiv(float(min(max(np.percentile(arr, 90), 5), 100)))
    else:
        esc = mapas.Escala(vals, PAL_REND if mcol in ("rend", "precio") else PALETA_VERDE)
    if esc_ext is not None:
        esc = esc_ext
    return dict(geo=geo, cent=cent, feats=feats, esc=esc, mcol=mcol, dep_code=dep_code)


def mapa_peru(nivel, g, etiq=True, circ=False, esc_ext=None):
    cap = preparar_capa(nivel, g, esc_ext)
    geo, cent, feats, esc, mcol, dep_code = (cap[k] for k in ("geo", "cent", "feats", "esc", "mcol", "dep_code"))
    nivel_txt = {"dep": "departamento", "prov": "provincia", "dist": "distrito"}[nivel]
    m_ = mapas.base_map(f"{mapas.icono(cultivo)} {metrica.split(' (')[0]} · {pretty(cultivo)}", f"por {nivel_txt} · ene–{MESES_ABR[corte-1].lower()} · {anios_txt}")
    fields = ["n", "ctx", "prod", "rend", "prec", "var"]          # tooltip corto: lo esencial
    aliases = ["Territorio", "Ubicación", "Producción", "Rendimiento", "Precio", "Var."]
    if nivel == "dep": fields, aliases = fields[:1] + fields[2:], aliases[:1] + aliases[2:]
    gj = folium.GeoJson({"type": "FeatureCollection", "features": feats}, name=metrica,
                        style_function=lambda f: {"fillColor": esc.color(f["properties"]["v"]), "color": "#c0392b" if f["properties"]["sel"] else "#ffffff",
                                                  "weight": 3 if f["properties"]["sel"] else (0.4 if nivel == "dist" else 0.9), "fillOpacity": 0.9},
                        highlight_function=lambda f: {"weight": 2.5, "color": "#0E3B2E", "fillOpacity": 0.97},
                        tooltip=folium.GeoJsonTooltip(fields=fields, aliases=aliases, sticky=True, localize=True,
                                                      style="font-family:Source Sans 3,sans-serif;font-size:13px;padding:6px 8px;"))
    gj.add_to(m_)
    if nivel != "dep":
        mapas.contorno(m_, [f for f in cargar_geo("dep")["features"] if f.get("geometry") and (not dep_code or f["properties"]["FIRST_IDDP"] == dep_code)])
    if circ:
        fg = folium.FeatureGroup(name="Círculos: producción (t)")
        mx = max([x["properties"]["pr"] for x in feats] + [1e-9])
        for x in feats:
            pr_, k = x["properties"]["pr"], x["properties"]["k"]
            if pr_ > 0 and k in cent[nivel]:
                folium.CircleMarker(cent[nivel][k], radius=3 + 19 * math.sqrt(pr_ / mx), color="#222", weight=1, fill=True,
                                    fill_color=esc.color(x["properties"]["v"]), fill_opacity=.6,
                                    tooltip=f"{x['properties']['n']}: {pr_:,.0f} t").add_to(fg)
                rad_ = 3 + 19 * math.sqrt(pr_ / mx)
                if rad_ >= 10:
                    em_ = (f'<div style="transform:translate(-50%,-50%);{mapas.EMOJI_FONT}font-size:{int(rad_ * 1.05)}px;line-height:1;pointer-events:none;'
                           f'filter:drop-shadow(0 1px 1px rgba(0,0,0,.4))">{mapas.icono(cultivo)}</div>')
                    folium.Marker(cent[nivel][k], icon=folium.DivIcon(html=em_, icon_size=(0, 0), icon_anchor=(0, 0)), interactive=False).add_to(fg)
        fg.add_to(m_)
    if etiq and (nivel != "dist" or len(feats) <= 70):
        fm = MET_FMT[mcol]
        mapas.etiquetas(m_, [(*cent[nivel][x["properties"]["k"]], x["properties"]["n"], fm(x["properties"]["v"]) if x["properties"]["v"] is not None else None, x["properties"]["pr"])
                             for x in feats if x["properties"]["k"] in cent[nivel]], "Nombres y valores")
    mapas.agregar_buscador(m_, gj, "n", "Buscar territorio…")
    mapas.agregar_leyenda(m_, esc.legend(metrica, MET_FMT[mcol]))
    mapas.agregar_selector_dpto(m_, cent["dep_bounds"], actual=dep if dep != "Todos" else None)
    folium.LayerControl(collapsed=True, position="topright").add_to(m_)
    mapas.ajustar(m_, mapas.bbox(feats if feats else geo["features"]))
    return m_, len(feats)


def mapa_multi(tipo):
    """Mapas que muestran todos los cultivos con detalle distrital (cultivo principal, burbujas, clusters, calor)."""
    cent = cargar_cent()
    t = todos_anio(tuple(anios_sel))
    t = t[t.MES <= corte].merge(cargar_ub()[["UBIGEO", "DEPARTAMENTO", "PROVINCIA", "DISTRITO"]], on="UBIGEO", how="left")
    if dep != "Todos": t = t[t.DEPARTAMENTO == dep]
    if prov != "Todos": t = t[t.PROVINCIA == prov]
    if dist != "Todos": t = t[t.DISTRITO == dist]
    M = t.groupby(["CULTIVO", "UBIGEO"], as_index=False)[["PRODUCCION", "PXP", "COSECHA"]].sum()
    if M.empty: return None
    dep_code, prov_code, _ = codigos_area()
    feats = [f for f in cargar_geo("dist")["features"] if f.get("geometry") and (not dep_code or f["properties"]["IDDPTO"] == dep_code)
             and (not prov_code or f["properties"]["IDPROV"] == prov_code)]
    cont = [f for f in cargar_geo("dep")["features"] if f.get("geometry") and (not dep_code or f["properties"]["FIRST_IDDP"] == dep_code)]
    names = nombres_dist()
    ncult = {c: pretty(c) for c in M.CULTIVO.unique()}
    per_txt = f"ene–{MESES_ABR[corte-1].lower()} · {anios_txt}"
    bd = cent["dep_bounds"]
    if tipo == "Cultivo principal":
        return mapas.mapa_cultivo_principal(M, feats, names, "Cultivo principal por distrito", f"el de mayor valor de producción (S/) · {per_txt}", bd, cont, ncult, cent)
    if tipo == "Burbujas por cultivo":
        return mapas.mapa_burbujas(M, feats, names, cent, f"Producción por cultivo y distrito ({per_txt})", "clic en una burbuja para ver su ficha · activa/oculta cultivos en el control de capas", bd, cont, ncult)
    if tipo == "Clusters de registros":
        return mapas.mapa_clusters(M, feats, names, cent, "Registros distrito-cultivo", "los círculos numerados agrupan registros · haz clic o zoom para abrirlos", bd, cont, ncult)
    ub = cargar_ub().assign(k=lambda x: x.UBIGEO.str[:4]).drop_duplicates("k")
    if dep_code:
        pl = [(*cent["prov"][r.k], bonito(r.PROVINCIA), None) for r in ub.itertuples() if r.k[:2] == dep_code and r.k in cent["prov"]]
    else:
        pl = [(*cent["dep"][d], bonito(d), None) for d in cent["dep"]]
    return mapas.mapa_calor(M, feats, cent, names, f"Polos agroproductivos ({per_txt})", "mapa de calor · producción normalizada por cultivo", bd, pl)


# ───────────────────────────── Pestañas ─────────────────────────────

# ───────────────────────────── Analítica: alertas, interpretación ─────────────────────────────
import analitica as AN  # noqa: E402

UMB_DEF = dict(prod=15, precio=10, sup=20, rend=15)


def nombre_territorio(keys, nv):
    ub = cargar_ub()
    if nv == "dep":
        return [bonito(k) for k in keys]
    if nv == "prov":
        u = ub.assign(k=ub.UBIGEO.str[:4]).drop_duplicates("k").set_index("k")
        return [f"{bonito(u.PROVINCIA.get(k, k))} ({bonito(u.DEPARTAMENTO.get(k, ''))})" for k in keys]
    u = ub.set_index("UBIGEO")
    return [f"{bonito(u.DISTRITO.get(k, k))} ({bonito(u.PROVINCIA.get(k, ''))})" for k in keys]


def _pc(a, b):
    a, b = np.asarray(a, dtype=float), np.asarray(b, dtype=float)
    return np.where((b > 0) & np.isfinite(a) & np.isfinite(b), (a / np.where(b > 0, b, 1) - 1) * 100, np.nan)


def tabla_alertas(nv, umb=None, min_t=None):
    """Compara cada territorio (período actual vs bloque anterior) y asigna un semáforo según los umbrales de caída."""
    umb = umb or UMB_DEF
    min_t = (20 if es_dist else 100) if min_t is None else min_t
    keyf = {"dep": lambda d: d.DEPARTAMENTO, "prov": lambda d: d.UBIGEO.str[:4], "dist": lambda d: d.UBIGEO}[nv] if es_dist else (lambda d: d.DEPARTAMENTO)

    def agg(ys):
        d = per(DG, ys) if len(ys) else DG.iloc[0:0]
        if d.empty:
            return pd.DataFrame(columns=["prod", "pxp", "prp"])
        return d.groupby(keyf(d)).agg(prod=("PRODUCCION", "sum"), pxp=("PXP", "sum"), prp=("PRODP", "sum"))

    def verde_por(y):
        m = DG[(DG.ANIO == y) & (DG.MES <= corte)]
        if m.empty: return pd.Series(dtype=float)
        m = m[m.MES == m.MES.max()]
        return m.groupby(keyf(m)).VERDE_ACTUAL.sum()

    def rend_por(ys):
        d = per(DG, ys) if len(ys) else DG.iloc[0:0]
        if d.empty: return pd.Series(dtype=float)
        g = d.groupby(keyf(d)).agg(p=("PRODUCCION", "sum"), c=("COSECHA", "sum"))
        return g.p / g.c.where(g.c > 0)

    cur_df = agg(anios_sel)
    ant_df = agg(prev_anios) if prev_ok else pd.DataFrame(columns=["prod", "pxp", "prp"])
    df = cur_df.copy()
    df["precio"] = df.pxp / df.prp.where(df.prp > 0)
    df["prod_p"] = ant_df["prod"].reindex(df.index)
    df["precio_p"] = (ant_df.pxp / ant_df.prp.where(ant_df.prp > 0)).reindex(df.index) if len(ant_df) else np.nan
    df["verde"] = verde_por(anio).reindex(df.index)
    df["verde_p"] = verde_por(anio - span).reindex(df.index) if prev_ok else np.nan
    df["rend"] = rend_por(anios_comp).reindex(df.index) if anios_comp else np.nan
    df["rend_p"] = rend_por([y - span for y in anios_comp]).reindex(df.index) if (prev_ok and anios_comp) else np.nan
    df["d_prod"], df["d_precio"] = _pc(df["prod"], df.prod_p), _pc(df.precio, df.precio_p)
    df["d_sup"], df["d_rend"] = _pc(df.verde, df.verde_p), _pc(df.rend, df.rend_p)
    sem, mot = [], []
    for r in df.itertuples():
        c, m = AN.semaforo({"Producción": r.d_prod, "Precio": r.d_precio, "Superficie": r.d_sup, "Rendimiento": r.d_rend},
                           {"Producción": umb["prod"], "Precio": umb["precio"], "Superficie": umb["sup"], "Rendimiento": umb["rend"]},
                           base_ok=bool(prev_ok and np.isfinite(r.prod_p) and r.prod_p >= min_t))
        sem.append(c); mot.append(", ".join(m))
    df["semaf"], df["motivos"] = sem, mot
    df = df.reset_index().rename(columns={"index": "K"}) if "K" not in df.columns else df.reset_index()
    df.columns = ["K"] + list(df.columns[1:])
    df["Territorio"] = nombre_territorio(df.K, nv if es_dist else "dep")
    return df


def contexto_interp():
    """Reúne las cifras de la selección actual para la interpretación automática."""
    nv = nivel_efectivo()
    G = tabla_territorio(nv)
    G["Territorio"] = nombre_territorio(G.K, nv if es_dist else "dep")
    nan = np.nan
    dn = lambda a, b: (lambda d: nan if d is None else d)(delta(a, b))
    c = dict(cultivo=pretty(cultivo), periodo=f"enero y {MESES_NOM[corte-1]} de {anios_txt}", periodo_prev=prev_txt,
             geo=("Perú" if dep == "Todos" else bonito(dep)) + (f" · {bonito(prov)}" if prov != "Todos" else "") + (f" · {bonito(dist)}" if dist != "Todos" else ""),
             prod=cur["prod"], d_prod=dn(cur["prod"], ant["prod"] if ant else None), part_nac=part,
             precio=cur["precio"], d_precio=dn(cur["precio"], ant["precio"] if ant else None),
             rend=nan if anio_incompleto else cur["rend"], d_rend=nan if anio_incompleto else dn(cur["rend"], ant["rend"] if ant else None),
             rend_nd=anio_incompleto, avisos=[])
    top = G.sort_values("PRODUCCION", ascending=False).head(3)
    c["top"] = [(r.Territorio, r.part) for r in top.itertuples()]
    c["n_prod"] = int((G.PRODUCCION > 0).sum()); c["unidad_prod"] = {"dep": "departamentos", "prov": "provincias", "dist": "distritos"}[nv if es_dist else "dep"]
    # historia
    cerr = [y for y in sorted(DG.ANIO.unique()) if y >= 2016 and not (y == ult_anio and ult_mes < 12)]
    an = DG[DG.ANIO.isin(cerr)].groupby("ANIO").PRODUCCION.sum()
    an = an[an > 0]
    if len(an) >= 3:
        c["cagr"] = ((an.iloc[-1] / an.iloc[0]) ** (1 / (len(an) - 1)) - 1) * 100; c["cagr_desde"] = int(an.index[0])
        c["mejor"] = (int(an.idxmax()), float(an.max())); c["peor"] = (int(an.idxmin()), float(an.min()))
    ms = DG[DG.ANIO.isin(cerr)].groupby("MES").PRODUCCION.sum()
    if ms.sum() > 0:
        sh = ms / ms.sum() * 100
        pk = sh.sort_values(ascending=False).head(3)
        c["meses_pico"] = sorted(int(m) for m in pk.index); c["share_pico"] = float(pk.sum())
    # VBP
    Vb = cargar_vbp(); VC = Vb[(Vb.CULTIVO == cultivo) & (Vb.TIPO == "AGRÍCOLA")]
    if len(VC):
        VCg = VC if dep == "Todos" else VC[VC.DEPARTAMENTO == dep]
        VT = Vb[(Vb.TIPO == "AGRÍCOLA") & (Vb.MESN <= corte) & Vb.ANIO.isin(anios_sel)]
        vk = VCg[(VCg.MESN <= corte) & VCg.ANIO.isin(anios_sel)].VBP.sum()
        if vk > 0:
            c["vbp"] = float(vk); tot = VT.VBP.sum()
            c["vbp_part"] = float(vk / tot * 100) if tot > 0 and dep == "Todos" else nan
            rk = VT.groupby("CULTIVO").VBP.sum().rank(ascending=False)
            c["vbp_rank"] = int(rk.get(cultivo, 0)) or None
    # comercio
    COMc = cargar_comercio(); CXe = COMc[(COMc.CULTIVO == cultivo) & (COMc.TIPO == "EXPORTACIONES")]
    if len(CXe):
        mxm = CXe[CXe.ANIO == anio].MES.max()
        cc = min(corte, int(mxm)) if mxm == mxm else corte
        Xc = CXe[CXe.ANIO.isin(anios_sel) & (CXe.MES <= cc)]; Xp = CXe[CXe.ANIO.isin(prev_anios) & (CXe.MES <= cc)]
        c["exp_fob"] = float(Xc.FOB.sum()); c["d_exp"] = dn(Xc.FOB.sum(), Xp.FOB.sum()) if prev_ok else nan
        c["exp_precio"] = float(Xc.FOB.sum() / Xc.PESO_T.sum()) if Xc.PESO_T.sum() > 0 else nan
        gp = Xc.groupby("PAIS").FOB.sum().sort_values(ascending=False)
        c["destinos"] = [(bonito(p), float(v / gp.sum() * 100)) for p, v in gp.head(3).items()] if gp.sum() > 0 else []
    # alertas
    try:
        al = tabla_alertas(nv)
        c["alertas"] = {k: int((al.semaf == k).sum()) for k in ("rojo", "amarillo", "verde")}
    except Exception:  # noqa: BLE001
        pass
    if anio_incompleto or (anio == ult_anio and ult_mes < 12):
        c["avisos"].append(f"El año {ult_anio} sigue abierto (datos hasta {MESES_NOM[ult_mes-1]}), por eso se comparan períodos equivalentes (enero–{MESES_NOM[corte-1]}).")
    if not prev_ok:
        c["avisos"].append("No hay un período anterior comparable (la serie SISAGRI inicia en febrero de 2015), por eso no se muestran variaciones.")
    if len(anios_sel) > 1:
        c["avisos"].append(f"Con varios años seleccionados, las cifras son acumuladas ({anios_txt}) y se comparan con el bloque {prev_txt}.")
    if not es_dist:
        c["avisos"].append("Este cultivo solo tiene detalle departamental en la fuente.")
    return c


def bloque_interpretacion():
    with st.expander("🧠 Interpretación automática de tu selección", expanded=True):
        try:
            for parrafo in AN.interpretar(contexto_interp()):
                st.markdown(parrafo)
            st.caption("Texto generado por reglas a partir de las cifras filtradas (sin inteligencia artificial generativa): cambia al cambiar cultivo, años, mes o ubicación.")
        except Exception as e:  # noqa: BLE001
            st.info(f"No se pudo generar la interpretación para esta selección ({type(e).__name__}).")



# ═════════ TAB 1 ═════════
def _tab0():
    nv = nivel_efectivo()
    G = tabla_territorio(nv)
    ml, mr = st.columns([1.35, 1])
    with ml:
        migas()
        o1, o2 = st.columns(2)
        etiq = o1.checkbox("Etiquetas con nombre y valor", value=True)
        circ = o2.checkbox("Círculos proporcionales a la producción", value=False)
        titulo_graf(f"{metrica} · {'por departamento' if nv=='dep' else 'por provincia' if nv=='prov' else 'por distrito'}")
        if metrica in ("Cosecha (ha)", "Rendimiento (t/ha)") and anio_incompleto:
            st.info("La cosecha y el rendimiento se consolidan al cierre del año; elige un año completo para visualizarlos en el mapa.")
        elif G.empty:
            st.warning("Sin datos para la selección.")
        mp, nfe = mapa_peru(nv, G, etiq, circ)
        clave_mapa = f"mp_{anios_txt}_{corte}_{dep}_{prov}_{dist}_{etiq}_{circ}_{nv}_{metrica}_{cultivo}"
        res_mapa = mostrar_mapa(mp, 580, clave_mapa, clic=True)
        manejar_clic(res_mapa, nv, clave_mapa)
        st.caption("💡 Haz clic en un territorio del mapa para acercarte a él.")
        if es_dist and nv == "dist":
            st.caption("Algunos distritos creados recientemente no tienen polígono en la cartografía y no se dibujan, pero sí cuentan en los totales.")
    with mr:
        titulo_graf("Ranking de territorios")
        if nv == "dep": nombre_col = G.K
        elif nv == "prov":
            ub = cargar_ub().assign(k=lambda x: x.UBIGEO.str[:4]).drop_duplicates("k").set_index("k")
            nombre_col = G.K.map(lambda k: f"{bonito(ub.PROVINCIA.get(k, k))} ({bonito(ub.DEPARTAMENTO.get(k, ''))})")
        else:
            ub = cargar_ub().set_index("UBIGEO")
            nombre_col = G.K.map(lambda k: f"{bonito(ub.DISTRITO.get(k, k))} ({bonito(ub.PROVINCIA.get(k, ''))})")
        G["Territorio"] = nombre_col.map(lambda s: bonito(s) if nv == "dep" else s)
        top = G.sort_values("PRODUCCION", ascending=False).head(12).iloc[::-1]
        fig = go.Figure(go.Bar(x=top.PRODUCCION, y=top.Territorio, orientation="h", marker_color=HOJA,
                               text=[f"{p:,.1f}%" for p in top.part], textposition="outside", cliponaxis=False,
                               hovertemplate="%{y}<br>%{x:,.0f} t<extra></extra>"))
        style(fig, 470, False)
        fig.update_xaxes(title="Producción (t)  ·  etiqueta = % del total del área", gridcolor="#eaf0ec")
        fig.update_layout(margin=dict(l=8, r=40, t=10, b=8))
        pc(fig)

    # insight automático
    if len(G) and cur["prod"] > 0:
        lider = G.sort_values("PRODUCCION", ascending=False).iloc[0]
        conc3 = G.sort_values("PRODUCCION", ascending=False).head(3).part.sum()
        txt = (f"<b>Lectura rápida:</b> entre enero y {MESES_NOM[corte-1]} de {anios_txt} se produjeron <b>{fmt(cur['prod'],0)} t</b> de {pretty(cultivo).lower()}"
               + (f" ({'+' if dv_prod>=0 else ''}{dv_prod:,.1f}% vs {prev_txt})" if dv_prod is not None else "")
               + f". <b>{lider.Territorio}</b> lidera con {lider.part:,.1f}% y los 3 primeros territorios concentran <b>{conc3:,.0f}%</b> de la producción.")
        st.markdown(f'<div class="insight">{txt}</div>', unsafe_allow_html=True)
        _col = MET_COL[metrica]
        _G = G.copy()
        _G["part"] = _G["part"] if "part" in _G else 0
        nota_interp("**Qué significa el mapa:** " + AN.texto_mapa(_G, metrica, _col, {"dep": "departamento", "prov": "provincia", "dist": "distrito"}[nv], MET_FMT[_col]))
    st.write("")

    # Variación acumulada por año
    a1, a2 = st.columns(2)
    ytd = DG[(DG.MES <= corte) & (DG.ANIO >= 2016)].groupby("ANIO")[["PRODUCCION"]].sum()
    ytd["var"] = ytd.PRODUCCION.pct_change() * 100
    with a1:
        titulo_graf(f"Producción acumulada Ene–{MESES_ABR[corte-1]} y variación anual")
        fig = make_subplots(rows=2, cols=1, shared_xaxes=True, row_heights=[0.62, 0.38], vertical_spacing=0.06)
        cols = [ORO if y in anios_sel else HOJA for y in ytd.index]
        fig.add_bar(x=ytd.index, y=ytd.PRODUCCION, marker_color=cols, name="Producción (t)", row=1, col=1,
                    hovertemplate="%{x}: %{y:,.0f} t<extra></extra>")
        v = ytd["var"]
        fig.add_bar(x=ytd.index, y=v, marker_color=["#1f8f55" if (x or 0) >= 0 else "#c0392b" for x in v], name="Var. %", row=2, col=1,
                    hovertemplate="%{x}: %{y:+.1f}%<extra></extra>")
        style(fig, 400, False); fig.update_xaxes(dtick=1); fig.update_yaxes(title_text="t", row=1, col=1); fig.update_yaxes(title_text="% var.", row=2, col=1)
        pc(fig)
        nota_interp(AN.texto_serie_anual(ytd.PRODUCCION, anios_sel))
        st.caption("2015 se excluye de los acumulados: la serie SISAGRI inicia en febrero de 2015.")
    with a2:
        mm = DG.groupby(["ANIO", "MES"]).PRODUCCION.sum().unstack(fill_value=0)
        fig = go.Figure()
        if len(anios_sel) == 1:
            titulo_graf(f"Producción mensual {anio} vs {prev} y promedio 5 años")
            if anio in mm.index:
                vals = [mm.loc[anio].get(m, 0) if m <= corte else None for m in range(1, 13)]
                fig.add_bar(x=MESES_ABR, y=vals, marker_color=HOJA, name=str(anio), hovertemplate="%{x}: %{y:,.0f} t<extra></extra>")
            if prev in mm.index:
                fig.add_scatter(x=MESES_ABR, y=[mm.loc[prev].get(m, 0) for m in range(1, 13)], mode="lines+markers", name=str(prev), line=dict(color=ORO, width=3))
            ys = [y for y in range(anio - 5, anio) if y in mm.index and y >= 2016]
            if ys:
                fig.add_scatter(x=MESES_ABR, y=[np.mean([mm.loc[y].get(m, 0) for y in ys]) for m in range(1, 13)], mode="lines", name="Prom. 5 años",
                                line=dict(color=TERRA, width=2, dash="dash"))
        else:
            titulo_graf(f"Producción mensual · años seleccionados ({anios_txt})")
            for i, y in enumerate(anios_sel):
                if y in mm.index:
                    colr = mapas.lerp_color(["#b9dfb0", "#3fa66b", "#0b3d2c"], i / max(len(anios_sel) - 1, 1))
                    fig.add_scatter(x=MESES_ABR[:corte], y=[mm.loc[y].get(m, 0) for m in range(1, corte + 1)], mode="lines+markers", name=str(y), line=dict(color=colr, width=3))
        style(fig, 400); fig.update_yaxes(title="t")
        pc(fig)
        if len(anios_sel) == 1:
            nota_interp(AN.texto_mensual(mm, anio, prev, corte))

    titulo_graf("Estacionalidad: producción por año y mes (calendario de cosecha)")
    hm = DG[DG.ANIO >= 2016].groupby(["ANIO", "MES"]).PRODUCCION.sum().unstack(fill_value=0).reindex(columns=range(1, 13), fill_value=0)
    if hm.values.sum() > 0:
        fig = go.Figure(go.Heatmap(z=hm.values, x=MESES_ABR, y=[str(i) for i in hm.index], colorscale=[[0, "#f6faf3"], [.3, "#bfe0b4"], [.65, "#3fa66b"], [1, "#0b3d2c"]],
                                   hovertemplate="%{y} · %{x}: %{z:,.0f} t<extra></extra>", colorbar=dict(title="t", thickness=10)))
        style(fig, 330, False); fig.update_yaxes(autorange="reversed", gridcolor="rgba(0,0,0,0)")
        pc(fig)
        nota_interp(AN.texto_estacionalidad(hm))

    titulo_graf("Detalle por territorio")
    T = G.sort_values("PRODUCCION", ascending=False)[["Territorio", "PRODUCCION", "part", "var", "COSECHA", "rend", "precio", "SIEMBRA"]]
    T.columns = ["Territorio", "Producción (t)", "% del área", "Var. % vs año ant.", "Cosecha (ha)", "Rend. (t/ha)", "Precio chacra (S/kg)", "Siembra (ha)"]
    tabla(T, hide_index=True, height=360, column_config={
        "Producción (t)": st.column_config.NumberColumn(format="%,.0f"),
        "% del área": st.column_config.ProgressColumn(format="%.1f%%", min_value=0, max_value=max(float(T["% del área"].max()), 1)),
        "Var. % vs año ant.": st.column_config.NumberColumn(format="%+.1f%%"),
        "Cosecha (ha)": st.column_config.NumberColumn(format="%,.0f"), "Rend. (t/ha)": st.column_config.NumberColumn(format="%.2f"),
        "Precio chacra (S/kg)": st.column_config.NumberColumn(format="%.2f"), "Siembra (ha)": st.column_config.NumberColumn(format="%,.0f")})


# ═════════ Evolución temporal animada (dentro de «Perfil productivo») ═════════
def fig_animada(nv):
    import plotly.express as px
    geo_nv = cargar_geo(nv)
    prop_key = {"dep": "NOMBDEP", "prov": "FIRST_IDPR", "dist": "IDDIST"}[nv]
    dep_code, prov_code, _ = codigos_area()
    fe, keys = [], []
    for f in geo_nv["features"]:
        p = f["properties"]
        if not f.get("geometry"): continue
        if nv == "prov" and dep_code and p["FIRST_IDPR"][:2] != dep_code: continue
        if nv == "dist":
            if dep_code and p["IDDPTO"] != dep_code: continue
            if prov_code and p["IDPROV"] != prov_code: continue
        keys.append(p[prop_key]); fe.append({"type": "Feature", "id": p[prop_key], "geometry": f["geometry"], "properties": {}})
    keyf = {"dep": lambda d: d.DEPARTAMENTO, "prov": lambda d: d.UBIGEO.str[:4], "dist": lambda d: d.UBIGEO}[nv] if es_dist else (lambda d: d.DEPARTAMENTO)
    d = DG[(DG.MES <= corte) & (DG.ANIO >= 2016)]
    if d.empty or not keys:
        return None
    v = d.groupby([d.ANIO, keyf(d)]).PRODUCCION.sum()
    anios_ = sorted(d.ANIO.unique())
    idx = pd.MultiIndex.from_product([anios_, keys], names=["Año", "K"])
    full = v.rename_axis(["Año", "K"]).reindex(idx, fill_value=0.0).reset_index(name="v")
    full["Territorio"] = full.K.map(dict(zip(keys, nombre_territorio(keys, nv if es_dist else "dep"))))
    pos = full.v[full.v > 0]
    tope = float(np.percentile(pos, 95)) if len(pos) else 1.0
    fig = px.choropleth(full, geojson={"type": "FeatureCollection", "features": fe}, locations="K", color="v", animation_frame="Año", hover_name="Territorio",
                        range_color=(0, max(tope, 1.0)), color_continuous_scale=["#eef5e9", "#bfe0b4", "#6fbf84", "#2e8b57", "#0b3d2c"],
                        labels={"v": "Producción (t)"}, hover_data={"K": False, "v": ":,.0f"})
    fig.update_geos(fitbounds="locations", visible=False, bgcolor="rgba(0,0,0,0)")
    fig.update_traces(marker_line_width=0.3 if nv == "dist" else 0.8, marker_line_color="#ffffff")
    fig.update_layout(height=560, margin=dict(l=0, r=0, t=10, b=0), paper_bgcolor="rgba(0,0,0,0)", font=dict(family="Source Sans 3, sans-serif"),
                      coloraxis_colorbar=dict(title="t", thickness=12, len=.7))
    try:
        fig.layout.updatemenus[0].buttons[0].args[1]["frame"]["duration"] = 900
        fig.layout.updatemenus[0].buttons[0].label = "▶ Reproducir"
    except Exception:  # noqa: BLE001
        pass
    return fig


def _tab0b():
    st.markdown("---")
    titulo_graf(f"▶ Evolución temporal de la producción · acumulado Ene–{MESES_ABR[corte-1]}")
    nv_an = nivel_efectivo()
    fa = fig_animada(nv_an)
    if fa is None:
        st.info("Sin datos para animar con esta selección.")
    else:
        pc(fa)
        st.caption("Pulsa **▶ Reproducir** o mueve el control de años. La escala de color es fija en todos los años (se satura en el percentil 95) para que los cambios sean comparables. "
                   "Recorre todo el histórico 2016–actual, independientemente de los años elegidos en la barra lateral.")


# ═════════ TAB PREDICCIÓN ═════════
@st.cache_data(show_spinner="Ajustando el modelo de proyección…")
def pron_cached(y, hasta):
    return AN.pronosticar(y, hasta)


@st.cache_data(show_spinner=False)
def bt_cached(y):
    return AN.backtest_multiple(y)


def series_prediccion():
    out = {}
    y = AN.serie_mensual(DG, "PRODUCCION")
    if y is not None:
        out["Producción (t)"] = dict(y=y, agg="suma", unidad="t", fmt=AN.n0)
    m = DG[DG.ANIO >= 2016].groupby(["ANIO", "MES"]).agg(pxp=("PXP", "sum"), prp=("PRODP", "sum"))
    if len(m):
        idx_ = pd.to_datetime([f"{a}-{mm:02d}-01" for a, mm in m.index])
        pr = pd.Series((m.pxp / m.prp.where(m.prp > 0)).values, index=idx_).sort_index()
        pr = pr.reindex(pd.date_range(pr.index.min(), pr.index.max(), freq="MS")).interpolate(limit_direction="both")
        if pr.notna().all() and (pr > 0).sum() >= 30:
            out["Precio en chacra (S/kg)"] = dict(y=pr, agg="ponderado", unidad="S/ por kg", fmt=AN.n2)
    Xp = cargar_comercio()
    Xp = Xp[(Xp.CULTIVO == cultivo) & (Xp.TIPO == "EXPORTACIONES")].copy()
    if len(Xp):
        Xp["ANIO"], Xp["MES"] = Xp.ANIO.astype(int), Xp.MES.astype(int)
        ye = AN.serie_mensual(Xp, "FOB")
        if ye is not None:
            out["Exportaciones FOB (miles US$)"] = dict(y=ye, agg="suma", unidad="miles de US$", fmt=AN.n0)
    return out


def _tab4():
    st.markdown("Proyección **hasta 2030** con un modelo estadístico de suavizamiento exponencial (ETS) que aprende la tendencia y la estacionalidad mensual del histórico. "
                "La app **valida el modelo contra un año que ya ocurrió** para que sepas si merece confianza.")
    SER = series_prediccion()
    if not SER:
        st.info("No hay serie suficiente para proyectar con esta selección.")
    else:
        p1, p2 = st.columns([2.2, 1])
        sel_s = p1.radio("Serie a proyectar", list(SER), horizontal=True, key="serie_pred")
        vista_p = p2.radio("Vista", ["Anual", "Mensual"], horizontal=True, key="vista_pred")
        S = SER[sel_s]
        y = S["y"]
        fc = pron_cached(y, 2030)
        if fc is None:
            st.warning("Esta serie tiene muy pocos meses con datos (se necesitan al menos 4 años de historia con producción regular) para proyectar de forma responsable.")
        elif "error" in fc:
            st.warning(f"El modelo no pudo ajustarse con esta serie ({fc['error']}).")
        else:
            pesos = None
            if S["agg"] == "ponderado" and "Producción (t)" in SER:
                fcp = pron_cached(SER["Producción (t)"]["y"], 2030)
                if fcp and "error" not in fcp:
                    pesos = {**SER["Producción (t)"]["y"].to_dict(), **AN.resumen_mensual(fcp).p50.to_dict()}
            an_ = AN.resumen_anual(fc, S["agg"], pesos)
            ult_obs = y.index[-1]
            base_anio = ult_obs.year if ult_obs.month == 12 else ult_obs.year - 1
            fila_base = an_[(an_.anio == base_anio)]
            val_base = float(fila_base.p50.iloc[0]) if len(fila_base) else np.nan
            obs_, proj_ = an_[an_.tipo == "observado"], an_[an_.tipo != "observado"]
            fig = go.Figure()
            if vista_p == "Anual":
                fig.add_scatter(x=obs_.anio, y=obs_.p50, mode="lines+markers", name="Observado", line=dict(color=HOJA, width=3))
                bx = list(proj_.anio) + list(proj_.anio)[::-1]
                by = list(proj_.p90) + list(proj_.p10)[::-1]
                fig.add_scatter(x=bx, y=by, fill="toself", fillcolor="rgba(224,165,38,.25)", line=dict(width=0), name="Rango probable 80%", hoverinfo="skip")
                cx_ = [obs_.anio.iloc[-1]] + list(proj_.anio)
                cy_ = [obs_.p50.iloc[-1]] + list(proj_.p50)
                fig.add_scatter(x=cx_, y=cy_, mode="lines+markers", name="Proyección (mediana)", line=dict(color=ORO, width=3, dash="dash"))
                style(fig, 400); fig.update_xaxes(dtick=1); fig.update_yaxes(title=f"{sel_s}")
            else:
                mres = AN.resumen_mensual(fc)
                h_ = y[y.index >= y.index[-1] - pd.DateOffset(months=71)]
                fig.add_scatter(x=h_.index, y=h_.values, mode="lines", name="Observado", line=dict(color=HOJA, width=2.5))
                fig.add_scatter(x=list(mres.index) + list(mres.index)[::-1], y=list(mres.p90) + list(mres.p10)[::-1], fill="toself", fillcolor="rgba(224,165,38,.25)",
                                line=dict(width=0), name="Rango probable 80%", hoverinfo="skip")
                fig.add_scatter(x=mres.index, y=mres.p50, mode="lines", name="Proyección (mediana)", line=dict(color=ORO, width=2.5, dash="dash"))
                style(fig, 400); fig.update_yaxes(title=f"{sel_s}")
            pc(fig)
            t_ = an_[an_.anio >= base_anio].copy()
            t_["Δ vs " + str(base_anio)] = [(r.p50 / val_base - 1) * 100 if np.isfinite(val_base) and val_base else np.nan for r in t_.itertuples()]
            t_ = t_.rename(columns={"anio": "Año", "tipo": "Tipo", "p50": "Valor central", "p10": "Mínimo probable (10%)", "p90": "Máximo probable (90%)"})
            tabla(t_, hide_index=True, column_config={"Valor central": st.column_config.NumberColumn(format="%,.2f" if S["unidad"].startswith("S/") else "%,.0f"),
                                                      "Mínimo probable (10%)": st.column_config.NumberColumn(format="%,.2f" if S["unidad"].startswith("S/") else "%,.0f"),
                                                      "Máximo probable (90%)": st.column_config.NumberColumn(format="%,.2f" if S["unidad"].startswith("S/") else "%,.0f"),
                                                      f"Δ vs {base_anio}": st.column_config.NumberColumn(format="%+.1f%%")})
            if "Mensual" == vista_p:
                st.caption("Vista mensual: se muestran los últimos 6 años observados y la proyección mensual hasta diciembre de 2030.")
            # validación
            titulo_graf("¿Qué tan confiable es? Validación en varios años ya ocurridos")
            bt = bt_cached(y)
            if bt is None:
                st.info("No hay suficiente historia para validar el modelo contra 2025.")
            else:
                b1, b2, b3, b4 = st.columns(4)
                buen = bt["wape_modelo"] < bt["wape_ingenuo"]
                _vc = {"confiable": "up", "aceptable": "nd", "poco confiable": "down"}[bt["veredicto"]]
                kpi(b1, "Veredicto del modelo", bt["veredicto"].capitalize(), "", f'<span class="{_vc}">error medio del total anual: {bt["error_abs_medio"]:.1f}%</span>', "oro")
                kpi(b2, "Error mensual del modelo", fmt(bt["wape_modelo"], 0, "%"), "", f'<span class="{"up" if buen else "down"}">{"mejor" if buen else "peor"} que el método simple</span>', "verde")
                kpi(b3, "Error del método simple", fmt(bt["wape_ingenuo"], 0, "%"), "", '<span class="nd">repetir lo del año anterior</span>', "terra")
                kpi(b4, "Meses dentro del rango 80%", fmt(bt["cobertura"], 0, "%"), "", '<span class="nd">ideal: cerca de 80%</span>')
                st.write("")
            ctx_p = dict(serie=sel_s, anio_fin=2030, anio_base=base_anio, fmt=S["fmt"], unidad=S["unidad"], bt=bt,
                         p50_fin=float(proj_.p50.iloc[-1]), p10_fin=float(proj_.p10.iloc[-1]), p90_fin=float(proj_.p90.iloc[-1]),
                         cambio_total=(float(proj_.p50.iloc[-1]) / val_base - 1) * 100 if np.isfinite(val_base) and val_base else np.nan)
            st.markdown('<div class="insight">' + "<br><br>".join(md2html(p_) for p_ in AN.interpretar_pronostico(ctx_p)) + "</div>", unsafe_allow_html=True)
            st.write("")
            if dep != "Todos" and sel_s != "Exportaciones FOB (miles US$)":
                st.caption(f"Proyección para {bonito(dep)}.")
            if sel_s == "Exportaciones FOB (miles US$)":
                st.caption("Las exportaciones son nacionales (no se filtran por departamento).")

            # ---- simulador de escenarios ----
            st.markdown("---")
            titulo_graf("🎛️ Simulador de escenarios (what-if)")
            if "Producción (t)" in SER:
                fcP = pron_cached(SER["Producción (t)"]["y"], 2030)
                if fcP and "error" not in fcP:
                    anP = AN.resumen_anual(fcP, "suma")
                    anios_pr = [int(a) for a in anP[anP.tipo == "proyección"].anio]
                    precio_ref = None
                    if "Precio en chacra (S/kg)" in SER:
                        fcR = pron_cached(SER["Precio en chacra (S/kg)"]["y"], 2030)
                        if fcR and "error" not in fcR:
                            pes = {**SER["Producción (t)"]["y"].to_dict(), **AN.resumen_mensual(fcP).p50.to_dict()}
                            anR = AN.resumen_anual(fcR, "ponderado", pes)
                    if anios_pr:
                        anio_e = st.select_slider("Año del escenario", options=anios_pr, value=anios_pr[0])
                        base_prod = float(anP[anP.anio == anio_e].p50.iloc[0])
                        base_precio = None
                        try:
                            base_precio = float(anR[anR.anio == anio_e].p50.iloc[0])
                        except Exception:  # noqa: BLE001
                            pass
                        if base_precio is None:
                            base_precio = float(cur["precio"]) if np.isfinite(cur["precio"]) else np.nan
                        e1, e2, e3, e4, e5 = st.columns(5)
                        d_sup = e1.slider("Δ superficie (%)", -30, 30, 0)
                        d_rend = e2.slider("Δ rendimiento (%)", -30, 30, 0)
                        d_temp = e3.slider("Aumento de temperatura (°C)", 0.0, 4.0, 0.0, 0.5)
                        sens = e4.slider("Sensibilidad del rendimiento (% por °C)", -10.0, 2.0, -3.0, 0.5, help="SUPUESTO ilustrativo que defines tú; no sale de los datos de esta app.")
                        d_prec = e5.slider("Δ precio (%)", -40, 40, 0)
                        prod_e = base_prod * (1 + d_sup / 100) * (1 + d_rend / 100) * (1 + d_temp * sens / 100)
                        prec_e = base_precio * (1 + d_prec / 100)
                        vbp_b, vbp_e = base_prod * base_precio / 1000, prod_e * prec_e / 1000
                        m1, m2, m3 = st.columns(3)
                        m1.metric(f"Producción {anio_e}", f"{prod_e:,.0f} t", f"{(prod_e / base_prod - 1) * 100:+.1f}% vs proyección base")
                        m2.metric("Precio en chacra", f"S/ {prec_e:,.2f}/kg" if np.isfinite(prec_e) else "N/D", f"{d_prec:+d}% vs base" if np.isfinite(prec_e) else None)
                        m3.metric("Valor de la producción", f"S/ {vbp_e:,.1f} M" if np.isfinite(vbp_e) else "N/D",
                                  f"{(vbp_e / vbp_b - 1) * 100:+.1f}% vs base" if np.isfinite(vbp_e) and vbp_b else None)
                        st.caption("La base es la **proyección central** del modelo. Los cambios los defines tú: la sensibilidad al clima es un supuesto ilustrativo, "
                                   "no un resultado del modelo ni de los datos (la app no incluye datos de temperatura ni humedad).")
            else:
                st.info("El simulador necesita la serie de producción.")


# ═════════ TAB ALERTAS ═════════
SEM_COL = {"rojo": "#d64541", "amarillo": "#f2b134", "verde": "#3fa66b", "gris": "#cdd5d1"}
SEM_TXT = {"rojo": "🔴 Crítico", "amarillo": "🟡 En observación", "verde": "🟢 Estable", "gris": "⚪ Sin base comparable"}


def mapa_alertas(AL, nv):
    geo_a = cargar_geo(nv)
    prop_key = {"dep": "NOMBDEP", "prov": "FIRST_IDPR", "dist": "IDDIST"}[nv]
    dep_code, prov_code, dist_sel = codigos_area()
    idx = AL.set_index("K")
    fe = []
    for f in geo_a["features"]:
        p = f["properties"]
        if not f.get("geometry"): continue
        if nv == "prov" and dep_code and p["FIRST_IDPR"][:2] != dep_code: continue
        if nv == "dist":
            if dep_code and p["IDDPTO"] != dep_code: continue
            if prov_code and p["IDPROV"] != prov_code: continue
        k = p[prop_key]
        if k in idx.index:
            r = idx.loc[k]
            props = dict(n=r.Territorio, est=SEM_TXT[r.semaf], col=SEM_COL[r.semaf], mot=r.motivos or "—", prod=f"{r['prod']:,.0f} t",
                         dprod=fmt(r.d_prod, 1, "%"), dprec=fmt(r.d_precio, 1, "%"), dsup=fmt(r.d_sup, 1, "%"), drend=fmt(r.d_rend, 1, "%"))
        else:
            props = dict(n=bonito(k), est="Sin registro", col="#e8ece9", mot="—", prod="N/D", dprod="N/D", dprec="N/D", dsup="N/D", drend="N/D")
        fe.append({"type": "Feature", "geometry": f["geometry"], "properties": props})
    m_ = mapas.base_map(f"🚨 Alertas · {pretty(cultivo)}", f"{anios_txt} vs {prev_txt} · ene–{MESES_ABR[corte-1].lower()}")
    gj = folium.GeoJson({"type": "FeatureCollection", "features": fe}, name="Semáforo",
                        style_function=lambda f: {"fillColor": f["properties"]["col"], "color": "#ffffff", "weight": 0.4 if nv == "dist" else 0.9, "fillOpacity": 0.9},
                        highlight_function=lambda f: {"weight": 2.5, "color": "#0E3B2E"},
                        tooltip=folium.GeoJsonTooltip(fields=["n", "est", "mot", "prod", "dprod", "dprec", "dsup", "drend"],
                                                      aliases=["Territorio", "Estado", "Alertas", "Producción", "Δ producción", "Δ precio", "Δ superficie", "Δ rendimiento"], sticky=True,
                                                      style="font-family:Source Sans 3,sans-serif;font-size:12.5px;"))
    gj.add_to(m_)
    cnt = AL.semaf.value_counts()
    mapas.agregar_leyenda(m_, mapas.legend_categorica("Semáforo", [(f"{SEM_TXT[k]} ({int(cnt.get(k, 0))})", SEM_COL[k]) for k in ("rojo", "amarillo", "verde", "gris")]))
    mapas.agregar_buscador(m_, gj, "n", "Buscar territorio…")
    mapas.agregar_selector_dpto(m_, cargar_cent()["dep_bounds"], actual=dep if dep != "Todos" else None)
    folium.LayerControl(collapsed=True, position="topright").add_to(m_)
    mapas.ajustar(m_, mapas.bbox(fe if fe else geo_a["features"]))
    return m_


def _tab5():
    st.markdown(f"Detecta los territorios cuyo desempeño **empeora** en **{anios_txt}** frente a **{prev_txt}** (mismo período enero–{MESES_ABR[corte-1].lower()}). "
                "Ajusta los umbrales para ser más o menos estricto.")
    if not prev_ok:
        st.info("No hay un período anterior comparable con esta selección (la serie inicia en 2015). Elige años posteriores.")
    else:
        u1, u2, u3, u4, u5 = st.columns(5)
        umb = dict(prod=u1.slider("Caída de producción ≥ (%)", 5, 60, UMB_DEF["prod"]), precio=u2.slider("Caída de precio ≥ (%)", 5, 60, UMB_DEF["precio"]),
                   sup=u3.slider("Caída de superficie ≥ (%)", 5, 60, UMB_DEF["sup"]), rend=u4.slider("Caída de rendimiento ≥ (%)", 5, 60, UMB_DEF["rend"]))
        min_t = u5.number_input("Base mínima (t del período anterior)", 0, 1000000, 20 if es_dist else 100, step=10,
                                help="Ignora territorios muy pequeños, donde una variación porcentual alta no es significativa.")
        nv_a = nivel_efectivo()
        AL = tabla_alertas(nv_a, umb, min_t)
        if AL.empty:
            st.warning("Sin datos para esta selección.")
        else:
            cnt = AL.semaf.value_counts()
            k1, k2, k3, k4 = st.columns(4)
            kpi(k1, "🔴 Críticos", fmt(int(cnt.get("rojo", 0)), 0), "", '<span class="down">2 o más alertas, o una muy grave</span>', "terra")
            kpi(k2, "🟡 En observación", fmt(int(cnt.get("amarillo", 0)), 0), "", '<span class="nd">1 alerta</span>', "oro")
            kpi(k3, "🟢 Estables", fmt(int(cnt.get("verde", 0)), 0), "", '<span class="up">sin alertas</span>')
            kpi(k4, "⚪ Sin base comparable", fmt(int(cnt.get("gris", 0)), 0), "", '<span class="nd">no se evalúan</span>', "verde")
            st.write("")
            mp_a = mapa_alertas(AL, nv_a)
            mostrar_mapa(mp_a, 560, f"al_{anios_txt}_{corte}_{dep}_{prov}_{dist}_{cultivo}_{umb}_{min_t}")
            rojos = AL[AL.semaf == "rojo"].sort_values("d_prod")
            tot_eval = int(cnt.get("rojo", 0) + cnt.get("amarillo", 0) + cnt.get("verde", 0))
            if tot_eval:
                txt = (f"<b>Lectura rápida:</b> de {tot_eval:,} territorios evaluables, <b>{int(cnt.get('rojo', 0)):,}</b> están en rojo "
                       f"({cnt.get('rojo', 0) / tot_eval * 100:,.0f}%) y <b>{int(cnt.get('amarillo', 0)):,}</b> en amarillo.")
                if len(rojos):
                    peor = rojos.iloc[0]
                    txt += f" El caso más grave por producción es <b>{peor.Territorio}</b> ({peor.motivos})."
                st.markdown(f'<div class="insight">{txt}</div>', unsafe_allow_html=True)
            st.write("")
            titulo_graf("Detalle (los más críticos primero)")
            orden = {"rojo": 0, "amarillo": 1, "verde": 2, "gris": 3}
            T_ = AL.assign(o=AL.semaf.map(orden)).sort_values(["o", "d_prod"])
            T_["Estado"] = T_.semaf.map(SEM_TXT)
            T_ = T_[["Territorio", "Estado", "motivos", "prod", "d_prod", "d_precio", "d_sup", "d_rend"]]
            T_.columns = ["Territorio", "Estado", "Alertas", "Producción (t)", "Δ producción %", "Δ precio %", "Δ superficie %", "Δ rendimiento %"]
            tabla(T_, hide_index=True, height=380, column_config={"Producción (t)": st.column_config.NumberColumn(format="%,.0f"),
                  **{c_: st.column_config.NumberColumn(format="%+.1f%%") for c_ in ("Δ producción %", "Δ precio %", "Δ superficie %", "Δ rendimiento %")}})
            st.download_button("⬇️ Descargar alertas (CSV)", T_.to_csv(index=False).encode("utf-8-sig"), file_name=f"alertas_{info.slug}_{anios_txt}.csv", mime="text/csv")
            st.caption("Superficie = área «verde actual» al último mes del corte. Rendimiento solo se evalúa con años cerrados. Un territorio sin base comparable no se califica. "
                       "En el año en curso algunos territorios reportan con retraso: una caída muy fuerte puede reflejar datos aún pendientes y no una pérdida real.")


# ═════════ TAB SATÉLITE NDVI ═════════
def fecha_modis(d):
    """Ajusta una fecha al inicio del compuesto de 8 días de MODIS (los compuestos reinician el 1 de enero)."""
    import datetime as dt
    doy = d.timetuple().tm_yday
    ini = 1 + 8 * ((doy - 1) // 8)
    return dt.date(d.year, 1, 1) + dt.timedelta(days=ini - 1)


def url_gibs(capa, fecha, ext):
    return f"https://gibs.earthdata.nasa.gov/wmts/epsg3857/best/{capa}/default/{fecha:%Y-%m-%d}/GoogleMapsCompatible_Level9/{{z}}/{{y}}/{{x}}.{ext}"


def _tab6():
    import datetime as dt
    from folium.plugins import SideBySideLayers
    st.markdown("**Estado de la vegetación desde el espacio**: índice NDVI del sensor MODIS (NASA, compuestos de 8 días, ~250 m). "
                "Se superpone a la zona seleccionada para contrastar la producción con el vigor de la vegetación.")
    n1c, n2c, n3c = st.columns([1.2, 1.2, 1.4])
    capa_sel = n1c.radio("Capa", ["NDVI (vegetación)", "Color real"], horizontal=True)
    hoy_ = dt.date.today()
    f_a = n2c.date_input("Fecha", value=fecha_modis(hoy_ - dt.timedelta(days=45)), min_value=dt.date(2015, 1, 1), max_value=hoy_)
    comparar = n3c.checkbox("Comparar con otra fecha (deslizador)", value=True)
    f_b = None
    if comparar:
        f_b = st.date_input("Fecha de comparación", value=f_a.replace(year=f_a.year - 1) if f_a.year > 2015 else f_a, min_value=dt.date(2015, 1, 1), max_value=hoy_)
    opac = st.slider("Opacidad de la capa", 0.3, 1.0, 0.9, 0.05)
    capa_id, ext = ("MODIS_Terra_NDVI_8Day", "png") if capa_sel.startswith("NDVI") else ("MODIS_Terra_CorrectedReflectance_TrueColor", "jpg")
    fa_, fb_ = fecha_modis(f_a), (fecha_modis(f_b) if f_b else None)
    # zona
    cent_n = cargar_cent()
    dep_code_n, prov_code_n, _ = codigos_area()
    if dep_code_n:
        feats_z = [f for f in cargar_geo("dist")["features"] if f.get("geometry") and f["properties"]["IDDPTO"] == dep_code_n and (not prov_code_n or f["properties"]["IDPROV"] == prov_code_n)]
        cont_z = [f for f in cargar_geo("dep")["features"] if f.get("geometry") and f["properties"]["FIRST_IDDP"] == dep_code_n]
    else:
        feats_z, cont_z = [], [f for f in cargar_geo("dep")["features"] if f.get("geometry")]
    mn = mapas.base_map(f"🛰️ {capa_sel} · {pretty(cultivo)}", f"MODIS Terra · compuesto {fa_:%d/%m/%Y}" + (f" vs {fb_:%d/%m/%Y}" if fb_ else ""))
    la = folium.TileLayer(url_gibs(capa_id, fa_, ext), attr="NASA GIBS / MODIS", name=f"{capa_sel} {fa_:%d/%m/%Y}", overlay=True, opacity=opac, max_native_zoom=9, max_zoom=13)
    la.add_to(mn)
    if fb_:
        lb = folium.TileLayer(url_gibs(capa_id, fb_, ext), attr="NASA GIBS / MODIS", name=f"{capa_sel} {fb_:%d/%m/%Y}", overlay=True, opacity=opac, max_native_zoom=9, max_zoom=13)
        lb.add_to(mn)
        SideBySideLayers(layer_left=la, layer_right=lb).add_to(mn)
    if feats_z:
        mapas.contorno(mn, feats_z, "Distritos de la zona", color="#ffffff", peso=0.6)
    mapas.contorno(mn, cont_z, "Límite departamental", color="#fff3b0", peso=1.8)
    if capa_sel.startswith("NDVI"):
        mapas.agregar_leyenda(mn, mapas.legend_categorica("NDVI (aprox.)", [("Alto · vegetación vigorosa", "#1a7a2e"), ("Medio · vegetación moderada", "#a3c44a"),
                                                                             ("Bajo · escasa / estrés", "#e6c35c"), ("Muy bajo · suelo, roca, agua", "#9a6b3a")]))
    mapas.agregar_selector_dpto(mn, cent_n["dep_bounds"], actual=dep if dep != "Todos" else None)
    folium.LayerControl(collapsed=True, position="topright").add_to(mn)
    mapas.ajustar(mn, mapas.bbox(feats_z if feats_z else cont_z))
    mostrar_mapa(mn, 600, f"ndvi_{capa_sel}_{fa_}_{fb_}_{dep}_{prov}_{opac}")
    st.markdown('<div class="insight"><b>Cómo leerlo:</b> el NDVI va de −1 a 1. Valores altos (verde oscuro) indican vegetación densa y vigorosa; valores medios, cobertura moderada o '
                'cultivo en crecimiento o cosecha; valores bajos, suelo desnudo, estrés hídrico o vegetación escasa. Compara la <b>misma época</b> de dos años: '
                'un verdor claramente menor que el año anterior en zonas productoras es una señal de alerta (sequía, déficit hídrico o cambio en la siembra).</div>', unsafe_allow_html=True)
    st.caption("⚠️ El NDVI de MODIS (250 m) refleja **toda** la vegetación del píxel (cultivos, pastos y bosque), no solo el cultivo elegido, y puede verse afectado por nubes. "
               "Es un indicador de contexto, no un diagnóstico por parcela. Las imágenes vienen de NASA GIBS (necesita internet); si la capa sale vacía, la fecha aún no está publicada: elige una anterior.")


# ═════════ TAB 3D (Pydeck) ═════════
def tabla_todos():
    """Valor/producción por distrito y cultivo (todos los cultivos con detalle distrital) para los años y la ubicación elegidos."""
    t = todos_anio(tuple(anios_sel))
    t = t[t.MES <= corte].merge(cargar_ub()[["UBIGEO", "DEPARTAMENTO", "PROVINCIA", "DISTRITO"]], on="UBIGEO", how="left")
    if dep != "Todos": t = t[t.DEPARTAMENTO == dep]
    if prov != "Todos": t = t[t.PROVINCIA == prov]
    if dist != "Todos": t = t[t.DISTRITO == dist]
    return t


def _tab1():
    st.markdown("Vistas **3D con Pydeck (deck.gl)**: complementan los mapas de Folium con columnas, hexágonos y arcos de comercio. "
                "Respetan el cultivo, los años, el mes de corte y la ubicación elegidos.")
    vista3 = st.radio("Vista 3D", ["Columnas 3D", "Polígonos 3D", "Hexágonos de concentración", "Arcos comerciales"], horizontal=True,
                      key="vista3d", label_visibility="collapsed")
    q1, q2, q3 = st.columns(3)
    pitch = q1.slider("Inclinación", 0, 70, 52 if vista3 != "Arcos comerciales" else 30)
    rot = q2.slider("Rotación", -75, 75, 0)
    mh = q3.slider("Exageración de altura", 0.4, 4.0, 1.4, 0.1)
    cent3 = cargar_cent()
    dep_feats = [f for f in cargar_geo("dep")["features"] if f.get("geometry")]
    deck3 = leyenda3 = None
    sub_per = f"ene–{MESES_ABR[corte-1].lower()} · {anios_txt}"
    if vista3 in ("Columnas 3D", "Polígonos 3D"):
        w1, w2 = st.columns([2, 1])
        altura = w1.radio("Altura según", ["Producción (t)", "Valor de la producción (M S/)"], horizontal=True)
        clave = "pr" if altura.startswith("Prod") else "vn"
        nv3 = nivel_efectivo()
        cap3 = preparar_capa(nv3, tabla_territorio(nv3))
        view3 = vista3d.vista(mapas.bbox(cap3["feats"]), pitch, rot)
        if vista3 == "Columnas 3D":
            ancho = w2.slider("Ancho de columnas", 0.4, 3.0, 1.0, 0.1)
            deck3 = vista3d.columnas(cap3["feats"], cap3["esc"], cap3["cent"], nv3, clave, ancho, mh, dep_feats, view3)
        else:
            deck3 = vista3d.poligonos(cap3["feats"], cap3["esc"], clave, mh, nv3, dep_feats, view3)
        leyenda3 = cap3["esc"].legend(f"Color: {metrica}", MET_FMT[MET_COL[metrica]])
        nivel_t = {"dep": "departamento", "prov": "provincia", "dist": "distrito"}[nv3]
        titulo3 = f"{mapas.icono(cultivo)} {altura.split(' (')[0]} · {pretty(cultivo)}"
        sub3 = f"altura = {altura.lower()} · color = {metrica.lower()} · por {nivel_t} · {sub_per}"
        st.caption("La **altura** muestra el tamaño de la producción o el valor y el **color** sigue la métrica elegida en la barra lateral.")
    elif vista3 == "Hexágonos de concentración":
        h0, h1, h2 = st.columns([1.1, 1.5, 1.2])
        metodo = h0.radio("Rejilla", ["H3 (Uber)", "Radio libre"], horizontal=True, help="H3 es un índice de celdas hexagonales jerárquico, estándar en análisis geoespacial.")
        fuente = h1.radio("Datos", ["Cultivo elegido", "Todos los cultivos (valor)"], horizontal=True)
        if metodo.startswith("H3"):
            res_h3 = h2.slider("Resolución H3", 4, 7, 5, help="4 ≈ celdas de 1 770 km²; 5 ≈ 250 km²; 6 ≈ 36 km²; 7 ≈ 5 km².")
            radio_km = 10
        else:
            radio_km = h2.slider("Radio de la celda (km)", 3, 40, 10)
        pts, unidad = None, "t"
        if fuente == "Cultivo elegido":
            if not es_dist:
                st.info("Este cultivo solo tiene detalle departamental en la fuente; elige «Todos los cultivos» o la vista de columnas.")
            else:
                t = per(DG, anios_sel).groupby("UBIGEO").PRODUCCION.sum()
                t = t[(t > 0) & t.index.isin(list(cent3["dist"]))]
                pts = pd.DataFrame({"lon": [cent3["dist"][k][1] for k in t.index], "lat": [cent3["dist"][k][0] for k in t.index], "w": t.round().astype(int).values})
        else:
            tt = tabla_todos().groupby("UBIGEO").PXP.sum()
            tt = tt[(tt > 0) & tt.index.isin(list(cent3["dist"]))]
            pts = pd.DataFrame({"lon": [cent3["dist"][k][1] for k in tt.index], "lat": [cent3["dist"][k][0] for k in tt.index], "w": tt.round().astype(int).values})
            unidad = "miles de S/"
        if pts is not None and len(pts):
            bnd = [[pts.lat.min() - .4, pts.lon.min() - .4], [pts.lat.max() + .4, pts.lon.max() + .4]]
            vw = vista3d.vista(bnd, pitch, rot)
            if metodo.startswith("H3"):
                try:
                    deck3, esc_h3 = vista3d.h3_hexagonos(pts, res_h3, mh, unidad, lambda v_: mapas.Escala(v_, ["#2a0f5c", "#7a1f78", "#c93c4b", "#f58a1f", "#f8d14a", "#fffbd0"], n=6), dep_feats, vw)
                except ImportError:
                    st.warning("Falta la librería `h3` (pip install h3); se usa la rejilla de radio libre.")
                    deck3 = vista3d.hexagonos(pts, radio_km * 1000, mh, unidad, dep_feats, vw)
            else:
                deck3 = vista3d.hexagonos(pts, radio_km * 1000, mh, unidad, dep_feats, vw)
        titulo3 = ("Hexágonos H3" if metodo.startswith("H3") else "Concentración productiva") + (f" · {mapas.icono(cultivo)} {pretty(cultivo)}" if fuente == "Cultivo elegido" else " · todos los cultivos")
        sub3 = f"altura y color = total en cada celda hexagonal ({unidad}) · {sub_per}"
        leyenda3 = ('<div style="background:rgba(255,255,255,.95);border-radius:10px;padding:8px 11px;font:12px sans-serif;color:#26372f"><b>Concentración</b>'
                    '<div style="width:150px;height:10px;margin-top:6px;border-radius:3px;background:linear-gradient(90deg,#2a0f5c,#7a1f78,#c93c4b,#f58a1f,#f8d14a,#fffbd0)"></div>'
                    '<div style="display:flex;justify-content:space-between;width:150px"><span>baja</span><span>alta</span></div></div>')
    else:
        COM3 = cargar_comercio()
        CX3 = COM3[COM3.CULTIVO == cultivo]
        if CX3.empty:
            st.info(f"No hay partidas arancelarias de **{pretty(cultivo)}** en SISCOMEX. Elige un cultivo con comercio exterior (cacao, café, palta, uva, arándano, espárrago, mango, quinua…).")
        else:
            r1, r2 = st.columns(2)
            flujo3 = r1.radio("Flujo", ["Exportaciones", "Importaciones"], horizontal=True, key="flujo3")
            var3 = r2.radio("Variable", ["Peso neto (t)", "Valor FOB (miles US$)"], horizontal=True, key="var3")
            col3 = {"Peso neto (t)": "PESO_T", "Valor FOB (miles US$)": "FOB"}[var3]
            X3 = CX3[CX3.TIPO == flujo3.upper()]
            mx3 = X3[X3.ANIO == anio].MES.max() if (X3.ANIO == anio).any() else None
            corte3 = min(corte, int(mx3)) if mx3 is not None and mx3 == mx3 else corte
            gp3 = X3[X3.ANIO.isin(anios_sel) & (X3.MES <= corte3)].groupby("PAIS")[col3].sum()
            esc_w = mapas.Escala(list(gp3.values), PALETA_ORO, n=5)
            deck3 = vista3d.arcos(gp3, cargar_paises_xy(), flujo3, cargar_geo("world"), esc_w, "t" if col3 == "PESO_T" else "miles US$",
                                  vista3d.vista([[-52, -125], [64, 150]], pitch, rot, w=1100, h=640))
            leyenda3 = esc_w.legend(var3, lambda x: f"{x:,.0f}")
            titulo3 = f"{mapas.icono(cultivo)} {flujo3} de {pretty(cultivo)}"
            sub3 = f"{var3} · ene–{MESES_ABR[corte3-1].lower()} · {anios_txt} · arcos entre el Perú y cada país"
    if deck3 is None:
        if (vista3 != "Arcos comerciales") and not (vista3 == "Hexágonos de concentración" and not es_dist and fuente == "Cultivo elegido"):
            st.warning("Sin datos para la selección.")
    else:
        deck3d(deck3, titulo3, sub3, leyenda3, height=660)
        st.caption("Vista WebGL del componente nativo de Streamlit (no descarga deck.gl de internet). "
                   "Si aun así no se viera, activa «Vistas 3D como HTML» en ⚙️ Ajustes avanzados de la barra lateral.")


# ═════════ TAB 2: COMERCIO ═════════
def _tab2():
    COM = cargar_comercio()
    CX = COM[COM.CULTIVO == cultivo]
    if CX.empty:
        st.info(f"No hay partidas arancelarias de **{pretty(cultivo)}** en SISCOMEX. Elige un cultivo con comercio exterior (p. ej. cacao, café, palta, uva, arándano, espárrago, mango, quinua, papa, arroz…).")
    else:
        cc1, cc2 = st.columns([1, 1])
        flujo = cc1.radio("Flujo", ["Exportaciones", "Importaciones"], horizontal=True)
        mtr = cc2.radio("Variable", ["Peso neto (t)", "Valor FOB (miles US$)", "Valor CIF (miles US$)"] if flujo == "Importaciones" else ["Peso neto (t)", "Valor FOB (miles US$)"], horizontal=True)
        col = {"Peso neto (t)": "PESO_T", "Valor FOB (miles US$)": "FOB", "Valor CIF (miles US$)": "CIF"}[mtr]
        X = CX[CX.TIPO == flujo.upper()]
        mx_mes = X[X.ANIO == anio].MES.max() if (X.ANIO == anio).any() else None
        corte_c = min(corte, int(mx_mes)) if mx_mes == mx_mes and mx_mes is not None else corte
        if mx_mes is not None and mx_mes == mx_mes and corte > mx_mes:
            st.caption(f"Comercio exterior disponible hasta **{MESES_NOM[int(mx_mes)-1]} {anio}**; se acumula hasta ese mes.")
        Xc = X[X.ANIO.isin(anios_sel) & (X.MES <= corte_c)]
        Xp = X[X.ANIO.isin(prev_anios) & (X.MES <= corte_c)]
        tp, tpp = Xc.PESO_T.sum(), Xp.PESO_T.sum()
        tf, tfp = Xc.FOB.sum(), Xp.FOB.sum()
        k1, k2, k3, k4 = st.columns(4)
        kpi(k1, f"{flujo}: valor FOB", fmt_big(tf * 1000, " US$"), "", chip(delta(tf, tfp)) if prev_ok else chip(None), "oro")
        kpi(k2, "Peso neto", fmt(tp, 0), "t", chip(delta(tp, tpp)))
        kpi(k3, "Precio implícito FOB", fmt(tf / tp if tp > 0 else np.nan, 2), "US$/kg", chip(delta(tf / tp if tp else None, tfp / tpp if tpp else None)), "terra")
        kpi(k4, "Mercados de destino" if flujo == "Exportaciones" else "Países de origen", fmt(int((Xc.groupby("PAIS")[col].sum() > 0).sum()), 0), "países", "", "verde")
        st.write("")
        mc1, mc2 = st.columns([1.5, 1])
        with mc1:
            titulo_graf(f"{flujo} · {mtr} · Ene–{MESES_ABR[corte_c-1]} · {anios_txt}")
            xy = cargar_paises_xy()
            gp = Xc.groupby("PAIS")[col].sum()
            gp = gp[gp > 0]
            wm = mapas.base_map(f"{flujo} de {pretty(cultivo)}", f"{mtr} · ene–{MESES_ABR[corte_c-1].lower()} · {anios_txt}")
            wm.options["minZoom"] = 2
            cmw = mapas.Escala(list(gp.values), PALETA_ORO, n=5)
            keyval = {xy[p]["key"]: (p, v) for p, v in gp.items() if p in xy and xy[p]["key"]}
            tot = gp.sum()
            fe = []
            for f in cargar_geo("world")["features"]:
                kk = f["properties"]["key"]
                if kk in keyval:
                    p, v = keyval[kk]
                    fe.append({"type": "Feature", "geometry": f["geometry"], "properties": {"pais": bonito(p), "v": float(v), "txt": f"{v:,.1f}", "pct": f"{v/tot*100:,.1f}%"}})
            if fe:
                folium.GeoJson({"type": "FeatureCollection", "features": fe}, style_function=lambda f: {"fillColor": cmw.color(f["properties"]["v"]), "color": "#fff", "weight": .6, "fillOpacity": .88},
                               highlight_function=lambda f: {"weight": 2, "color": "#0E3B2E"},
                               tooltip=folium.GeoJsonTooltip(fields=["pais", "txt", "pct"], aliases=["País", mtr, "% del total"], sticky=True)).add_to(wm)
            # burbujas para territorios sin polígono + flujos desde Perú para el top 10
            for p, v in gp.items():
                if p in xy and not xy[p]["key"]:
                    folium.CircleMarker([xy[p]["lat"], xy[p]["lon"]], radius=5 + 12 * math.sqrt(v / gp.max()), color="#7a3b1d", weight=1,
                                        fill=True, fill_color=ORO, fill_opacity=.85, tooltip=f"{bonito(p)}: {v:,.1f}").add_to(wm)
            peru = (-9.2, -75.0)
            for p, v in gp.sort_values(ascending=False).head(10).items():
                if p in xy and p != "PERU":
                    la, lo = xy[p]["lat"], xy[p]["lon"]
                    mid = ((peru[0] + la) / 2 + 0.22 * abs(lo - peru[1]) ** 0.9 * (1 if la > -50 else 0), (peru[1] + lo) / 2)
                    pts = [((1 - t) ** 2 * peru[0] + 2 * (1 - t) * t * mid[0] + t ** 2 * la, (1 - t) ** 2 * peru[1] + 2 * (1 - t) * t * mid[1] + t ** 2 * lo) for t in np.linspace(0, 1, 30)]
                    folium.PolyLine(pts, color=TERRA, weight=1 + 5 * v / gp.max(), opacity=.55, tooltip=f"{bonito(p)}: {v:,.1f}").add_to(wm)
            folium.Marker(peru, icon=folium.DivIcon(html='<div style="font-size:22px">📍</div>'), tooltip="Perú").add_to(wm)
            mapas.agregar_leyenda(wm, cmw.legend(mtr, lambda x: f"{x:,.0f}"))
            folium.LayerControl(collapsed=True, position="topright").add_to(wm)
            mapas.ajustar(wm, [[-48, -125], [62, 150]])
            vista_c = st.radio("Vista del mapa", ["2D (Folium)", "3D con arcos (Pydeck)"], horizontal=True, key="vista_com", label_visibility="collapsed")
            if vista_c.startswith("2D"):
                mostrar_mapa(wm, 540, f"wm_{cultivo}_{flujo}_{col}_{anios_txt}_{corte_c}")
            else:
                deck_c = vista3d.arcos(gp, xy, flujo, cargar_geo("world"), cmw, "t" if col == "PESO_T" else "miles US$", vista3d.vista([[-52, -125], [64, 150]], 30, 0, w=1100, h=640))
                if deck_c is None:
                    st.info("Sin datos para dibujar los arcos.")
                else:
                    deck3d(deck_c, f"{mapas.icono(cultivo)} {flujo} de {pretty(cultivo)}", f"{mtr} · ene–{MESES_ABR[corte_c-1].lower()} · {anios_txt}",
                           cmw.legend(mtr, lambda x: f"{x:,.0f}"), height=620)
                    st.caption("Vista 3D con WebGL (componente nativo de Streamlit). Clic derecho o Ctrl + arrastrar para girar.")
            if "ZONAS FRANCAS DEL PERU" in Xc.PAIS.values:
                zf = Xc[Xc.PAIS == "ZONAS FRANCAS DEL PERU"][col].sum()
                if zf > 0: st.caption(f"Además, {zf:,.1f} ({mtr}) corresponden a Zonas Francas del Perú (sin ubicación en el mapa).")
        with mc2:
            titulo_graf("Principales destinos" if flujo == "Exportaciones" else "Principales orígenes")
            tp10 = gp.sort_values(ascending=False).head(10).iloc[::-1]
            fig = go.Figure(go.Bar(x=tp10.values, y=[bonito(s) for s in tp10.index], orientation="h", marker_color=ORO,
                                   text=[f"{v/tot*100:,.0f}%" for v in tp10.values], textposition="outside", cliponaxis=False))
            style(fig, 500, False); fig.update_layout(margin=dict(l=8, r=40, t=10, b=8)); fig.update_xaxes(title=mtr)
            pc(fig)
        s1, s2 = st.columns(2)
        ser = X[X.MES <= corte_c].groupby("ANIO")[["PESO_T", "FOB", "CIF"]].sum()
        ser = ser[ser.index >= 2015]
        with s1:
            titulo_graf(f"Evolución {flujo.lower()} · acumulado Ene–{MESES_ABR[corte_c-1]}")
            fig = make_subplots(specs=[[{"secondary_y": True}]])
            fig.add_bar(x=ser.index, y=ser[col], marker_color=[ORO if y in anios_sel else "#9fd3b0" for y in ser.index], name=mtr, secondary_y=False)
            fig.add_scatter(x=ser.index, y=ser.FOB / ser.PESO_T.replace(0, np.nan), mode="lines+markers", name="Precio FOB (US$/kg)", line=dict(color=TERRA, width=3), secondary_y=True)
            style(fig, 360); fig.update_xaxes(dtick=1); fig.update_yaxes(title_text=mtr, secondary_y=False); fig.update_yaxes(title_text="US$/kg", secondary_y=True, showgrid=False)
            pc(fig)
        with s2:
            titulo_graf("Estacionalidad del comercio (mensual)")
            ys_m = anios_sel if len(anios_sel) > 1 else [prev, anio]
            mensual = X[X.ANIO.isin(ys_m)].groupby(["ANIO", "MES"])[col].sum().unstack(0)
            fig = go.Figure()
            for i, y in enumerate(ys_m):
                if y in mensual.columns:
                    colr = ORO if (len(ys_m) == 2 and y == prev) else mapas.lerp_color(["#b9dfb0", "#3fa66b", "#0b3d2c"], i / max(len(ys_m) - 1, 1))
                    fig.add_scatter(x=[MESES_ABR[m - 1] for m in mensual.index], y=mensual[y], mode="lines+markers", name=str(y), line=dict(color=colr, width=3))
            style(fig, 360); fig.update_yaxes(title=mtr)
            pc(fig)
        if flujo == "Importaciones" or True:
            bal = COM[COM.CULTIVO == cultivo]
            b = bal[bal.MES <= corte_c].groupby(["ANIO", "TIPO"]).FOB.sum().unstack(fill_value=0)
            if {"EXPORTACIONES", "IMPORTACIONES"} <= set(b.columns):
                titulo_graf("Balanza comercial del cultivo (FOB, miles US$)")
                fig = go.Figure()
                fig.add_bar(x=b.index, y=b.EXPORTACIONES, name="Exportaciones", marker_color=HOJA)
                fig.add_bar(x=b.index, y=-b.IMPORTACIONES, name="Importaciones (−)", marker_color=TERRA)
                fig.add_scatter(x=b.index, y=b.EXPORTACIONES - b.IMPORTACIONES, name="Saldo", mode="lines+markers", line=dict(color="#222", width=2))
                style(fig, 320); fig.update_layout(barmode="relative"); fig.update_xaxes(dtick=1)
                pc(fig)
        st.caption("Unidades según la fuente: valores FOB/CIF en miles de US$ y peso neto en toneladas. Las partidas arancelarias se asignan al cultivo por capítulo/partida (ver nota metodológica).")

# ═════════ TAB 3: PRECIOS Y VBP ═════════
def _tab3():
    p1, p2 = st.columns(2)
    # Producción + precio chacra anual
    full = DG.copy()
    an = full.groupby("ANIO").agg(PRODUCCION=("PRODUCCION", "sum"), PXP=("PXP", "sum"), PRODP=("PRODP", "sum"))
    an["precio"] = an.PXP / an.PRODP.replace(0, np.nan)
    an = an[an.index >= 2016]
    with p1:
        titulo_graf("Producción anual y precio en chacra")
        fig = make_subplots(specs=[[{"secondary_y": True}]])
        fig.add_bar(x=an.index, y=an.PRODUCCION, marker_color=["#9fd3b0" if not (y == ult_anio and ult_mes < 12) else "#cfe6bf" for y in an.index], name="Producción (t)",
                    text=[fmt_big(v) for v in an.PRODUCCION], textposition="outside", cliponaxis=False, secondary_y=False)
        fig.add_scatter(x=an.index, y=an.precio, mode="lines+markers", name="Precio chacra (S/kg)", line=dict(color=TERRA, width=3), secondary_y=True)
        style(fig, 380); fig.update_xaxes(dtick=1); fig.update_yaxes(title_text="t", secondary_y=False); fig.update_yaxes(title_text="S/ por kg", secondary_y=True, showgrid=False)
        pc(fig); st.caption(f"{ult_anio} es un año parcial (hasta {MESES_NOM[ult_mes-1]}).")
    with p2:
        titulo_graf("Precio en chacra vs precio mayorista")
        S = cargar_sisap()
        SC = S[S.CULTIVO == cultivo]
        if SC.empty:
            st.info("SISAP no registra precios mayoristas para este cultivo.")
        else:
            vars_ = ["Promedio de variedades"] + sorted(SC.VARIEDAD.unique())
            vsel = st.selectbox("Variedad mayorista", vars_, label_visibility="collapsed")
            sm = (SC if vsel == vars_[0] else SC[SC.VARIEDAD == vsel]).groupby("ANIO").PRECIO_KG.mean()
            fig = go.Figure()
            fig.add_scatter(x=an.index, y=an.precio, name="Precio chacra", mode="lines+markers", line=dict(color=HOJA, width=3))
            fig.add_scatter(x=sm.index, y=sm.values, name="Precio mayorista (SISAP)", mode="lines+markers", line=dict(color=ORO, width=3))
            style(fig, 340); fig.update_yaxes(title="S/ por kg"); fig.update_xaxes(dtick=1)
            pc(fig)
            comp = pd.concat([an.precio.rename("c"), sm.rename("m")], axis=1).dropna()
            if len(comp):
                last = comp.iloc[-1]
                st.caption(f"En {int(comp.index[-1])}, el mayorista fue {last.m:,.2f} S/kg vs {last.c:,.2f} S/kg en chacra: margen de comercialización de {(last.m/last.c-1)*100:,.0f}%.")
    st.markdown("---")
    # VBP
    V = cargar_vbp()
    VC = V[(V.CULTIVO == cultivo) & (V.TIPO == "AGRÍCOLA")]
    if VC.empty:
        st.info("Este cultivo no figura en la base de Valor Bruto de la Producción (VBP).")
    else:
        VCg = VC if dep == "Todos" else VC[VC.DEPARTAMENTO == dep]
        VT = V[(V.TIPO == "AGRÍCOLA") & (V.MESN <= corte)]
        vy = VCg[VCg.MESN <= corte].groupby("ANIO").VBP.sum()
        nat = VT.groupby("ANIO").VBP.sum()
        vk = vy[vy.index.isin(anios_sel)].sum()
        vk_prev = vy[vy.index.isin(prev_anios)].sum() if prev_ok else None
        nat_sel = nat[nat.index.isin(anios_sel)].sum()
        q1, q2, q3 = st.columns(3)
        kpi(q1, f"VBP Ene–{MESES_ABR[corte-1]} · {anios_txt}" + (f" · {bonito(dep)}" if dep != "Todos" else ""), fmt(vk, 1), "millones S/", chip(delta(vk, vk_prev)), "oro")
        kpi(q2, "Participación en el VBP agrícola nacional", fmt(vk / nat_sel * 100 if nat_sel else np.nan, 2), "%", '<span class="nd">VBP del cultivo / VBP agrícola total</span>', "verde")
        rk = VT[VT.ANIO.isin(anios_sel)].groupby("CULTIVO").VBP.sum().rank(ascending=False)
        kpi(q3, "Posición entre cultivos (VBP)", f"#{int(rk.get(cultivo, 0))}" if cultivo in rk.index else "N/D", f"de {len(rk)}", "", "verde")
        st.write("")
        v1, v2 = st.columns(2)
        with v1:
            titulo_graf(f"VBP acumulado Ene–{MESES_ABR[corte-1]} (millones S/)")
            vv = vy[vy.index >= 2010]
            fig = make_subplots(specs=[[{"secondary_y": True}]])
            fig.add_bar(x=vv.index, y=vv.values, marker_color=[ORO if y in anios_sel else HOJA for y in vv.index], name="VBP", secondary_y=False)
            sh = (vv / nat.reindex(vv.index) * 100)
            fig.add_scatter(x=sh.index, y=sh.values, name="% del VBP agrícola", mode="lines+markers", line=dict(color=TERRA, width=3), secondary_y=True)
            style(fig, 360); fig.update_yaxes(title_text="millones S/", secondary_y=False); fig.update_yaxes(title_text="%", secondary_y=True, showgrid=False)
            pc(fig)
        with v2:
            titulo_graf(f"VBP por departamento · Ene–{MESES_ABR[corte-1]} · {anios_txt}")
            vd = VC[VC.ANIO.isin(anios_sel) & (VC.MESN <= corte)].groupby("DEPARTAMENTO").VBP.sum().sort_values().tail(12)
            fig = go.Figure(go.Bar(x=vd.values, y=[bonito(x) for x in vd.index], orientation="h", marker_color=VERDE2,
                                   text=[f"{v:,.1f}" for v in vd.values], textposition="outside", cliponaxis=False))
            style(fig, 360, False); fig.update_layout(margin=dict(l=8, r=40, t=10, b=8)); fig.update_xaxes(title="millones S/")
            pc(fig)
        st.caption("VBP = producción × precio en chacra, en millones de soles corrientes, según la base DATA_VBP.")

# ═════════ TAB 4: COMPARADOR ═════════
def _tab7():
    st.markdown("Compara hasta 5 cultivos en el período acumulado **Ene–" + MESES_ABR[corte - 1] + "**.")
    cmp_def = [c for c in [cultivo, "PALTA", "UVA", "ARANDANO", "CAFE"] if c in CAT.cultivo.values][:4]
    sel = st.multiselect("Cultivos", CAT.cultivo.tolist(), default=cmp_def, max_selections=5, format_func=lambda c: f"{mapas.icono(c)} {pretty(c)}")
    mt = st.radio("Indicador", ["Producción (t)", "Precio chacra (S/kg)", "VBP (millones S/)", "Exportaciones FOB (miles US$)"], horizontal=True)
    base100 = st.toggle("Índice base 100 (primer año disponible)", value=True)
    series = {}
    for c in sel:
        r = CAT[CAT.cultivo == c].iloc[0]
        if mt in ("Producción (t)", "Precio chacra (S/kg)"):
            d = cargar_cultivo(r.slug, r.nivel)
            d = d[(d.MES <= corte) & (d.ANIO >= 2016)]
            g = d.groupby("ANIO")[["PRODUCCION", "PXP", "PRODP"]].sum()
            series[c] = g.PRODUCCION if mt.startswith("Prod") else g.PXP / g.PRODP.replace(0, np.nan)
        elif mt.startswith("VBP"):
            vv = cargar_vbp(); vv = vv[(vv.CULTIVO == c) & (vv.TIPO == "AGRÍCOLA") & (vv.MESN <= corte) & (vv.ANIO >= 2016)]
            series[c] = vv.groupby("ANIO").VBP.sum()
        else:
            cx_ = cargar_comercio(); cx_ = cx_[(cx_.CULTIVO == c) & (cx_.TIPO == "EXPORTACIONES") & (cx_.MES <= corte)]
            series[c] = cx_.groupby("ANIO").FOB.sum()
    SER = pd.DataFrame(series).dropna(how="all")
    SER = SER[[c for c in SER.columns if SER[c].notna().any()]]
    if SER.empty:
        st.warning("Sin datos para la selección.")
    else:
        P = SER.copy()
        if base100:
            P = SER.apply(lambda s: s / s.dropna().iloc[0] * 100 if s.dropna().iloc[0] else s)
        fig = go.Figure()
        colores = [HOJA, ORO, TERRA, VERDE2, "#5b6fb5"]
        for i, c in enumerate(P.columns):
            fig.add_scatter(x=P.index, y=P[c], mode="lines+markers", name=pretty(c), line=dict(color=colores[i % 5], width=3))
        style(fig, 430); fig.update_xaxes(dtick=1); fig.update_yaxes(title="Índice (base 100)" if base100 else mt)
        pc(fig)
        crec = []
        for c in SER.columns:
            s = SER[c].dropna()
            if len(s) > 1 and s.iloc[0] > 0:
                n = len(s) - 1
                crec.append({"Cultivo": pretty(c), f"Último año ({int(s.index[-1])})": s.iloc[-1], "Crec. promedio anual (TCAC %)": ((s.iloc[-1] / s.iloc[0]) ** (1 / n) - 1) * 100,
                             "Variación último año %": (s.iloc[-1] / s.iloc[-2] - 1) * 100 if len(s) > 1 and s.iloc[-2] else np.nan})
        if crec:
            tabla(pd.DataFrame(crec), hide_index=True, column_config={"Crec. promedio anual (TCAC %)": st.column_config.NumberColumn(format="%+.1f%%"),
                                                                       "Variación último año %": st.column_config.NumberColumn(format="%+.1f%%")})



# ═════════════════════════════════ PÁGINAS ═════════════════════════════════
def nota_interp(t, icono="💡"):
    if t:
        st.markdown(f'<div class="insight">{icono} {md2html(t)}</div>', unsafe_allow_html=True)


def _seccion(opciones, clave):
    """Selector de subsección: solo se ejecuta (y calcula) la que está elegida."""
    sel = st.segmented_control("Sección", opciones, default=opciones[0], key=clave, label_visibility="collapsed")
    return sel or opciones[0]


@contextlib.contextmanager
def usar_periodo(ys):
    """Cambia temporalmente el período analizado (para comparar dos períodos con las mismas funciones)."""
    g = globals()
    claves = ["anios_sel", "anio", "anios_txt", "span", "prev_anios", "prev_txt", "prev", "prev_ok", "anios_comp", "anio_incompleto"]
    guardado = {k: g[k] for k in claves}
    ys = sorted(ys)
    g["anios_sel"], g["anio"], g["anios_txt"] = ys, ys[-1], txt_anios(ys)
    g["span"] = ys[-1] - ys[0] + 1
    g["prev_anios"] = [y - g["span"] for y in ys]
    g["prev_txt"], g["prev"], g["prev_ok"] = txt_anios(g["prev_anios"]), ys[-1] - 1, min(g["prev_anios"]) >= 2016
    g["anios_comp"] = [y for y in ys if not (y == ult_anio and ult_mes < 12)]
    g["anio_incompleto"] = len(g["anios_comp"]) == 0
    try:
        yield
    finally:
        g.update(guardado)


def manejar_clic(res, nv, clave_mapa):
    """Un clic en un territorio del mapa lo convierte en el filtro de ubicación."""
    f = (res or {}).get("last_active_drawing")
    if not f:
        return
    k = (f.get("properties") or {}).get("k")
    if not k:
        return
    token = f"{clave_mapa}:{k}"
    if st.session_state.get("_ultimo_clic") == token:
        return
    st.session_state["_ultimo_clic"] = token
    ub = cargar_ub()
    try:
        if nv == "dep":
            nuevo = {"f_dep": k, "f_prov": "Todos", "f_dist": "Todos"}
        elif nv == "prov":
            r0 = ub[ub.UBIGEO.str[:4] == k].iloc[0]
            nuevo = {"f_dep": r0.DEPARTAMENTO, "f_prov": r0.PROVINCIA, "f_dist": "Todos"}
        else:
            r0 = ub[ub.UBIGEO == k].iloc[0]
            nuevo = {"f_dep": r0.DEPARTAMENTO, "f_prov": r0.PROVINCIA, "f_dist": r0.DISTRITO}
    except Exception:  # noqa: BLE001
        return
    st.session_state["_ir_a"] = nuevo
    st.rerun()


def migas():
    """Ruta de navegación (Perú › departamento › provincia) para volver atrás con un clic."""
    if dep == "Todos":
        return
    c = st.columns([1, 1.6, 1.6, 4])
    c[0].button("🇵🇪 Perú", key="mg0", on_click=_pop, args=("f_dep", "f_prov", "f_dist"))
    c[1].button(bonito(dep), key="mg1", on_click=_pop, args=("f_prov", "f_dist"), disabled=(prov == "Todos"))
    if prov != "Todos":
        c[2].button(bonito(prov), key="mg2", on_click=_pop, args=("f_dist",), disabled=(dist == "Todos"))


def comparar_anios():
    if not prev_ok:
        st.info("No hay un período anterior comparable con esta selección (la serie inicia en 2015). Elige años posteriores en la barra lateral.")
        return
    if metrica == "Variación % vs año anterior":
        st.info("Para comparar dos períodos elige otra métrica (Producción, Valor, Rendimiento, Precio o Cosecha) en la vista «Mapa».")
        return
    nv = nivel_efectivo()
    mcol = MET_COL[metrica]
    migas()
    G_c = tabla_territorio(nv)
    G_c["Territorio"] = nombre_territorio(G_c.K, nv if es_dist else "dep")
    p_anios, per_c, per_p = list(prev_anios), anios_txt, prev_txt
    with usar_periodo(p_anios):
        G_p = tabla_territorio(nv)
        G_p["Territorio"] = nombre_territorio(G_p.K, nv if es_dist else "dep")
    esc = mapas.Escala(list(G_c[mcol]) + list(G_p[mcol]), PAL_REND if mcol in ("rend", "precio") else PALETA_VERDE)
    st.caption(f"Los dos mapas usan **la misma escala de color** para que se puedan comparar. Métrica: **{metrica}**.")
    c1, c2 = st.columns(2)
    with c1:
        titulo_graf(f"Antes: {per_p}")
        with usar_periodo(p_anios):
            m1, _ = mapa_peru(nv, G_p, False, False, esc_ext=esc)
        mostrar_mapa(m1, 520, f"cmp1_{per_p}_{corte}_{dep}_{prov}_{dist}_{cultivo}_{nv}_{metrica}")
    with c2:
        titulo_graf(f"Ahora: {per_c}")
        m2, _ = mapa_peru(nv, G_c, False, False, esc_ext=esc)
        mostrar_mapa(m2, 520, f"cmp2_{per_c}_{corte}_{dep}_{prov}_{dist}_{cultivo}_{nv}_{metrica}")
    nota_interp("**Qué cambió:** " + AN.texto_comparacion(G_c, G_p, per_c, per_p))


def ficha_competitividad():
    titulo_graf("📊 Ficha de competitividad")
    d = {}
    cerrados = [y for y in sorted(DF.ANIO.unique()) if y >= 2016 and not (y == ult_anio and ult_mes < 12)]
    an_nac = DF[DF.ANIO.isin(cerrados)].groupby("ANIO").PRODUCCION.sum()
    d["cagr_prod"] = AN.cagr(an_nac)
    pa = DF[DF.ANIO.isin(cerrados)].groupby("ANIO").agg(pxp=("PXP", "sum"), prp=("PRODP", "sum"))
    pa = (pa.pxp / pa.prp.where(pa.prp > 0)).dropna().tail(8)
    if len(pa) >= 4 and pa.mean() > 0:
        d["cv_precio"] = float(pa.std() / pa.mean() * 100)
    COMc = cargar_comercio()
    X = COMc[(COMc.CULTIVO == cultivo) & (COMc.TIPO == "EXPORTACIONES")]
    if len(X):
        mxm = X[X.ANIO == anio].MES.max()
        cc = min(corte, int(mxm)) if mxm == mxm else corte
        Xc = X[X.ANIO.isin(anios_sel) & (X.MES <= cc)]
        d["exp_t"], d["prod_t"] = float(Xc.PESO_T.sum()), float(cur_nac["prod"])
        gp = Xc.groupby("PAIS").FOB.sum()
        if gp.sum() > 0:
            d["hhi"] = AN.hhi(gp.values)
            d["top_destino"] = (bonito(gp.idxmax()), float(gp.max() / gp.sum() * 100))
        ye = X.groupby("ANIO").agg(m=("MES", "nunique"), v=("FOB", "sum"))
        d["cagr_exp"] = AN.cagr(ye[ye.m >= 12].v)
    SAP = cargar_sisap()
    SC = SAP[SAP.CULTIVO == cultivo]
    if len(SC):
        ym = int(SC.ANIO.max())
        pm = float(SC[SC.ANIO == ym].PRECIO_KG.mean())
        pc_ = DF[DF.ANIO == ym]
        if pc_.PRODP.sum() > 0 and pm > 0:
            d["margen"] = (pm / (pc_.PXP.sum() / pc_.PRODP.sum()) - 1) * 100
    tarjetas = AN.indicadores_competitividad(d)
    if not tarjetas:
        st.info("Este cultivo no tiene suficiente información (comercio, precios o historia) para calcular indicadores de competitividad.")
        return
    cols = st.columns(3)
    for i, t in enumerate(tarjetas):
        cols[i % 3].markdown(f'<div class="comp {t["estado"]}"><div class="t">{t["nombre"]}</div><div class="v">{t["valor"]}</div><div class="i">{t["info"]}</div></div>', unsafe_allow_html=True)
        if i % 3 == 2:
            st.write("")
    st.caption("Semáforo: 🟢 favorable · 🟡 vigilar · 🔴 riesgo. Los indicadores sin color son descriptivos. Umbrales editables en `analitica.py`.")


def pag_resumen():
    encabezado()
    st.caption("Ejemplos rápidos")
    b1, b2, b3, _ = st.columns([1, 1, 1, 2])
    b1.button("🥑 Palta · La Libertad", on_click=_ir, args=("PALTA", "LA LIBERTAD"), use_container_width=True)
    b2.button("🍫 Cacao · San Martín", on_click=_ir, args=("CACAO", "SAN MARTIN"), use_container_width=True)
    b3.button("☕ Café · todo el Perú", on_click=_ir, args=("CAFE", "Todos"), use_container_width=True)
    bloque_kpis()
    st.write("")
    bloque_interpretacion()
    st.write("")
    ficha_competitividad()


def pag_territorio():
    encabezado()
    v = _seccion(["Mapa", "Comparar años", "Evolución"], "vista_terr")
    if v != "Evolución":
        st.segmented_control("Métrica", METRICAS, format_func=lambda m_: METRICAS_CORTAS[m_], default="Producción (t)", key="metrica", label_visibility="collapsed")
    if v == "Mapa":
        _tab0()
    elif v == "Comparar años":
        comparar_anios()
    else:
        _tab0b()


def pag_comercio():
    encabezado()
    v = _seccion(["Comercio exterior", "Precios y VBP"], "vista_com_sec")
    _tab2() if v == "Comercio exterior" else _tab3()


def pag_proyeccion():
    encabezado()
    v = _seccion(["Proyección", "Alertas"], "vista_proy")
    _tab4() if v == "Proyección" else _tab5()


def lab_mapas():
    st.markdown("Mapas que muestran **todos los cultivos con detalle distrital** a la vez (no dependen del cultivo elegido; sí del período y la ubicación).")
    tipo = st.radio("Tipo de mapa", ["Cultivo principal", "Burbujas por cultivo", "Clusters de registros", "Mapa de calor"], horizontal=True, key="tipo_lab", label_visibility="collapsed")
    mp = mapa_multi(tipo)
    if mp is None:
        st.warning("Sin datos para la selección.")
    else:
        mostrar_mapa(mp, 600, f"lab_{tipo}_{anios_txt}_{corte}_{dep}_{prov}_{dist}")
        st.caption("Valor = producción × precio en chacra. Los clusters se limitan a los 2 500 registros de mayor valor a nivel nacional.")


def pag_lab():
    encabezado()
    st.caption("Funciones avanzadas y experimentales: pueden requerir internet o aceleración gráfica del navegador.")
    v = _seccion(["Vista 3D", "Mapas avanzados", "Satélite NDVI", "Comparador"], "vista_lab")
    {"Vista 3D": _tab1, "Mapas avanzados": lab_mapas, "Satélite NDVI": _tab6, "Comparador": _tab7}[v]()


def pag_datos():
    st.markdown("## 🗄️ Datos y actualización")
    f = MANIFIESTO.get("fuentes", {})
    nombres = {"sisagri": "SISAGRI · producción", "otros": "Otros cultivos", "siscomex": "SISCOMEX · comercio", "vbp": "VBP · valor bruto", "sisap": "SISAP · mayoristas"}
    cols = st.columns(5)
    for c, (k, n) in zip(cols, nombres.items()):
        kpi(c, n, f.get(k, {}).get("hasta") or "—", "", f"{f.get(k, {}).get('filas', 0):,} filas · {f.get(k, {}).get('nivel', '')}", "verde")
    st.caption(f"Última actualización: **{MANIFIESTO.get('actualizado', '—')}** · versión de datos `{VERSION}` · {MANIFIESTO.get('cultivos', '—')} cultivos.")

    titulo_graf("¿Qué cambió en la última carga?")
    ul = MANIFIESTO.get("ultima_carga", {})
    if ul:
        filas = [{"Fuente": nombres.get(k, k), "Archivo": v.get("archivo"), "Filas leídas": v.get("filas_leidas"),
                  "Períodos nuevos": ", ".join(v.get("periodos_nuevos", [])[-8:]) + (" …" if len(v.get("periodos_nuevos", [])) > 8 else "") or "—",
                  "Períodos reemplazados": len(v.get("periodos_reemplazados", []))} for k, v in ul.items()]
        tabla(pd.DataFrame(filas), hide_index=True)
    else:
        st.info("Aún no hay una carga registrada.")

    titulo_graf("Calidad de los datos")
    q1, q2 = st.columns(2)
    with q1:
        falt = {nombres.get(k, k): v.get("meses_faltantes", []) for k, v in f.items() if v.get("meses_faltantes")}
        if falt:
            for k, v in falt.items():
                st.warning(f"**{k}**: faltan {len(v)} mes(es) dentro de su rango: {', '.join(v[:12])}{' …' if len(v) > 12 else ''}")
        else:
            st.success("Sin meses faltantes dentro del rango de cada fuente.")
    with q2:
        adv = MANIFIESTO.get("advertencias", [])
        if adv:
            for a_ in adv:
                st.info(a_)
        else:
            st.success("La última carga no generó avisos.")

    titulo_graf("Cómo actualizar los datos")
    st.markdown("1. Copia los archivos nuevos (los mismos Excel o CSV, con las mismas columnas) en la carpeta **`entrada/`**.\n"
                "2. Ejecuta en una terminal:")
    st.code("python actualizar.py", language="bash")
    st.markdown("El script **valida las columnas**, convierte los datos a Parquet y **reemplaza los períodos que vienen en los archivos** (sin duplicar). "
                "Si falta una columna, se detiene sin modificar nada. Al abrir la app, todo se recalcula con la nueva versión. "
                "Para empezar de cero usa `python actualizar.py --reconstruir`.")
    hist = MANIFIESTO.get("historial", [])
    if hist:
        with st.expander("Historial de cargas"):
            tabla(pd.DataFrame([{"Fecha": h.get("fecha"), "Fuentes": ", ".join(k for k in h if k in nombres)} for h in hist[::-1]]), hide_index=True)

    titulo_graf(f"Descargar datos de {pretty(cultivo)} ({geo_txt})")
    mens = DG.groupby(["ANIO", "MES"]).agg(PRODUCCION_t=("PRODUCCION", "sum"), COSECHA_ha=("COSECHA", "sum"), SIEMBRA_ha=("SIEMBRA", "sum"),
                                           VERDE_ACTUAL_ha=("VERDE_ACTUAL", "sum"), PXP=("PXP", "sum"), PRODP=("PRODP", "sum")).reset_index()
    mens["PRECIO_CHACRA_S_kg"] = mens.PXP / mens.PRODP.replace(0, np.nan)
    mens = mens.drop(columns=["PXP", "PRODP"])
    tabla(mens, hide_index=True, height=260)
    nv_d = nivel_efectivo()
    T_ = tabla_territorio(nv_d)
    T_["Territorio"] = nombre_territorio(T_.K, nv_d if es_dist else "dep")
    T_ = T_[["Territorio", "PRODUCCION", "part", "var", "COSECHA", "rend", "precio", "SIEMBRA"]]
    T_.columns = ["Territorio", "Producción (t)", "% del área", "Var. % vs período ant.", "Cosecha (ha)", "Rend. (t/ha)", "Precio chacra (S/kg)", "Siembra (ha)"]
    CXd = cargar_comercio()
    CXd = CXd[CXd.CULTIVO == cultivo]
    Vd = cargar_vbp()
    Vd = Vd[Vd.CULTIVO == cultivo]
    buf = io.BytesIO()
    with pd.ExcelWriter(buf, engine="openpyxl") as xw:
        mens.to_excel(xw, sheet_name="Serie_mensual", index=False)
        T_.to_excel(xw, sheet_name="Territorios_periodo", index=False)
        if not CXd.empty: CXd.to_excel(xw, sheet_name="Comercio_exterior", index=False)
        if not Vd.empty: Vd.to_excel(xw, sheet_name="VBP", index=False)
    d1, d2 = st.columns(2)
    d1.download_button("⬇️ Descargar Excel", buf.getvalue(), file_name=f"perfil_{info.slug}_{anios_txt}.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")
    d2.download_button("⬇️ Descargar CSV (serie mensual)", mens.to_csv(index=False).encode("utf-8-sig"), file_name=f"serie_{info.slug}.csv", mime="text/csv")

    with st.expander("ℹ️ Cómo funciona: notas metodológicas"):
        st.markdown(f"""
- **Producción, siembra, cosecha, superficie y precio en chacra**: SISAGRI (mensual, distrital). Las variedades se agrupan por cultivo. Los registros múltiples de un mismo distrito-mes se suman.
- **Precio en chacra** = promedio ponderado por producción (S/ por kg). **Rendimiento** = producción ÷ superficie cosechada del período.
- **Cosecha y rendimiento** se muestran como N/D en el año en curso (se consolidan al cierre). Con varios años, se calculan solo con años cerrados.
- **Superficie instalada** = área «verde actual» al último mes del acumulado (es un stock, no se suma entre meses).
- **Variaciones** comparan el mismo período enero–mes del bloque anterior de igual duración. 2015 se excluye (la serie inicia en febrero).
- **Arándano, caña de azúcar (azúcar/etanol), palma aceitera y frijol loctao**: solo detalle departamental (archivo *Otros cultivos*).
- **Comercio exterior**: SISCOMEX, partidas arancelarias asignadas por cultivo (`config/cultivos.json`). FOB/CIF en miles de US$; peso neto en toneladas.
- **Precio mayorista**: SISAP (promedio anual por variedad). **VBP**: DATA_VBP en millones de S/.
- **Proyección**: suavizamiento exponencial (ETS) sobre el logaritmo de la serie mensual; rango del 80% por simulación; validado en varios años.
- **Alertas**: caídas porcentuales frente al bloque anterior; los umbrales los define el usuario.
- **Permanente/transitorio**: criterio propio, editable en `config/cultivos.json`.
- **Número de productores**: no está en las fuentes entregadas; se muestra «distritos productores».
""")


# ═════════════════════════════════ NAVEGACIÓN ═════════════════════════════════
import os  # noqa: E402

_ini = os.environ.get("PERFIL_PAGINA", "resumen")
_PAG = [("resumen", pag_resumen, "Resumen", "🏠"), ("territorio", pag_territorio, "Territorio", "📍"), ("comercio", pag_comercio, "Comercio y precios", "🌎"),
        ("proyeccion", pag_proyeccion, "Proyección y alertas", "🔮"), ("datos", pag_datos, "Datos", "🗄️"), ("laboratorio", pag_lab, "Laboratorio", "🧪")]
_paginas = [st.Page(fn, title=t, icon=ic, url_path=u, default=(u == _ini)) for u, fn, t, ic in _PAG]
try:
    _pg = st.navigation(_paginas, position="top")
except TypeError:
    _pg = st.navigation(_paginas)
_pg.run()
