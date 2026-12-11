"""Download raw sources and build the processed raw tables.

Run with ``make data``. The original files are kept in ``data/raw/source/`` and the
URL and download date of each one are recorded in ``data/raw/SOURCES.md``. Files that
are already archived are parsed in place, so the outputs are reproducible offline.

Outputs:
- ``tabla_mortalidad_rentistas_rv08.csv``: RV08 tables (Superfinanciera, Res. 1555/2010).
- ``salario_minimo_historico.csv``: monthly minimum wage in COP by year, with its decree.
- ``inflacion_ipc_anual.csv``: December-to-December CPI inflation (DANE).
- ``historico_smmlv_ipc.csv``: minimum-wage increase of year t vs CPI inflation of t-1.

The Banco de la República minimum-wage Excel is fetched on a best-effort basis: the
server returns an HTML maintenance page when it is down, which is detected and discarded.
"""

from __future__ import annotations

import sys
from pathlib import Path

import openpyxl
import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "data" / "raw" / "source"
RV08_HTML = SOURCE_DIR / "resolucion_superfinanciera_1555_2010.htm"
RV08_CSV = ROOT / "data" / "raw" / "tabla_mortalidad_rentistas_rv08.csv"
SMMLV_XLSX = SOURCE_DIR / "banrep_salario_minimo_serie_historica.xlsx"
SMMLV_HTML = SOURCE_DIR / "actualicese_historico_salario_minimo.html"
IPC_VAR_XLSX = SOURCE_DIR / "dane_anex-IPC-Variacion-nov2026.xlsx"
IPC_IDX_XLSX = SOURCE_DIR / "dane_anex-IPC-Indices-nov2026.xlsx"
RAW_DIR = ROOT / "data" / "raw"
SMMLV_CSV = RAW_DIR / "salario_minimo_historico.csv"
IPC_CSV = RAW_DIR / "inflacion_ipc_anual.csv"
HISTORY_CSV = RAW_DIR / "historico_smmlv_ipc.csv"

RV08_URL = "https://normativa.colpensiones.gov.co/compilacion/docs/resolucion_superfinanciera_1555_2010.htm"
SMMLV_URL = (
    "https://totoro.banrep.gov.co/analytics/saw.dll?Download&Format=excel2007&Extension=.xlsx"
    "&BypassCache=true&path=%252Fshared%252fSeries%20Estad%25c3%25adsticas_T%252F1.%20Salarios"
    "%252F1.1%20Salario%20m%25C3%25ADnimo%20legal%20en%20Colombia%252F1.1.1.SLR_Serie%20historica"
    "%20IQY&lang=es&NQUser=publico&NQPassword=publico123&SyncOperation=1"
)

SMMLV_HTML_URL = "https://actualicese.com/historico-del-salario-minimo-y-el-auxilio-de-transporte/"
DANE_IPC_BASE = "https://www.dane.gov.co/files/operaciones/IPC/nov2026/"
# Last month covered by the archived DANE annex; a year counts only if December is published.
IPC_LAST_YEAR, IPC_LAST_MONTH = 2026, 11

# Table order in the resolution: men first, then women (checked against the headings).
SEX_BY_TABLE = {0: "h", 1: "m"}
EXPECTED_HEADINGS = {0: "RENTISTAS HOMBRES", 1: "RENTISTAS MUJERES"}


def _to_number(text: str) -> float:
    return float(text.replace(",", "").strip())


def parse_rv08(html: bytes) -> pd.DataFrame:
    """Parse the two RV08 tables (men, women) from the resolution HTML.

    Returns one row per age with columns ``edad, lx_h, dx_h, qx_h, lx_m, dx_m, qx_m``.
    The published e°(x) column is dropped: it is derived and recomputed in ``rentas``.
    """
    soup = BeautifulSoup(html, "lxml")
    tables = soup.find_all("table")
    frames = []
    for idx, sex in SEX_BY_TABLE.items():
        table = tables[idx]
        heading = table.find_previous(string=lambda s: s and "TABLA DE MORTALIDAD" in s)
        if heading is None or EXPECTED_HEADINGS[idx] not in heading:
            raise ValueError(f"Table {idx} is not preceded by '{EXPECTED_HEADINGS[idx]}'")
        records = []
        for row in table.find_all("tr")[1:]:
            cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
            if not cells or not cells[0].isdigit():
                continue
            records.append(
                {
                    "edad": int(cells[0]),
                    f"lx_{sex}": _to_number(cells[1]),
                    f"dx_{sex}": _to_number(cells[2]),
                    f"qx_{sex}": _to_number(cells[3]),
                }
            )
        frames.append(pd.DataFrame(records).set_index("edad"))
    out = frames[0].join(frames[1], how="outer").reset_index()
    for col in out.columns:
        if col.startswith(("lx_", "dx_")):
            out[col] = out[col].astype("int64")
    return out


def parse_minimum_wage(html: bytes) -> pd.DataFrame:
    """Parse the minimum-wage history table (year, COP value, decree) from Actualícese.

    The published percentage change is rounded to one or two decimals, so the increase is
    recomputed from the COP values in :func:`build_history` instead of being read.
    """
    soup = BeautifulSoup(html, "lxml")
    table = soup.find_all("table")[0]
    header = [c.get_text(" ", strip=True) for c in table.find_all("tr")[0].find_all(["td", "th"])]
    if header[:2] != ["Año", "Salario mínimo mensual"]:
        raise ValueError(f"Unexpected minimum-wage table header: {header}")
    records = []
    for row in table.find_all("tr")[2:]:
        cells = [c.get_text(" ", strip=True) for c in row.find_all(["td", "th"])]
        if not cells or not cells[0].isdigit():
            continue
        records.append(
            {
                "anio": int(cells[0]),
                "smmlv_cop": int(cells[1].replace("$", "").replace(".", "").strip()),
                "variacion_publicada_pct": float(cells[2].replace("%", "").replace(",", ".")),
                "decreto": cells[3],
            }
        )
    return pd.DataFrame(records).sort_values("anio").reset_index(drop=True)


def _sheet_rows(path: Path) -> list[tuple]:
    workbook = openpyxl.load_workbook(path, read_only=True, data_only=True)
    return list(workbook.worksheets[0].iter_rows(values_only=True))


def parse_dane_inflation(variation_xlsx: Path, index_xlsx: Path) -> pd.DataFrame:
    """Annual December-to-December CPI inflation from the DANE annexes.

    Reads the "En año corrido" row of the variations annex (its December value is the
    Dec-Dec inflation) and keeps only years whose December is published. Also returns the
    inflation recomputed from the December index levels, for validation.
    """
    var_rows = _sheet_rows(variation_xlsx)
    header = next(r for r in var_rows if r[0] == "Mes")
    ytd = next(r for r in var_rows if r[0] == "En año corrido")
    idx_rows = _sheet_rows(index_xlsx)
    idx_header = next(r for r in idx_rows if r[0] == "Mes")
    december = next(r for r in idx_rows if r[0] == "Diciembre")
    dec_index = {y: v for y, v in zip(idx_header[1:], december[1:], strict=False) if y and v}

    records = []
    for year, value in zip(header[1:], ytd[1:], strict=False):
        if year is None or value is None:
            continue
        if (year, 12) > (IPC_LAST_YEAR, IPC_LAST_MONTH):
            continue  # year-to-date figure, December not yet published
        prev, curr = dec_index.get(year - 1), dec_index.get(year)
        from_index = (curr / prev - 1) * 100 if prev and curr else None
        records.append(
            {"anio": int(year), "inflacion_ipc_pct": float(value), "desde_indice_pct": from_index}
        )
    return pd.DataFrame(records)


def build_history(wages: pd.DataFrame, inflation: pd.DataFrame) -> pd.DataFrame:
    """Pair the minimum-wage increase of year t with the CPI inflation of year t-1.

    That is the inflation in force when the year-t minimum wage is decreed and the one by
    which pensions above the minimum are adjusted in year t (Ley 100 de 1993, art. 14).
    Only years with both figures are kept.
    """
    w = wages.sort_values("anio").copy()
    w["incremento_smmlv_pct"] = (w["smmlv_cop"] / w["smmlv_cop"].shift(1) - 1) * 100
    lagged = inflation[["anio", "inflacion_ipc_pct"]].assign(anio=lambda d: d["anio"] + 1)
    out = w[["anio", "incremento_smmlv_pct"]].merge(lagged, on="anio", how="inner").dropna()
    out["incremento_smmlv_pct"] = out["incremento_smmlv_pct"].round(4)
    return out.reset_index(drop=True)


def download(url: str, dest: Path, timeout: int = 120) -> bytes:
    resp = requests.get(url, timeout=timeout)
    resp.raise_for_status()
    dest.write_bytes(resp.content)
    return resp.content


def fetch_smmlv() -> bool:
    """Try to download the minimum-wage Excel; return False if the server is unavailable."""
    try:
        resp = requests.get(SMMLV_URL, timeout=120)
        resp.raise_for_status()
    except requests.RequestException as exc:
        print(f"[smmlv] download failed: {exc}")
        return False
    if not resp.content.startswith(b"PK"):  # xlsx files are zip archives
        print("[smmlv] server returned HTML instead of xlsx (maintenance page?); skipped")
        return False
    SMMLV_XLSX.write_bytes(resp.content)
    print(f"[smmlv] saved {SMMLV_XLSX.relative_to(ROOT)}")
    return True


def main() -> int:
    SOURCE_DIR.mkdir(parents=True, exist_ok=True)
    html = RV08_HTML.read_bytes() if RV08_HTML.exists() else download(RV08_URL, RV08_HTML)
    table = parse_rv08(html)
    table.to_csv(RV08_CSV, index=False)
    print(f"[rv08] {len(table)} ages ({table.edad.min()}-{table.edad.max()}) -> {RV08_CSV.name}")
    fetch_smmlv()

    html = SMMLV_HTML.read_bytes() if SMMLV_HTML.exists() else download(SMMLV_HTML_URL, SMMLV_HTML)
    wages = parse_minimum_wage(html)
    wages.to_csv(SMMLV_CSV, index=False)
    print(f"[smmlv] {len(wages)} years ({wages.anio.min()}-{wages.anio.max()}) -> {SMMLV_CSV.name}")

    for path in (IPC_VAR_XLSX, IPC_IDX_XLSX):
        if not path.exists():
            download(DANE_IPC_BASE + path.name.removeprefix("dane_"), path)
    inflation = parse_dane_inflation(IPC_VAR_XLSX, IPC_IDX_XLSX)
    inflation.to_csv(IPC_CSV, index=False)
    print(f"[ipc] {len(inflation)} years ({inflation.anio.min()}-{inflation.anio.max()})")

    history = build_history(wages, inflation)
    history.to_csv(HISTORY_CSV, index=False)
    print(f"[history] {len(history)} years ({history.anio.min()}-{history.anio.max()})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
