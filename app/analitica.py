"""Analítica de la app (sin dependencias de Streamlit): pronóstico, validación, alertas e interpretación automática."""
import math
import warnings

import numpy as np
import pandas as pd

MESES_NOM = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"]


# ───────────────────────── Formato ─────────────────────────
def n0(x):
    return "N/D" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:,.0f}"


def n1(x):
    return "N/D" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:,.1f}"


def n2(x):
    return "N/D" if x is None or (isinstance(x, float) and not np.isfinite(x)) else f"{x:,.2f}"


def pct(x, signo=True):
    if x is None or not np.isfinite(x):
        return "N/D"
    return f"{x:+,.1f}%" if signo else f"{x:,.1f}%"


def pct_delta(a, b):
    if a is None or b is None or not np.isfinite(a) or not np.isfinite(b) or b == 0:
        return np.nan
    return (a / b - 1) * 100


# ───────────────────────── Pronóstico ─────────────────────────
def serie_mensual(df, col, desde=2016):
    """df con ANIO y MES -> Serie mensual (inicio de mes) completa desde `desde` hasta el último mes con dato."""
    g = df[df.ANIO >= desde].groupby(["ANIO", "MES"])[col].sum()
    if g.empty:
        return None
    idx = pd.to_datetime([f"{a}-{m:02d}-01" for a, m in g.index])
    s = pd.Series(g.values, index=idx).sort_index()
    full = pd.date_range(s.index.min(), s.index.max(), freq="MS")
    return s.reindex(full, fill_value=0.0).astype(float)


def _ajustar(y, h, reps, seed=0):
    """ETS aditivo con tendencia amortiguada y estacionalidad anual, sobre log1p (garantiza valores >= 0)."""
    from statsmodels.tsa.exponential_smoothing.ets import ETSModel
    yl = np.log1p(y.clip(lower=0))
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        mod = ETSModel(yl, error="add", trend="add", damped_trend=True, seasonal="add", seasonal_periods=12)
        res = mod.fit(disp=False, maxiter=500)
        import inspect
        par = inspect.signature(res.simulate).parameters
        kw = {"rng": np.random.default_rng(seed)} if "rng" in par else {"random_state": seed}
        sims = res.simulate(nsimulations=h, anchor="end", repetitions=reps, **kw)
    cap = float(y.max()) * 4 + 1
    S = np.clip(np.expm1(sims.values), 0, cap)
    idx = pd.date_range(y.index[-1] + pd.offsets.MonthBegin(1), periods=h, freq="MS")
    return pd.DataFrame(S, index=idx), float(res.aic)


def pronosticar(y, hasta_anio=2030, reps=400):
    """y: Serie mensual. Devuelve dict con simulaciones mensuales (h x reps) o None si no hay datos suficientes."""
    if y is None or len(y) < 48 or (y > 0).sum() < 30:
        return None
    ult = y.index[-1]
    h = (hasta_anio - ult.year) * 12 + (12 - ult.month)
    if h <= 0:
        return None
    try:
        sims, aic = _ajustar(y, h, reps)
    except Exception as e:  # noqa: BLE001
        return {"error": f"{type(e).__name__}: {str(e)[:80]}"}
    return {"hist": y, "sims": sims, "aic": aic}


def resumen_mensual(fc):
    s = fc["sims"]
    return pd.DataFrame({"p50": s.median(axis=1), "p10": s.quantile(0.10, axis=1), "p90": s.quantile(0.90, axis=1)})


def resumen_anual(fc, agregacion="suma", pesos=None):
    """Observado + proyectado por año. agregacion: 'suma' (producción, FOB) o 'ponderado' (precio, con `pesos` = Serie mensual)."""
    y, sims = fc["hist"], fc["sims"]
    filas = []
    anios = sorted(set(y.index.year) | set(sims.index.year))
    for a in anios:
        obs = y[y.index.year == a]
        fut = sims[sims.index.year == a]
        if fut.empty:                                  # año completamente observado
            filas.append(dict(anio=a, p50=_agg(obs.values, obs.index, agregacion, pesos), p10=np.nan, p90=np.nan, tipo="observado"))
            continue
        base = obs.values
        tot = []
        for j in range(fut.shape[1]):
            v = np.concatenate([base, fut.iloc[:, j].values])
            ix = list(obs.index) + list(fut.index)
            tot.append(_agg(v, ix, agregacion, pesos))
        tot = np.array(tot)
        filas.append(dict(anio=a, p50=float(np.median(tot)), p10=float(np.quantile(tot, .10)), p90=float(np.quantile(tot, .90)),
                          tipo="parcial+proyección" if len(obs) else "proyección"))
    return pd.DataFrame(filas)


def _agg(v, idx, agregacion, pesos):
    if agregacion == "suma":
        return float(np.sum(v))
    w = np.array([pesos.get(i, np.nan) if pesos is not None else 1.0 for i in idx], dtype=float)
    w = np.where(np.isfinite(w) & (w > 0), w, 0)
    return float(np.sum(np.asarray(v) * w) / w.sum()) if w.sum() > 0 else float(np.mean(v))


def backtest(y, ultimo_entrenamiento="2024-12-01", reps=200):
    """Entrena hasta `ultimo_entrenamiento`, proyecta los 12 meses siguientes y compara con lo ocurrido (y con el 'ingenuo estacional')."""
    t0 = pd.Timestamp(ultimo_entrenamiento)
    tr, te = y[y.index <= t0], y[(y.index > t0) & (y.index <= t0 + pd.offsets.MonthBegin(12))]
    if len(tr) < 48 or len(te) < 12 or (tr > 0).sum() < 30:
        return None
    try:
        sims, _ = _ajustar(tr, 12, reps)
    except Exception:  # noqa: BLE001
        return None
    p50 = sims.median(axis=1).values
    real = te.values
    naive = tr.values[-12:]
    wape = lambda p: float(np.abs(real - p).sum() / max(real.sum(), 1e-9) * 100)
    lo, hi = sims.quantile(.10, axis=1).values, sims.quantile(.90, axis=1).values
    return dict(anio=int(te.index[-1].year), real_total=float(real.sum()), pred_total=float(p50.sum()),
                error_total=float((p50.sum() / max(real.sum(), 1e-9) - 1) * 100), wape_modelo=wape(p50), wape_ingenuo=wape(naive),
                cobertura=float(np.mean((real >= lo) & (real <= hi)) * 100))


# ───────────────────────── Alertas ─────────────────────────
def semaforo(cambios, umbrales, base_ok):
    """cambios/umbrales: dict métrica -> % cambio / umbral (positivo = caída máxima tolerada). Devuelve (color, motivos)."""
    if not base_ok:
        return "gris", []
    motivos, graves = [], 0
    for k, thr in umbrales.items():
        c = cambios.get(k)
        if c is None or not np.isfinite(c):
            continue
        if c <= -thr:
            motivos.append(f"{k} {c:+.0f}%")
            if c <= -2 * thr:
                graves += 1
    if len(motivos) >= 2 or graves >= 1:
        return "rojo", motivos
    if len(motivos) == 1:
        return "amarillo", motivos
    return "verde", motivos


# ───────────────────────── Interpretación automática ─────────────────────────
def _tend(d, umbral=2.0):
    if d is None or not np.isfinite(d):
        return "sin base de comparación"
    if abs(d) < umbral:
        return "prácticamente estable"
    return f"{'aumentó' if d > 0 else 'cayó'} {abs(d):,.1f}%"


def _cap(t):
    """Primera letra en mayúscula sin tocar el resto (capitalize() pasaría a minúscula 'VBP', 'US$', nombres de países)."""
    return t[:1].upper() + t[1:]


def interpretar(c):
    """Genera, con reglas, una lectura en lenguaje natural de la selección actual. `c` es un dict de contexto."""
    L = []
    nombre, per, geo = c["cultivo"], c["periodo"], c["geo"]
    # 1. Producción
    p = f"**Producción.** Entre {per}, {geo} produjo **{n0(c['prod'])} t** de {nombre.lower()}"
    if np.isfinite(c.get("d_prod", np.nan)):
        p += f"; frente a {c['periodo_prev']} la producción {_tend(c['d_prod'])}"
    p += "."
    if c.get("part_nac") and np.isfinite(c["part_nac"]) and c["part_nac"] < 99.9:
        p += f" Representa el **{c['part_nac']:,.1f}%** del total nacional del cultivo."
    L.append(p)
    # 2. Precio y rendimiento
    q = []
    if np.isfinite(c.get("precio", np.nan)):
        s = f"El precio en chacra fue de **S/ {n2(c['precio'])} por kg**"
        if np.isfinite(c.get("d_precio", np.nan)):
            s += f" ({_tend(c['d_precio'])} vs {c['periodo_prev']})"
        q.append(s)
    if np.isfinite(c.get("rend", np.nan)):
        s = f"el rendimiento fue de **{n2(c['rend'])} t/ha**"
        if np.isfinite(c.get("d_rend", np.nan)):
            s += f" ({_tend(c['d_rend'])})"
        q.append(s)
    elif c.get("rend_nd"):
        q.append("el rendimiento aún no puede calcularse porque la superficie cosechada se consolida al cierre del año")
    if q:
        L.append("**Precio y productividad.** " + "; ".join(q) + ".")
    # 3. Territorio
    if c.get("top"):
        t = c["top"]
        s = f"**Territorio.** {t[0][0]} lidera con **{t[0][1]:,.1f}%** de la producción"
        if len(t) > 1:
            s += f", seguido de {t[1][0]} ({t[1][1]:,.1f}%)"
        if len(t) > 2:
            s += f" y {t[2][0]} ({t[2][1]:,.1f}%)"
        s += f". Los tres primeros concentran **{sum(x[1] for x in t[:3]):,.0f}%**"
        conc = sum(x[1] for x in t[:3])
        s += " (alta concentración: riesgo si falla una zona)." if conc >= 70 else (" (concentración media)." if conc >= 45 else " (producción distribuida en muchos territorios).")
        if c.get("n_prod"):
            s += f" Hay {c['n_prod']:,} {c.get('unidad_prod', 'distritos')} productores en el período."
        L.append(s)
    # 4. Tendencia histórica y estacionalidad
    h = []
    if c.get("cagr") is not None and np.isfinite(c["cagr"]):
        h.append(f"desde {c['cagr_desde']} el crecimiento promedio anual es de **{c['cagr']:+.1f}%** (mejor año: {c['mejor'][0]}, {n0(c['mejor'][1])} t; menor: {c['peor'][0]}, {n0(c['peor'][1])} t)")
    if c.get("meses_pico"):
        mp = c["meses_pico"]
        h.append(f"la cosecha se concentra en **{', '.join(MESES_NOM[m - 1] for m in mp)}** ({c['share_pico']:,.0f}% de la producción anual)")
    if h:
        L.append("**Historia y estacionalidad.** " + _cap("; ".join(h)) + ".")
    # 5. Valor y comercio
    v = []
    if c.get("vbp") is not None and np.isfinite(c["vbp"]):
        s = f"el VBP acumulado es de **S/ {n1(c['vbp'])} millones**"
        if c.get("vbp_part") and np.isfinite(c["vbp_part"]):
            s += f" ({c['vbp_part']:,.2f}% del VBP agrícola nacional"
            s += f", puesto #{c['vbp_rank']})" if c.get("vbp_rank") else ")"
        v.append(s)
    if c.get("exp_fob") is not None and np.isfinite(c["exp_fob"]) and c["exp_fob"] > 0:
        s = f"las exportaciones suman **US$ {n1(c['exp_fob'] / 1000)} millones FOB**"
        if np.isfinite(c.get("d_exp", np.nan)):
            s += f" ({_tend(c['d_exp'])})"
        if c.get("exp_precio") and np.isfinite(c["exp_precio"]):
            s += f", a un precio implícito de US$ {n2(c['exp_precio'])}/kg"
        if c.get("destinos"):
            s += "; los principales destinos son " + ", ".join(f"{d} ({sh:,.0f}%)" for d, sh in c["destinos"][:3])
        v.append(s)
    if v:
        L.append("**Valor y comercio.** " + _cap("; ".join(v)) + ".")
    # 6. Alertas
    if c.get("alertas"):
        a = c["alertas"]
        tot = a["rojo"] + a["amarillo"] + a["verde"]
        if tot:
            L.append(f"**Señales de alerta.** De {tot:,} territorios comparables, **{a['rojo']:,} están en rojo**, {a['amarillo']:,} en amarillo y {a['verde']:,} en verde "
                     f"({a['rojo'] / tot * 100:,.0f}% en situación crítica).")
    # 7. Lectura combinada (hipótesis, no causalidad)
    dp, dpr = c.get("d_prod", np.nan), c.get("d_precio", np.nan)
    lect = None
    if np.isfinite(dp) and np.isfinite(dpr):
        if dp > 2 and dpr < -2:
            lect = "mayor oferta con precios a la baja: es un patrón típico de sobreoferta, que presiona el ingreso del productor aunque suba el volumen"
        elif dp < -2 and dpr > 2:
            lect = "menor oferta con precios al alza: sugiere contracción de la oferta (clima, plagas o menor siembra) que el mercado está pagando"
        elif dp > 2 and dpr > 2:
            lect = "producción y precio al alza: señal de demanda firme; el ingreso del productor mejora por ambos lados"
        elif dp < -2 and dpr < -2:
            lect = "producción y precio a la baja: señal desfavorable que conviene revisar (demanda débil o problemas productivos)"
    if lect:
        L.append(f"**Lectura combinada.** {_cap(lect)}. *Es una hipótesis a partir de los datos, no una relación causal comprobada.*")
    if c.get("avisos"):
        L.append("**Ten en cuenta.** " + " ".join(c["avisos"]))
    return L


def interpretar_pronostico(c):
    """c: dict con nombre de serie, año base, año final, p50/p10/p90 del último año proyectado, backtest."""
    L = []
    s = (f"**Proyección de {c['serie'].lower()}.** El modelo estima para **{c['anio_fin']}** un valor central de **{c['fmt'](c['p50_fin'])} {c['unidad']}**, "
         f"con un rango probable (80%) entre {c['fmt'](c['p10_fin'])} y {c['fmt'](c['p90_fin'])}.")
    L.append(s)
    if np.isfinite(c.get("cambio_total", np.nan)):
        d = c["cambio_total"]
        L.append(f"Frente a {c['anio_base']} (último año completo), eso equivale a un cambio de **{d:+.1f}%** en {c['anio_fin'] - c['anio_base']} años "
                 f"({((1 + d / 100) ** (1 / max(c['anio_fin'] - c['anio_base'], 1)) - 1) * 100:+.1f}% promedio anual).")
    b = c.get("bt")
    if b:
        mejor = b["wape_modelo"] < b["wape_ingenuo"]
        if b.get("n_origenes", 1) > 1:
            L.append(f"**Qué tan confiable es: {b['veredicto']}.** Se probó el modelo {b['n_origenes']} veces (entrenando hasta el año anterior a {', '.join(str(a) for a in b['anios'])} y proyectando cada uno): "
                     f"el error medio del total anual fue de **{b['error_abs_medio']:.1f}%**; el error mensual fue {b['wape_modelo']:.0f}% frente a {b['wape_ingenuo']:.0f}% de repetir el año anterior "
                     f"({'el modelo mejora al método simple' if mejor else 'el modelo NO supera al método simple: tómalo con cautela'}).")
        else:
          L.append(f"**Qué tan confiable es.** Al entrenar solo con datos hasta 2024 y proyectar {b['anio']}, el modelo acertó el total anual con un error de **{b['error_total']:+.1f}%**; "
                 f"el error mensual fue {b['wape_modelo']:.0f}% frente a {b['wape_ingenuo']:.0f}% de repetir simplemente lo de 2024 "
                 f"({'el modelo mejora al método simple' if mejor else 'el modelo NO supera al método simple: tómalo con cautela'}). "
                 f"El rango del 80% contuvo {b['cobertura']:.0f}% de los meses reales"
                 + (" (la banda resultó demasiado estrecha para este cultivo)." if b['cobertura'] < 60 else "."))
    else:
        L.append("No hay datos suficientes para validar el modelo contra un año ya ocurrido; interpreta la proyección con cautela.")
    L.append("*Es una proyección estadística de la tendencia y la estacionalidad pasadas; no incorpora clima, políticas ni cambios de mercado futuros.*")
    return L


# ───────────────────────── Validación en varios años ─────────────────────────
def backtest_multiple(y, origenes=("2022-12-01", "2023-12-01", "2024-12-01"), reps=150):
    """Repite el examen del modelo con varios años de corte y resume el resultado en un veredicto."""
    res = [b for b in (backtest(y, o, reps) for o in origenes) if b]
    if not res:
        return None
    n = len(res)
    m = lambda k: float(np.mean([r[k] for r in res]))
    wm, wi = m("wape_modelo"), m("wape_ingenuo")
    err_abs = float(np.mean([abs(r["error_total"]) for r in res]))
    if wm < 0.85 * wi and err_abs < 15:
        ver = "confiable"
    elif wm < wi and err_abs < 25:
        ver = "aceptable"
    else:
        ver = "poco confiable"
    return dict(anio=res[-1]["anio"], real_total=res[-1]["real_total"], pred_total=res[-1]["pred_total"], error_total=res[-1]["error_total"],
                error_abs_medio=err_abs, wape_modelo=wm, wape_ingenuo=wi, cobertura=m("cobertura"), n_origenes=n,
                anios=[r["anio"] for r in res], veredicto=ver)


# ───────────────────────── Competitividad ─────────────────────────
def _estado(valor, verde, amarillo, mayor_es_mejor=True):
    if valor is None or not np.isfinite(valor):
        return "gris"
    if mayor_es_mejor:
        return "verde" if valor >= verde else ("amarillo" if valor >= amarillo else "rojo")
    return "verde" if valor <= verde else ("amarillo" if valor <= amarillo else "rojo")


def indicadores_competitividad(d):
    """d: dict con exp_t, prod_t, hhi, top_destino, cv_precio, margen, cagr_prod, cagr_exp, n_dest. Devuelve tarjetas con semáforo."""
    out = []
    relevante = True
    if d.get("prod_t") and d.get("exp_t") is not None and d["prod_t"] > 0:
        o = d["exp_t"] / d["prod_t"] * 100
        relevante = o >= 1
        out.append(dict(nombre="Orientación exportadora", valor=("menos de 1%" if o < 1 else f"{o:,.0f}%"), estado="gris",
                        info=("Las exportaciones son marginales: es un cultivo de mercado interno." if o < 1 else
                              f"De cada 100 t producidas, unas {o:,.0f} t se exportan. " + ("Es un cultivo muy ligado al mercado externo." if o >= 40 else
                                                                                       "Es un cultivo mayormente de mercado interno." if o < 10 else "Combina mercado interno y externo."))))
    if relevante and d.get("hhi") is not None and np.isfinite(d["hhi"]):
        h = d["hhi"]
        top = d.get("top_destino")
        out.append(dict(nombre="Concentración de destinos", valor=f"{h:.2f}", estado=_estado(h, 0.15, 0.25, False),
                        info=(f"Índice de 0 a 1 (más bajo = más diversificado). El mayor destino ({top[0]}) concentra {top[1]:,.0f}% del valor." if top else "Índice de 0 a 1.")
                        + f" {'Diversificado.' if h < 0.15 else 'Concentración moderada.' if h < 0.25 else 'Dependencia alta de pocos mercados.'}"))
    if d.get("cv_precio") is not None and np.isfinite(d["cv_precio"]):
        c = d["cv_precio"]
        out.append(dict(nombre="Volatilidad del precio", valor=f"{c:,.0f}%", estado=_estado(c, 15, 30, False),
                        info="Variación típica del precio en chacra entre años (coeficiente de variación). " + ("Precio estable." if c < 15 else "Precio algo inestable." if c < 30 else "Precio muy inestable: ingresos poco predecibles.")))
    if d.get("margen") is not None and np.isfinite(d["margen"]):
        if d["margen"] < 0:
            out.append(dict(nombre="Margen de comercialización", valor="No comparable", estado="gris",
                            info="El precio mayorista registrado es menor que el de chacra: probablemente se trata de variedades o calidades distintas, por lo que no se puede calcular un margen confiable."))
        else:
            out.append(dict(nombre="Margen de comercialización", valor=f"{d['margen']:+,.0f}%", estado="gris",
                            info="Cuánto más alto es el precio mayorista que el precio que recibe el agricultor. Un margen alto indica que gran parte del valor se queda en la cadena."))
    if d.get("cagr_prod") is not None and np.isfinite(d["cagr_prod"]):
        c = d["cagr_prod"]
        out.append(dict(nombre="Crecimiento de la producción", valor=f"{c:+,.1f}% anual", estado=_estado(c, 3, 0),
                        info="Crecimiento promedio anual compuesto de los años completos disponibles."))
    if relevante and d.get("cagr_exp") is not None and np.isfinite(d["cagr_exp"]):
        c = d["cagr_exp"]
        out.append(dict(nombre="Crecimiento de las exportaciones", valor=f"{c:+,.1f}% anual", estado=_estado(c, 3, 0),
                        info="Crecimiento promedio anual compuesto del valor exportado (FOB) en los años completos."))
    return out


def hhi(shares):
    s = np.asarray(shares, dtype=float)
    s = s[s > 0]
    return float(((s / s.sum()) ** 2).sum()) if s.size else np.nan


def cagr(serie):
    s = pd.Series(serie).dropna()
    s = s[s > 0]
    if len(s) < 3:
        return np.nan
    return float(((s.iloc[-1] / s.iloc[0]) ** (1 / (len(s) - 1)) - 1) * 100)


# ───────────────────────── Interpretaciones por gráfico ─────────────────────────
def texto_serie_anual(ytd, sel, etiqueta="producción"):
    """ytd: Serie año -> valor acumulado (mismo período cada año)."""
    s = ytd[ytd > 0]
    if len(s) < 3:
        return ""
    mejor, peor = int(s.idxmax()), int(s.idxmin())
    c = cagr(s)
    ult = s.index[-1]
    d = (s.iloc[-1] / s.iloc[-2] - 1) * 100 if len(s) > 1 and s.iloc[-2] > 0 else np.nan
    t = f"Con el mismo período cada año, el máximo de {etiqueta} fue en **{mejor}** y el mínimo en **{peor}**. "
    if np.isfinite(c):
        t += f"La tendencia es de **{c:+.1f}% anual**. "
    if np.isfinite(d):
        t += f"El último año ({int(ult)}) {_tend(d)} frente al anterior."
    return t.strip()


def texto_mensual(mm, anio, prev, corte):
    """mm: DataFrame año x mes de producción."""
    if anio not in mm.index or mm.loc[anio].sum() <= 0:
        return ""
    a = mm.loc[anio]
    pico = int(a.idxmax())
    t = f"En {anio} el mes de mayor producción fue **{MESES_NOM[pico - 1]}**. "
    if prev in mm.index:
        p = mm.loc[prev]
        m = [k for k in range(1, corte + 1) if p.get(k, 0) > 0]
        if m:
            mejores = sum(1 for k in m if a.get(k, 0) > p.get(k, 0))
            t += f"Frente a {prev}, **{mejores} de {len(m)} meses** (hasta {MESES_NOM[corte - 1]}) estuvieron por encima."
    return t.strip()


def texto_estacionalidad(hm):
    """hm: DataFrame año x mes (producción)."""
    tot = hm.sum(axis=0)
    if tot.sum() <= 0:
        return ""
    sh = tot / tot.sum() * 100
    pk = sh.sort_values(ascending=False).head(3)
    meses = ", ".join(MESES_NOM[int(m) - 1] for m in sorted(pk.index))
    if pk.sum() < 45:
        return f"La producción está **repartida durante todo el año** (los 3 meses principales, {meses}, suman solo {pk.sum():.0f}%): es un cultivo de oferta continua."
    return f"La cosecha se **concentra en {meses}** ({pk.sum():.0f}% de la producción anual): conviene planificar logística y precios alrededor de esos meses."


def texto_mapa(G, metrica, col, nivel_txt, fmt):
    """G: tabla por territorio con 'Territorio', 'part' y la columna de la métrica."""
    d = G.dropna(subset=[col]).copy()
    d = d[d[col] > 0] if col != "var" else d
    if d.empty:
        return ""
    top = d.sort_values(col, ascending=False)
    t = f"Por {nivel_txt}, lideran **{top.iloc[0].Territorio}** ({fmt(top.iloc[0][col])})"
    if len(top) > 1:
        t += f" y **{top.iloc[1].Territorio}** ({fmt(top.iloc[1][col])})"
    t += ". "
    if col == "PRODUCCION" and "part" in d:
        t += f"Los 3 primeros concentran **{top.head(3).part.sum():.0f}%** del total. "
    elif col in ("rend", "precio") and len(top) > 2 and top[col].min() > 0:
        t += f"El mayor valor es **{top[col].max() / top[col].min():.1f} veces** el menor: hay una brecha grande entre territorios. "
    elif col == "var":
        sube = int((d[col] > 0).sum())
        t += f"**{sube} de {len(d)}** territorios crecieron frente al período anterior. "
    return t.strip()


def texto_comparacion(Gc, Gp, per_c, per_p):
    """Compara dos tablas por territorio (con K, Territorio y PRODUCCION) y resume quién ganó y quién perdió."""
    a = Gc.set_index("K")[["Territorio", "PRODUCCION"]].rename(columns={"PRODUCCION": "c"})
    b = Gp.set_index("K")[["PRODUCCION"]].rename(columns={"PRODUCCION": "p"})
    m = a.join(b, how="outer").fillna({"c": 0, "p": 0})
    m["Territorio"] = m["Territorio"].fillna(m.index.to_series())
    m["d"] = m.c - m.p
    tc, tp = m.c.sum(), m.p.sum()
    if tp <= 0:
        return ""
    t = f"En conjunto, la producción pasó de **{n0(tp)} t** ({per_p}) a **{n0(tc)} t** ({per_c}): **{(tc / tp - 1) * 100:+.1f}%**. "
    g, p = m.sort_values("d", ascending=False), m.sort_values("d")
    if g.iloc[0].d > 0:
        t += f"El mayor aumento fue de **{g.iloc[0].Territorio}** ({g.iloc[0].d:+,.0f} t). "
    if p.iloc[0].d < 0:
        t += f"La mayor caída fue de **{p.iloc[0].Territorio}** ({p.iloc[0].d:+,.0f} t)."
    return t.strip()
