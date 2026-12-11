"""Download raw sources and extract the RV08 annuitant mortality tables.

Run with ``make data``. The original files are kept in ``data/raw/source/`` and the
URL and download date of each one are recorded in ``data/raw/SOURCES.md``.

The Banco de la República minimum-wage Excel is fetched on a best-effort basis: the
server returns an HTML maintenance page when it is down, which is detected and discarded.
"""

from __future__ import annotations

import sys
from pathlib import Path

import pandas as pd
import requests
from bs4 import BeautifulSoup

ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIR = ROOT / "data" / "raw" / "source"
RV08_HTML = SOURCE_DIR / "resolucion_superfinanciera_1555_2010.htm"
RV08_CSV = ROOT / "data" / "raw" / "tabla_mortalidad_rentistas_rv08.csv"
SMMLV_XLSX = SOURCE_DIR / "banrep_salario_minimo_serie_historica.xlsx"

RV08_URL = "https://normativa.colpensiones.gov.co/compilacion/docs/resolucion_superfinanciera_1555_2010.htm"
SMMLV_URL = (
    "https://totoro.banrep.gov.co/analytics/saw.dll?Download&Format=excel2007&Extension=.xlsx"
    "&BypassCache=true&path=%252Fshared%252fSeries%20Estad%25c3%25adsticas_T%252F1.%20Salarios"
    "%252F1.1%20Salario%20m%25C3%25ADnimo%20legal%20en%20Colombia%252F1.1.1.SLR_Serie%20historica"
    "%20IQY&lang=es&NQUser=publico&NQPassword=publico123&SyncOperation=1"
)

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
    return 0


if __name__ == "__main__":
    sys.exit(main())
