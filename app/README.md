# Perfil productivo y competitivo de cultivos · Perú

Aplicación en **Streamlit** (interfaz), **Folium** (mapas 2D), **Pydeck** (3D) y **Plotly** (gráficos), con datos de SISAGRI, SISAP, SISCOMEX y VBP.

## Ejecutar
```bash
pip install -r requirements.txt
streamlit run app.py
```

## Actualizar los datos (un solo comando)
1. Copia los Excel/CSV nuevos en `entrada/`.
2. `python actualizar.py`   (primera vez o para rehacer todo: `python actualizar.py --reconstruir`)

El script valida las columnas (si falta una, se detiene sin tocar nada), convierte a Parquet, **reemplaza los períodos que vienen en el archivo**,
genera `datos/manifiesto.json` (fecha, «datos hasta», calidad) y la app se recalcula sola. La página **Datos** muestra qué cambió en la última carga.

## Páginas
| Página | Contenido |
|---|---|
| 🏠 Resumen | Indicadores, interpretación automática y ficha de competitividad. Ejemplos rápidos |
| 📍 Territorio | Mapa (clic para acercarte), comparar dos períodos, evolución animada, rankings e interpretaciones |
| 🌎 Comercio y precios | Exportaciones/importaciones (mapa 2D o arcos 3D), precios y VBP |
| 🔮 Proyección y alertas | Proyección 2027–2030 con validación en varios años, simulador y semáforo de alertas |
| 🗄️ Datos | Fuentes, calidad, qué cambió, descargas y notas metodológicas |
| 🧪 Laboratorio | Vista 3D, mapas avanzados, satélite NDVI y comparador de cultivos |

## Estructura
```
app.py            navegación, filtros globales y páginas
actualizar.py     actualización de datos (un comando)
xlsx_stream.py    lector de Excel grande en streaming
datos.py          lectura de la carpeta datos/
analitica.py      proyección, alertas, competitividad e interpretaciones
mapas.py          mapas Folium     vista3d.py   vistas Pydeck     common.py   normalización de cultivos
config/           cultivos.json (permanentes y partidas arancelarias, editable)
datos/            Parquet generados + manifiesto.json
entrada/          aquí van los archivos nuevos
geo/              GeoJSON de Perú y del mundo
tests/            pruebas automáticas (python -m pytest tests -q)
```
