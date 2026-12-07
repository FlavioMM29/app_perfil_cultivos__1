#!/usr/bin/env python3
"""Actualiza los datos de la aplicación con archivos Excel/CSV nuevos.

Uso básico (desde la carpeta del proyecto):
    1. Copia los archivos nuevos a la carpeta  entrada/
    2. Ejecuta:   python actualizar.py
    3. Abre la app: los períodos que venían en los archivos reemplazan a los anteriores y todo se recalcula.

Archivos reconocidos por su nombre:  SISAGRI*, SISAGRI_OTROS_CULTIVOS*, SISAP*, SISCOMEX*, DATA_VBP*   (.xlsx o .csv)

Opciones:
    --reconstruir   borra datos/ y lo vuelve a crear desde cero con los archivos de entrada/
    --conservar     no mueve los archivos de entrada/ a entrada/procesados/ al terminar
    --solo FUENTE   procesa solo una fuente (sisagri, otros, sisap, siscomex, vbp)
Si falta una columna obligatoria, el script se detiene sin modificar nada.
"""
import argparse
import datetime as dt
import json
import shutil
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ))
from common import HS, PERMANENTES, familia, norm  # noqa: E402
import xlsx_stream  # noqa: E402

ENTRADA, DATOS = RAIZ / "entrada", RAIZ / "datos"
MESES = {"ENERO": 1, "FEBRERO": 2, "MARZO": 3, "ABRIL": 4, "MAYO": 5, "JUNIO": 6, "JULIO": 7, "AGOSTO": 8, "SEPTIEMBRE": 9, "SETIEMBRE": 9,
         "OCTUBRE": 10, "NOVIEMBRE": 11, "DICIEMBRE": 12}

# columnas obligatorias de cada fuente (comparadas sin tildes ni mayúsculas)
REQUERIDAS = {
    "sisagri": ["AÑO", "MES", "COD_UBIGEO", "DEPARTAMENTO", "PROVINCIA", "DISTRITO", "PRODUCTO", "SIEMBRA", "COSECHA", "PRODUCCION", "VERDE_ACTUAL", "PRECIO_CHACRA"],
    "otros": ["CULTIVO", "DPTO", "AÑO", "MES", "VALORES", "TOTAL"],
    "sisap": ["COD_ANIO", "TXT_DSCGENERO", "TXT_DSCVARIEDAD", "PRECIO_KG"],
    "siscomex": ["TIPO", "COD_ARANCEL", "TEX_PAIS_DESTINO", "COD_ANIO", "COD_MES", "CAN_PNETO", "VALOR_FOB", "VALOR_CIF"],
    "vbp": ["ANIO", "DEPARTAMENTO", "PRODUCTO", "MES", "PRODUCCION", "VBP", "TIPO"],
}


def log(*a):
    print(*a, flush=True)


def reconocer(nombre: str):
    n = norm(Path(nombre).stem).replace(" ", "_")
    if n.startswith("SISAGRI_OTROS"): return "otros"
    if n.startswith("SISAGRI"): return "sisagri"
    if n.startswith("SISAP"): return "sisap"
    if n.startswith("SISCOMEX"): return "siscomex"
    if n.startswith("DATA_VBP") or n.startswith("VBP"): return "vbp"
    return None


def validar_columnas(df, fuente, nombre):
    df.columns = [str(c).strip() for c in df.columns]
    cols = {norm(c): c for c in df.columns}
    faltan = [c for c in REQUERIDAS[fuente] if c not in cols]
    if faltan:
        raise SystemExit(f"\n✖ {nombre}: faltan las columnas {faltan}.\n  Columnas encontradas: {list(df.columns)}\n  No se modificó ningún dato.")
    return df.rename(columns={orig: n for n, orig in cols.items()})


def leer_archivo(path: Path, fuente: str, max_filas=None):
    """Devuelve un iterador de DataFrames (uno por hoja en Excel, uno solo en CSV)."""
    log(f"  leyendo {path.name} …")
    if path.suffix.lower() == ".csv":
        df = pd.read_csv(path, dtype=str, encoding="utf-8-sig", low_memory=False, nrows=max_filas)
        yield validar_columnas(df, fuente, path.name)
        return
    for df in xlsx_stream.leer_hojas(path, progreso=log, max_filas=max_filas):
        yield validar_columnas(df, fuente, path.name)


def num(s):
    return pd.to_numeric(s, errors="coerce")


def mes_a_num(x):
    v = num(pd.Series([x]))[0]
    if pd.notna(v):
        return int(v)
    return MESES.get(norm(str(x)), 0)


# ───────────────────────── transformaciones ─────────────────────────
def proc_sisagri(df):
    cal = {}
    d = pd.DataFrame({"ANIO": num(df["AÑO"]), "MES": num(df["MES"]), "UBIGEO": df["COD_UBIGEO"].astype(str).str.strip().str.zfill(6),
                      "DEPARTAMENTO": df["DEPARTAMENTO"], "PROVINCIA": df["PROVINCIA"], "DISTRITO": df["DISTRITO"], "PRODUCTO": df["PRODUCTO"]})
    for c in ["SIEMBRA", "COSECHA", "PRODUCCION", "VERDE_ACTUAL", "PRECIO_CHACRA"]:
        d[c] = num(df[c])
    malos = d.ANIO.isna() | d.MES.isna() | d.PRODUCTO.isna()
    cal["filas_descartadas"] = int(malos.sum())
    d = d[~malos].copy()
    cal["valores_negativos"] = int((d[["SIEMBRA", "COSECHA", "PRODUCCION", "VERDE_ACTUAL"]] < 0).any(axis=1).sum())
    cal["ubigeo_invalido"] = int((d.UBIGEO.str.len() != 6).sum())
    d[["SIEMBRA", "COSECHA", "PRODUCCION", "VERDE_ACTUAL", "PRECIO_CHACRA"]] = d[["SIEMBRA", "COSECHA", "PRODUCCION", "VERDE_ACTUAL", "PRECIO_CHACRA"]].fillna(0)
    d["ANIO"], d["MES"] = d.ANIO.astype("int16"), d.MES.astype("int8")
    mp = {p: familia(p) for p in d.PRODUCTO.unique()}
    d["CULTIVO"] = d.PRODUCTO.map(mp)
    d["PXP"] = d.PRECIO_CHACRA * d.PRODUCCION
    d["PRODP"] = np.where(d.PRECIO_CHACRA > 0, d.PRODUCCION, 0.0)
    ub = d[["UBIGEO", "DEPARTAMENTO", "PROVINCIA", "DISTRITO"]].drop_duplicates("UBIGEO")
    agg = d.groupby(["CULTIVO", "ANIO", "MES", "UBIGEO"], sort=False)[["SIEMBRA", "COSECHA", "PRODUCCION", "VERDE_ACTUAL", "PXP", "PRODP"]].sum().reset_index()
    for c in ["SIEMBRA", "COSECHA", "PRODUCCION", "VERDE_ACTUAL", "PXP", "PRODP"]:
        agg[c] = agg[c].astype("float32")
    return agg, ub, cal


def proc_otros(df):
    d = pd.DataFrame({"CULTIVO": df["CULTIVO"].map(familia), "DEPARTAMENTO": df["DPTO"].map(norm).replace({"LIMA METROPOLITANA": "LIMA"}),
                      "ANIO": num(df["AÑO"]), "MES": num(df["MES"]), "V": df["VALORES"], "T": num(df["TOTAL"])}).dropna(subset=["ANIO", "MES"])
    d["ANIO"], d["MES"] = d.ANIO.astype("int16"), d.MES.astype("int8")
    vm = {"PRODUCCION (T)": "PRODUCCION", "COSECHA (HA)": "COSECHA", "PRODXPRECIO_": "PXP", "SIEMBRA (HA)": "SIEMBRA"}
    d["V"] = d.V.map(lambda x: vm.get(norm(x)))
    d = d.dropna(subset=["V"])
    w = d.pivot_table(index=["CULTIVO", "DEPARTAMENTO", "ANIO", "MES"], columns="V", values="T", aggfunc="sum").reset_index()
    for c in ["PRODUCCION", "COSECHA", "PXP", "SIEMBRA"]:
        if c not in w: w[c] = 0.0
    w["VERDE_ACTUAL"] = 0.0
    w["PRODP"] = np.where(w.PXP > 0, w.PRODUCCION, 0.0)
    return w.fillna(0.0), {"filas_descartadas": 0}


def proc_vbp(df):
    d = pd.DataFrame({"ANIO": num(df["ANIO"]), "MESN": df["MES"].map(mes_a_num), "TIPO": df["TIPO"], "CULTIVO": df["PRODUCTO"].map(familia),
                      "DEPARTAMENTO": df["DEPARTAMENTO"].map(norm), "PRODUCCION": num(df["PRODUCCION"]), "VBP": num(df["VBP"])}).dropna(subset=["ANIO"])
    d["ANIO"], d["MESN"] = d.ANIO.astype("int16"), d.MESN.astype("int8")
    g = d.groupby(["TIPO", "CULTIVO", "DEPARTAMENTO", "ANIO", "MESN"], as_index=False)[["PRODUCCION", "VBP"]].sum()
    return g, {"filas_descartadas": 0}


def proc_sisap(df):
    d = pd.DataFrame({"CULTIVO": df["TXT_DSCGENERO"].map(familia), "VARIEDAD": df["TXT_DSCVARIEDAD"], "ANIO": num(df["COD_ANIO"]), "PRECIO_KG": num(df["PRECIO_KG"])}).dropna(subset=["ANIO"])
    d["ANIO"] = d.ANIO.astype("int16")
    return d, {"filas_descartadas": 0}


def proc_siscomex(df):
    d = pd.DataFrame({"TIPO": df["TIPO"], "COD": df["COD_ARANCEL"].astype(str).str.strip().str.zfill(10), "PAIS": df["TEX_PAIS_DESTINO"], "ANIO": num(df["COD_ANIO"]),
                      "MES": num(df["COD_MES"]), "PESO_T": num(df["CAN_PNETO"]), "FOB": num(df["VALOR_FOB"]), "CIF": num(df["VALOR_CIF"])}).dropna(subset=["ANIO", "MES"])
    filas, cubierto = [], np.zeros(len(d), bool)
    for cultivo, prefs in HS.items():
        m = np.zeros(len(d), bool)
        for p in prefs:
            m |= d.COD.str.startswith(p).values
        cubierto |= m
        if m.any():
            filas.append(d[m].assign(CULTIVO=cultivo))
    if not filas:
        return pd.DataFrame(columns=["TIPO", "CULTIVO", "PAIS", "ANIO", "MES", "PESO_T", "FOB", "CIF"]), {"filas_descartadas": 0, "sin_partida": int(len(d))}
    g = pd.concat(filas, ignore_index=True).groupby(["TIPO", "CULTIVO", "PAIS", "ANIO", "MES"], as_index=False)[["PESO_T", "FOB", "CIF"]].sum()
    g["ANIO"], g["MES"] = g.ANIO.astype("int16"), g.MES.astype("int8")
    return g, {"filas_descartadas": 0, "sin_partida": int((~cubierto).sum())}


# ───────────────────────── combinar con lo existente ─────────────────────────
def claves(df, cols):
    return set(map(tuple, df[cols].drop_duplicates().itertuples(index=False, name=None)))


def combinar(existente, nuevo, cols):
    """Los períodos (cols) presentes en `nuevo` reemplazan a los de `existente`. Devuelve (resultado, nuevos, reemplazados)."""
    kn = claves(nuevo, cols)
    if existente is None or existente.empty:
        return nuevo, sorted(kn), []
    ke = claves(existente, cols)
    marca = pd.MultiIndex.from_frame(existente[cols]).isin(list(kn))
    res = pd.concat([existente[~marca], nuevo], ignore_index=True)
    return res, sorted(kn - ke), sorted(kn & ke)


def leer_pq(ruta):
    return pd.read_parquet(ruta) if ruta.exists() else None


def guardar_particiones(nombre, df, existente_ok=True):
    """Guarda datos/<nombre>/ANIO=AAAA/part.parquet reemplazando solo los meses nuevos. Devuelve (nuevos, reemplazados)."""
    nuevos, reemp = [], []
    for anio, g in df.groupby("ANIO"):
        carpeta = DATOS / nombre / f"ANIO={int(anio)}"
        carpeta.mkdir(parents=True, exist_ok=True)
        ruta = carpeta / "part.parquet"
        ex = leer_pq(ruta) if existente_ok else None
        res, n, r = combinar(ex, g.drop(columns="ANIO"), ["MES"])
        nuevos += [(int(anio), m[0]) for m in n]
        reemp += [(int(anio), m[0]) for m in r]
        orden = [c for c in ("CULTIVO", "MES", "UBIGEO", "DEPARTAMENTO") if c in res.columns]
        res = res.sort_values(orden).reset_index(drop=True)
        res.to_parquet(ruta, index=False, row_group_size=60_000)
    return nuevos, reemp


def guardar_tabla(nombre, df, cols, existente_ok=True):
    ruta = DATOS / f"{nombre}.parquet"
    ex = leer_pq(ruta) if existente_ok else None
    res, n, r = combinar(ex, df, cols)
    res.to_parquet(ruta, index=False)
    return [tuple(x) for x in n], [tuple(x) for x in r]


# ───────────────────────── catálogo y manifiesto ─────────────────────────
def fmt_ym(t):
    return f"{int(t[0])}-{int(t[1]):02d}"


def ultimo_periodo_particiones(nombre):
    carpetas = sorted(DATOS.glob(f"{nombre}/ANIO=*"))
    if not carpetas:
        return None, None, 0, []
    todos, filas = [], 0
    for c in carpetas:
        d = pd.read_parquet(c / "part.parquet", columns=["MES"])
        filas += len(d)
        todos += [(int(c.name.split("=")[1]), int(m)) for m in d.MES.unique()]
    todos = sorted(set(todos))
    return todos[0], todos[-1], filas, todos


def meses_faltantes(periodos):
    if not periodos:
        return []
    (a0, m0), (a1, m1) = periodos[0], periodos[-1]
    esperados, a, m = [], a0, m0
    while (a, m) <= (a1, m1):
        esperados.append((a, m))
        a, m = (a + 1, 1) if m == 12 else (a, m + 1)
    return [fmt_ym(p) for p in esperados if p not in set(periodos)]


def construir_catalogo():
    filas = []
    dist = {}
    for c in sorted(DATOS.glob("sisagri/ANIO=*")):
        d = pd.read_parquet(c / "part.parquet", columns=["CULTIVO"])
        for k, n in d.CULTIVO.value_counts().items():
            dist[k] = dist.get(k, 0) + int(n)
    dpto = {}
    for c in sorted(DATOS.glob("sisagri_dpto/ANIO=*")):
        d = pd.read_parquet(c / "part.parquet", columns=["CULTIVO"])
        for k, n in d.CULTIVO.value_counts().items():
            dpto[k] = dpto.get(k, 0) + int(n)
    com = pd.read_parquet(DATOS / "comercio.parquet", columns=["CULTIVO"]) if (DATOS / "comercio.parquet").exists() else pd.DataFrame({"CULTIVO": []})
    vbp = leer_pq(DATOS / "vbp.parquet")
    sap = leer_pq(DATOS / "sisap.parquet")
    ref_anio, ref = None, pd.Series(dtype=float)
    if vbp is not None and len(vbp):
        ag = vbp[vbp.TIPO.map(norm) == "AGRICOLA"]
        completos = ag.groupby("ANIO").MESN.nunique()
        completos = completos[completos >= 12]
        ref_anio = int(completos.index.max()) if len(completos) else int(ag.ANIO.max())
        ref = ag[ag.ANIO == ref_anio].groupby("CULTIVO").VBP.sum()
    for cultivo in sorted(set(dist) | set(dpto)):
        nivel = "departamento" if cultivo in dpto else "distrito"
        filas.append(dict(cultivo=cultivo, slug=norm(cultivo).replace("Ñ", "N").replace(" ", "_").replace("(", "").replace(")", ""), nivel=nivel,
                          filas=dpto.get(cultivo) if nivel == "departamento" else dist.get(cultivo), permanente=cultivo in PERMANENTES,
                          tiene_comercio=bool(cultivo in set(com.CULTIVO)), tiene_vbp=bool(vbp is not None and cultivo in set(vbp.CULTIVO)),
                          tiene_precio_mayorista=bool(sap is not None and cultivo in set(sap.CULTIVO)), vbp_ref=float(ref.get(cultivo, 0.0))))
    cat = pd.DataFrame(filas).sort_values(["vbp_ref", "filas"], ascending=False)
    cat.to_parquet(DATOS / "catalogo.parquet", index=False)
    return cat, ref_anio


def periodos_tabla(nombre, cols):
    d = leer_pq(DATOS / f"{nombre}.parquet")
    if d is None or d.empty:
        return [], 0
    return sorted(claves(d, cols)), len(d)


def escribir_manifiesto(resumen_carga, advertencias, reconstruir):
    ruta = DATOS / "manifiesto.json"
    previo = json.loads(ruta.read_text(encoding="utf-8")) if (ruta.exists() and not reconstruir) else {}
    ahora = dt.datetime.now()
    cat, ref_anio = construir_catalogo()
    fuentes = {}
    p0, p1, n, per = ultimo_periodo_particiones("sisagri")
    fuentes["sisagri"] = dict(periodo=f"{fmt_ym(p0)} a {fmt_ym(p1)}" if p0 else None, hasta=fmt_ym(p1) if p1 else None, filas=n, meses_faltantes=meses_faltantes(per), nivel="distrito")
    p0, p1, n, per = ultimo_periodo_particiones("sisagri_dpto")
    fuentes["otros"] = dict(periodo=f"{fmt_ym(p0)} a {fmt_ym(p1)}" if p0 else None, hasta=fmt_ym(p1) if p1 else None, filas=n, meses_faltantes=meses_faltantes(per), nivel="departamento")
    per, n = periodos_tabla("comercio", ["ANIO", "MES"])
    fuentes["siscomex"] = dict(periodo=f"{fmt_ym(per[0])} a {fmt_ym(per[-1])}" if per else None, hasta=fmt_ym(per[-1]) if per else None, filas=n, meses_faltantes=meses_faltantes(per), nivel="mensual")
    per, n = periodos_tabla("vbp", ["ANIO", "MESN"])
    fuentes["vbp"] = dict(periodo=f"{fmt_ym(per[0])} a {fmt_ym(per[-1])}" if per else None, hasta=fmt_ym(per[-1]) if per else None, filas=n, meses_faltantes=meses_faltantes(per), nivel="departamento")
    per, n = periodos_tabla("sisap", ["ANIO"])
    fuentes["sisap"] = dict(periodo=f"{per[0][0]} a {per[-1][0]}" if per else None, hasta=str(per[-1][0]) if per else None, filas=n, meses_faltantes=[], nivel="anual")
    historial = (previo.get("historial", []) if previo else [])
    historial.append(dict(fecha=ahora.strftime("%Y-%m-%d %H:%M"), **resumen_carga))
    man = dict(version=ahora.strftime("%Y%m%dT%H%M%S"), actualizado=ahora.strftime("%Y-%m-%d %H:%M"), fuentes=fuentes, ref_anio_vbp=ref_anio,
               cultivos=int(len(cat)), advertencias=advertencias, ultima_carga=resumen_carga, historial=historial[-30:])
    ruta.write_text(json.dumps(man, ensure_ascii=False, indent=1), encoding="utf-8")
    return man


# ───────────────────────── programa principal ─────────────────────────
def main():
    ap = argparse.ArgumentParser(description="Actualiza los datos de la app con archivos nuevos de entrada/")
    ap.add_argument("--reconstruir", action="store_true", help="borra datos/ y lo crea desde cero")
    ap.add_argument("--conservar", action="store_true", help="no mover los archivos procesados")
    ap.add_argument("--solo", choices=list(REQUERIDAS), help="procesar solo una fuente")
    ap.add_argument("--max-filas", type=int, default=None, help=argparse.SUPPRESS)   # solo para pruebas
    ap.add_argument("--entrada", default=str(ENTRADA), help="carpeta con los archivos nuevos")
    a = ap.parse_args()
    entrada = Path(a.entrada)
    archivos = {}
    for f in sorted(entrada.glob("*")):
        if f.is_file() and f.suffix.lower() in (".xlsx", ".csv"):
            fu = reconocer(f.name)
            if fu and (not a.solo or a.solo == fu):
                archivos.setdefault(fu, []).append(f)
    if not archivos:
        log(f"No hay archivos nuevos en {entrada}. Copia allí los Excel/CSV (SISAGRI, SISAGRI_OTROS_CULTIVOS, SISAP, SISCOMEX, DATA_VBP) y vuelve a ejecutar.")
        return 0
    if a.reconstruir and DATOS.exists():
        shutil.rmtree(DATOS)
    DATOS.mkdir(exist_ok=True)
    log("Archivos detectados:", {k: [x.name for x in v] for k, v in archivos.items()})
    resumen, adv = {}, []
    t0 = time.time()
    ex_ok = not a.reconstruir
    orden = ["sisagri", "otros", "vbp", "sisap", "siscomex"]
    for fu in [o for o in orden if o in archivos]:
        for f in archivos[fu]:
            log(f"\n▶ {fu.upper()}  ({f.name})")
            n_leidas = 0
            if fu == "sisagri":
                aggs, ubs, cal = [], [], {}
                for chunk in leer_archivo(f, fu, a.max_filas):
                    n_leidas += len(chunk)
                    ag_, ub_, c_ = proc_sisagri(chunk)
                    aggs.append(ag_); ubs.append(ub_)
                    for k, v in c_.items():
                        cal[k] = cal.get(k, 0) + v
                    del chunk
                keys = ["CULTIVO", "ANIO", "MES", "UBIGEO"]
                agg = pd.concat(aggs, ignore_index=True).groupby(keys, sort=False).sum().reset_index()     # junta cortes entre hojas
                ub = pd.concat(ubs).drop_duplicates("UBIGEO", keep="last")
                n, r = guardar_particiones("sisagri", agg, ex_ok)
                ub_old = leer_pq(DATOS / "ubigeo.parquet")
                ub = pd.concat([ub_old, ub]).drop_duplicates("UBIGEO", keep="last") if (ub_old is not None and ex_ok) else ub
                ub.to_parquet(DATOS / "ubigeo.parquet", index=False)
            else:
                df = pd.concat(list(leer_archivo(f, fu, a.max_filas)), ignore_index=True)
                n_leidas = len(df)
                if fu == "otros":
                    agg, cal = proc_otros(df)
                    n, r = guardar_particiones("sisagri_dpto", agg, ex_ok)
                elif fu == "vbp":
                    agg, cal = proc_vbp(df)
                    n, r = guardar_tabla("vbp", agg, ["ANIO", "MESN"], ex_ok)
                elif fu == "sisap":
                    agg, cal = proc_sisap(df)
                    n, r = guardar_tabla("sisap", agg, ["ANIO"], ex_ok)
                else:
                    agg, cal = proc_siscomex(df)
                    n, r = guardar_tabla("comercio", agg, ["ANIO", "MES"], ex_ok)
            fmt = lambda L: [fmt_ym(x) if len(x) == 2 else str(x[0]) for x in L]
            resumen[fu] = dict(archivo=f.name, filas_leidas=int(n_leidas), periodos_nuevos=fmt(n), periodos_reemplazados=fmt(r), calidad=cal)
            for k, v in cal.items():
                if v:
                    adv.append(f"{fu}: {k} = {v:,}")
            log(f"  ✓ períodos nuevos: {len(n)} · reemplazados: {len(r)}")
    man = escribir_manifiesto(resumen, adv, a.reconstruir)
    if not a.conservar:
        dest = entrada / "procesados" / dt.datetime.now().strftime("%Y%m%d_%H%M%S")
        dest.mkdir(parents=True, exist_ok=True)
        for v in archivos.values():
            for f in v:
                shutil.move(str(f), dest / f.name)
    log(f"\n✔ Actualización lista en {time.time() - t0:.0f} s · versión {man['version']}")
    for k, v in man["fuentes"].items():
        log(f"   {k:9s} datos hasta {v['hasta']}  ({v['filas']:,} filas)")
    if adv:
        log("   Avisos:", "; ".join(adv))
    return 0


if __name__ == "__main__":
    sys.exit(main())
