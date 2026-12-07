"""Pruebas del sistema de actualización (python -m pytest tests -q). Usan archivos Excel diminutos creados al vuelo."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

import pandas as pd
import pytest
from openpyxl import Workbook

RAIZ = Path(__file__).resolve().parents[1]
CAB = ["AÑO", "MES", "COD_UBIGEO", "DEPARTAMENTO", "PROVINCIA", "DISTRITO", "COD_PRODUCTO", "PRODUCTO", "SIEMBRA", "COSECHA", "PRODUCCION", "VERDE_ACTUAL", "PRECIO_CHACRA"]


def excel(ruta, filas, cab=CAB):
    wb = Workbook()
    ws = wb.active
    ws.append(cab)
    for f in filas:
        ws.append(f)
    wb.save(ruta)


def fila(anio, mes, prod, precio=2.0, ubigeo="010101", producto="PALTA HASS"):
    return [str(anio), f"{mes:02d}", ubigeo, "AMAZONAS", "CHACHAPOYAS", "CHACHAPOYAS", "1", producto, 0.0, 10.0, prod, 5.0, precio]


@pytest.fixture()
def proyecto(tmp_path):
    for f in ("actualizar.py", "common.py", "xlsx_stream.py"):
        shutil.copy(RAIZ / f, tmp_path / f)
    (tmp_path / "entrada").mkdir()
    return tmp_path


def correr(p, *args):
    return subprocess.run([sys.executable, "actualizar.py", *args], cwd=p, capture_output=True, text=True)


def leer_sisagri(p):
    return pd.concat([pd.read_parquet(f).assign(ANIO=int(f.parent.name.split("=")[1])) for f in (p / "datos/sisagri").glob("ANIO=*/part.parquet")])


def test_carga_inicial_y_mes_nuevo(proyecto):
    excel(proyecto / "entrada/SISAGRI.xlsx", [fila(2026, 1, 100), fila(2026, 2, 200)])
    r = correr(proyecto, "--conservar")
    assert r.returncode == 0, r.stderr
    man = json.loads((proyecto / "datos/manifiesto.json").read_text(encoding="utf-8"))
    assert man["fuentes"]["sisagri"]["hasta"] == "2026-02"
    # llega marzo
    excel(proyecto / "entrada/SISAGRI.xlsx", [fila(2026, 3, 300)])
    assert correr(proyecto, "--conservar").returncode == 0
    d = leer_sisagri(proyecto)
    assert sorted(d.MES.unique()) == [1, 2, 3] and d.PRODUCCION.sum() == 600
    man = json.loads((proyecto / "datos/manifiesto.json").read_text(encoding="utf-8"))
    assert man["fuentes"]["sisagri"]["hasta"] == "2026-03"
    assert man["ultima_carga"]["sisagri"]["periodos_nuevos"] == ["2026-03"]


def test_correccion_reemplaza_sin_duplicar(proyecto):
    excel(proyecto / "entrada/SISAGRI.xlsx", [fila(2026, 1, 100), fila(2026, 2, 200)])
    correr(proyecto, "--conservar")
    excel(proyecto / "entrada/SISAGRI.xlsx", [fila(2026, 2, 250)])        # la fuente corrige febrero
    assert correr(proyecto, "--conservar").returncode == 0
    d = leer_sisagri(proyecto).sort_values("MES")
    assert list(d.PRODUCCION) == [100, 250] and len(d) == 2
    man = json.loads((proyecto / "datos/manifiesto.json").read_text(encoding="utf-8"))
    assert man["ultima_carga"]["sisagri"]["periodos_reemplazados"] == ["2026-02"]


def test_columna_faltante_no_modifica_nada(proyecto):
    excel(proyecto / "entrada/SISAGRI.xlsx", [fila(2026, 1, 100)])
    correr(proyecto, "--conservar")
    antes = leer_sisagri(proyecto).PRODUCCION.sum()
    cab_mala = [c for c in CAB if c != "PRODUCCION"]
    excel(proyecto / "entrada/SISAGRI.xlsx", [[x for x, c in zip(fila(2026, 4, 999), CAB) if c != "PRODUCCION"]], cab_mala)
    r = correr(proyecto, "--conservar")
    assert r.returncode != 0 and "faltan las columnas" in (r.stdout + r.stderr)
    assert leer_sisagri(proyecto).PRODUCCION.sum() == antes


def test_variedades_se_agrupan_en_un_cultivo(proyecto):
    excel(proyecto / "entrada/SISAGRI.xlsx", [fila(2026, 1, 100, producto="PALTA HASS"), fila(2026, 1, 50, producto="PALTA FUERTE", ubigeo="010102")])
    correr(proyecto, "--conservar")
    d = leer_sisagri(proyecto)
    assert set(d.CULTIVO) == {"PALTA"} and d.PRODUCCION.sum() == 150
