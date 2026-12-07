"""Lectura de archivos .xlsx grandes en streaming (sin cargar todo en memoria).

Soporta texto en línea (inlineStr) y cadenas compartidas (sharedStrings). Si el archivo es muy grande y tiene el formato habitual
de SISAGRI (texto + números en cada fila), usa una vía rápida; ante cualquier fila rara, cae a una lectura alineada por columna.
"""
import codecs
import html
import re
import zipfile

import pandas as pd

_CEL = re.compile(r'<c r="([A-Z]+)\d+"([^>]*?)(?:/>|>(.*?)</c>)', re.S)
_T = re.compile(r"<t[^>]*>(.*?)</t>", re.S)
_V = re.compile(r"<v>(.*?)</v>", re.S)
_TXT = re.compile(r"<t[^>]*>(.*?)</t>", re.S)      # vía rápida: celdas de texto en línea
_NUM = re.compile(r"<v>(.*?)</v>")                  # vía rápida: celdas numéricas


def _letra(col: str) -> int:
    n = 0
    for ch in col:
        n = n * 26 + ord(ch) - 64
    return n - 1


def hojas(z):
    nombres = [n for n in z.namelist() if re.match(r"xl/worksheets/sheet\d+\.xml$", n)]
    return sorted(nombres, key=lambda s: int(re.findall(r"\d+", s)[-1]))


def cadenas_compartidas(z):
    if "xl/sharedStrings.xml" not in z.namelist():
        return []
    xml = z.read("xl/sharedStrings.xml").decode("utf-8")
    return [html.unescape("".join(_T.findall(si))) for si in re.findall(r"<si>(.*?)</si>", xml, re.S)]


def filas_xml(z, nombre, bloque=1 << 24):
    """Itera el XML de una hoja fila por fila (cada elemento es el texto de un <row>)."""
    dec = codecs.getincrementaldecoder("utf-8")(errors="ignore")
    buf = ""
    with z.open(nombre) as f:
        while True:
            ch = f.read(bloque)
            if not ch:
                break
            buf += dec.decode(ch)
            partes = buf.split("</row>")
            buf = partes.pop()
            yield from partes


def _valor_celda(attr, inner, ss):
    if not inner:
        return None
    if 't="inlineStr"' in attr:
        m = _T.search(inner)
        return html.unescape(m.group(1)) if m else ""
    m = _V.search(inner)
    if not m:
        return None
    v = m.group(1)
    if 't="s"' in attr:
        i = int(v)
        return ss[i] if i < len(ss) else ""
    if 't="str"' in attr:
        return html.unescape(v)
    try:
        return float(v)
    except ValueError:
        return html.unescape(v)


def fila_alineada(fila, ss, ncols):
    vals = [None] * ncols
    for col, attr, inner in _CEL.findall(fila):
        i = _letra(col)
        if i < ncols:
            vals[i] = _valor_celda(attr, inner, ss)
    return vals


def _encabezado(z, ss):
    for fila in filas_xml(z, hojas(z)[0]):
        celdas = _CEL.findall(fila)
        if celdas:
            n = max(_letra(c[0]) for c in celdas) + 1
            return [("" if v is None else str(v)).strip() for v in fila_alineada(fila, ss, n)]
    raise ValueError("El archivo no tiene filas")


def _construir(cab, es_txt, grande, filas, malas, t_rows, v_rows):
    n = len(cab)
    if grande and t_rows:
        cols_t = [cab[i] for i in range(n) if es_txt[i]]
        cols_v = [cab[i] for i in range(n) if not es_txt[i]]
        df = pd.concat([pd.DataFrame(t_rows, columns=cols_t), pd.DataFrame(v_rows, columns=cols_v)], axis=1)[cab]
        for c in cols_t:
            df[c] = df[c].map({u: html.unescape(u) for u in df[c].unique()})
        for c in cols_v:
            df[c] = pd.to_numeric(df[c], errors="coerce")
        if malas:
            df = pd.concat([df, pd.DataFrame(malas, columns=cab)], ignore_index=True)
        return df
    return pd.DataFrame(filas + malas, columns=cab)


def leer_hojas(path, rapido_desde_mb=40, progreso=None, max_filas=None):
    """Genera un DataFrame por hoja (la 1.ª fila de la 1.ª hoja es el encabezado). Así nunca hay más de una hoja en memoria."""
    z = zipfile.ZipFile(path)
    ss = cadenas_compartidas(z)
    cab = _encabezado(z, ss)
    n = len(cab)
    grande = sum(z.getinfo(h).file_size for h in hojas(z)) > rapido_desde_mb * 1e6
    es_txt, tipos, cab_visto, total = None, None, False, 0
    for ih, hoja in enumerate(hojas(z)):
        filas, malas, t_rows, v_rows = [], [], [], []
        for fila in filas_xml(z, hoja):
            if "<c " not in fila:
                continue
            if ih == 0 and not cab_visto:             # primera fila = encabezado
                cab_visto = True
                continue
            total += 1
            if max_filas and total > max_filas:
                break
            if grande:
                if es_txt is None:
                    celdas = _CEL.findall(fila)
                    if len(celdas) == n:
                        es_txt = ['t="inlineStr"' in c[1] for c in celdas]
                        compartidas = any('t="s"' in c[1] or 't="str"' in c[1] for c in celdas)
                        tipos = None if compartidas else (sum(es_txt), n - sum(es_txt))
                if tipos:
                    t, v = _TXT.findall(fila), _NUM.findall(fila)
                    if (len(t), len(v)) == tipos:
                        t_rows.append(t); v_rows.append(v)
                        continue
            vals = fila_alineada(fila, ss, n)
            if [("" if x is None else str(x)).strip() for x in vals] == cab:     # encabezado repetido en otra hoja
                continue
            (malas if grande else filas).append(vals)
        df = _construir(cab, es_txt, grande, filas, malas, t_rows, v_rows)
        if progreso:
            progreso(f"  hoja {ih + 1}/{len(hojas(z))}: {len(df):,} filas")
        if len(df):
            yield df
        if max_filas and total >= max_filas:
            break


def leer_xlsx(path, rapido_desde_mb=40, progreso=None, max_filas=None):
    """Lee todo el archivo en un solo DataFrame (para archivos que caben en memoria)."""
    partes = list(leer_hojas(path, rapido_desde_mb, progreso, max_filas))
    return pd.concat(partes, ignore_index=True) if partes else pd.DataFrame()
