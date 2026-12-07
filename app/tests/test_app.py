"""Recorre las páginas de la app con filtros distintos (python -m pytest tests -q)."""
import os
from pathlib import Path

import pytest
import streamlit.components.v1 as comp
import streamlit_folium
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app.py")
comp.html = lambda *a, **k: None                       # no dibujar HTML pesado en las pruebas
streamlit_folium.st_folium = lambda m, *a, **k: {}      # ni los mapas


def abrir(pagina):
    os.environ["PERFIL_PAGINA"] = pagina
    at = AppTest.from_file(APP, default_timeout=240)
    at.run()
    return at


@pytest.mark.parametrize("pagina", ["resumen", "territorio", "comercio", "proyeccion", "datos", "laboratorio"])
def test_paginas_sin_errores(pagina):
    at = abrir(pagina)
    assert not at.exception, [str(e.value) for e in at.exception]


def test_filtros_en_cascada_y_restablecer():
    at = abrir("territorio")
    dep = [w for w in at.sidebar.selectbox if w.label == "Departamento"][0]
    dep.set_value("SAN MARTIN"); at.run()
    assert not at.exception
    [b for b in at.sidebar.button if "Restablecer" in b.label][0].click(); at.run()
    assert [w for w in at.sidebar.selectbox if w.label == "Departamento"][0].value == "Todos"


def test_ejemplo_rapido_cambia_cultivo_y_departamento():
    at = abrir("resumen")
    [b for b in at.button if "Palta" in b.label][0].click(); at.run()
    assert at.sidebar.selectbox[0].value == "PALTA"
    assert [w for w in at.sidebar.selectbox if w.label == "Departamento"][0].value == "LA LIBERTAD"


def test_cultivo_solo_departamental():
    at = abrir("territorio")
    at.sidebar.selectbox[0].set_value("ARANDANO"); at.run()
    assert not at.exception


def test_se_puede_elegir_otro_anio_y_ver_el_anio_completo():
    at = abrir("territorio")
    anio = [w for w in at.sidebar.selectbox if w.label == "Año"][0]
    anios = [int(x) for x in anio.options]
    assert len(anios) > 5                                    # no queda atrapado en el último año
    anio.set_value(str(anios[1])); at.run()                  # un año completo (el 2.º más reciente)
    assert not at.exception
    mes = [w for w in at.sidebar.selectbox if w.label == "Hasta el mes"][0]
    assert len(mes.options) == 12 and mes.value == 12        # enero–diciembre


def test_acumular_varios_anios():
    at = abrir("territorio")
    anio = [w for w in at.sidebar.selectbox if w.label == "Año"][0]
    anio.set_value(str(int(anio.options[1]))); at.run()
    [w for w in at.sidebar.segmented_control if w.key == "f_nac"][0].set_value(3); at.run()
    assert not at.exception
    hero = [m.value for m in at.markdown if 'class="hero"' in m.value]
    assert hero and "–" in hero[0].split("Enero")[1][:60]    # p. ej. «Enero – Diciembre · 2023–2025»
