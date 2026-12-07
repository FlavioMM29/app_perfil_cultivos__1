# Carpeta de entrada

Copia aquí los archivos **nuevos** (Excel `.xlsx` o `.csv`) y ejecuta, desde la carpeta del proyecto:

    python actualizar.py

Se reconocen por el nombre: `SISAGRI*`, `SISAGRI_OTROS_CULTIVOS*`, `SISAP*`, `SISCOMEX*`, `DATA_VBP*`.
Deben tener las mismas columnas que los archivos originales. Los períodos que vengan en el archivo **reemplazan** a los ya cargados.
Al terminar, los archivos procesados se mueven a `entrada/procesados/`.

Para crear los datos desde cero: `python actualizar.py --reconstruir`.
