"""Lectura de la carpeta datos/ (la genera actualizar.py). Sin dependencias de Streamlit."""
import json
from pathlib import Path

import pandas as pd

DATOS = Path(__file__).resolve().parent / "datos"


def existe() -> bool:
    return (DATOS / "manifiesto.json").exists()


def leer_manifiesto() -> dict:
    ruta = DATOS / "manifiesto.json"
    return json.loads(ruta.read_text(encoding="utf-8")) if ruta.exists() else {}


def leer_catalogo() -> pd.DataFrame:
    return pd.read_parquet(DATOS / "catalogo.parquet")


def leer_ubigeo() -> pd.DataFrame:
    return pd.read_parquet(DATOS / "ubigeo.parquet")


def leer_tabla(nombre: str) -> pd.DataFrame:
    """vbp, sisap o comercio."""
    return pd.read_parquet(DATOS / f"{nombre}.parquet")


def _anio(carpeta: Path) -> int:
    return int(carpeta.name.split("=")[1])


def leer_cultivo(cultivo: str, nivel: str) -> pd.DataFrame:
    """Serie completa de un cultivo (todas las fechas). nivel: 'distrito' o 'departamento'."""
    base = DATOS / ("sisagri" if nivel == "distrito" else "sisagri_dpto")
    partes = []
    for f in sorted(base.glob("ANIO=*/part.parquet")):
        d = pd.read_parquet(f, filters=[("CULTIVO", "==", cultivo)])
        if len(d):
            d = d.drop(columns="CULTIVO")
            d["ANIO"] = _anio(f.parent)
            partes.append(d)
    if not partes:
        return pd.DataFrame()
    df = pd.concat(partes, ignore_index=True)
    if nivel == "distrito":
        df = df.merge(leer_ubigeo(), on="UBIGEO", how="left")
    else:
        df["UBIGEO"], df["PROVINCIA"], df["DISTRITO"] = None, None, None
    df["MES"], df["ANIO"] = df.MES.astype(int), df.ANIO.astype(int)
    return df


def leer_todos(anios, excluir=()) -> pd.DataFrame:
    """Todos los cultivos con detalle distrital para los años dados (producción, valor y cosecha por distrito)."""
    anios = set(int(a) for a in anios)
    partes = []
    for f in sorted((DATOS / "sisagri").glob("ANIO=*/part.parquet")):
        if _anio(f.parent) in anios:
            partes.append(pd.read_parquet(f, columns=["CULTIVO", "MES", "UBIGEO", "PRODUCCION", "PXP", "COSECHA"]))
    if not partes:
        return pd.DataFrame(columns=["CULTIVO", "MES", "UBIGEO", "PRODUCCION", "PXP", "COSECHA"])
    out = pd.concat(partes, ignore_index=True)
    if len(excluir):
        out = out[~out.CULTIVO.isin(list(excluir))]
    out["MES"] = out.MES.astype(int)
    return out
