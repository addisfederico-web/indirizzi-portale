"""Strade e numeri civici di tutti i comuni italiani dall'Archivio nazionale dei numeri civici
delle strade urbane (ANNCSU, Agenzia delle Entrate e Istat), aggiornato ogni mese.

Uscite:
  dati/stradario/<regione>.csv.gz        strade (odonimi) di ogni comune della regione
  dati/civici/<prov>/<istat>.csv.gz      numeri civici del comune, con nome della strada e coordinate
                                         quando il comune le ha inserite
  dati/comuni.csv                        per comune: strade, civici, civici con coordinate
  dati/stato.json                        data dell'estrazione ANNCSU usata

Un file per comune: ogni mese cambiano solo i file dei comuni che hanno modificato qualcosa.
"""
from __future__ import annotations

import csv
import gzip
import io
import json
import re
import shutil
import sys
import tempfile
import zipfile
from collections import defaultdict
from pathlib import Path

import requests

FONTE = "https://anncsu.open.agenziaentrate.gov.it/age-inspire/opendata/anncsu/getds.php?"
COMUNI_ISTAT = "https://www.istat.it/storage/codici-unita-amministrative/Elenco-comuni-italiani.csv"
DATI = Path("dati")
HEADERS = {"User-Agent": "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"}

COLONNE_STRADE = ["codice_istat", "codice_catastale", "progressivo_strada", "codice_comunale", "odonimo",
                  "localita", "civici", "dizione_lingua1", "dizione_lingua2"]
COLONNE_CIVICI = ["progressivo_strada", "odonimo", "localita", "progressivo_civico", "civico", "esponente",
                  "specificita", "metrico", "x", "y", "quota", "metodo"]


def scarica(codice: str, dest: Path) -> str:
    """Scarica uno zip ANNCSU su disco; restituisce il nome del file (contiene la data dell'estrazione)."""
    for tentativo in range(4):
        try:
            with requests.get(FONTE + codice, headers=HEADERS, timeout=600, stream=True) as r:
                r.raise_for_status()
                with dest.open("wb") as f:
                    shutil.copyfileobj(r.raw, f, 1 << 20)
                if zipfile.is_zipfile(dest):
                    return r.headers.get("content-disposition", "")
        except requests.RequestException as e:
            print(f"{codice}: tentativo {tentativo + 1} non riuscito ({e})", flush=True)
    raise RuntimeError(f"{codice}: download non riuscito")


def righe_zip(path: Path):
    with zipfile.ZipFile(path) as z:
        nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        print(f"  {nome}", flush=True)
        with z.open(nome) as fh:
            rd = csv.DictReader(io.TextIOWrapper(fh, encoding="utf-8-sig", errors="replace", newline=""), delimiter=";")
            yield from rd


def province_e_regioni() -> tuple[dict, dict]:
    """codice Istat del comune -> sigla provincia, -> nome regione (cartelle e file di uscita)."""
    r = requests.get(COMUNI_ISTAT, headers=HEADERS, timeout=120)
    r.raise_for_status()
    rd = csv.reader(io.StringIO(r.content.decode("cp1252", errors="replace")), delimiter=";")
    next(rd)
    prov, reg = {}, {}
    for x in rd:
        if len(x) > 14 and x[4].isdigit():
            prov[x[4].zfill(6)] = x[14].strip()
            reg[x[4].zfill(6)] = re.sub(r"[^a-z]+", "_", x[10].split("/")[0].strip().lower()).strip("_")
    return prov, reg


def scrivi_gz(path: Path, colonne: list[str], righe: list[list]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    with gzip.GzipFile(tmp, "wb", mtime=0) as g, io.TextIOWrapper(g, encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(colonne)
        w.writerows(righe)
    tmp.replace(path)


def num(v: str) -> str:
    v = (v or "").strip().replace(",", ".")
    try:
        return f"{float(v):.7f}".rstrip("0").rstrip(".") if v else ""
    except ValueError:
        return ""


def main() -> int:
    prov, reg = province_e_regioni()
    print(f"Comuni Istat: {len(prov)}", flush=True)
    lavoro = Path(tempfile.mkdtemp())
    data_estrazione = ""

    # ---- stradario
    disp = scarica("STRAD_ITA", lavoro / "strad.zip")
    m = re.search(r"(\d{8})", disp)
    data_estrazione = m.group(1) if m else ""
    strade_per_regione: dict[str, list] = defaultdict(list)
    strade_comune: dict[str, int] = defaultdict(int)
    for x in righe_zip(lavoro / "strad.zip"):
        ist = (x.get("CODICE_ISTAT") or "").strip().zfill(6)
        if ist not in reg:
            continue
        strade_per_regione[reg[ist]].append([
            ist, x.get("CODICE_COMUNE", "").strip(), x.get("PROGRESSIVO_NAZIONALE", "").strip(),
            x.get("CODICE_COMUNALE", "").strip(), x.get("ODONIMO", "").strip(), x.get("LOCALITA'", "").strip(),
            x.get("TOTALE_ACCESSI", "").strip(), x.get("DIZIONE_LINGUA1", "").strip(), x.get("DIZIONE_LINGUA2", "").strip(),
        ])
        strade_comune[ist] += 1
    (lavoro / "strad.zip").unlink()
    cartella = DATI / "stradario"
    for vecchio in cartella.glob("*.csv.gz"):
        if vecchio.name[:-7] not in strade_per_regione:
            vecchio.unlink()
    for regione, righe in strade_per_regione.items():
        righe.sort(key=lambda r: (r[0], r[4], r[2]))
        scrivi_gz(cartella / f"{regione}.csv.gz", COLONNE_STRADE, righe)
    print(f"Strade: {sum(strade_comune.values())} in {len(strade_comune)} comuni", flush=True)
    del strade_per_regione

    # ---- numeri civici: prima smistati su disco per provincia, poi un file per comune
    scarica("INDIR_ITA", lavoro / "indir.zip")
    civici_comune: dict[str, int] = defaultdict(int)
    coord_comune: dict[str, int] = defaultdict(int)
    estremi = [180.0, 90.0, -180.0, -90.0]
    smistati = lavoro / "province"
    smistati.mkdir()
    aperti: dict[str, tuple] = {}
    for x in righe_zip(lavoro / "indir.zip"):
        ist = (x.get("CODICE_ISTAT") or "").strip().zfill(6)
        if ist not in prov:
            continue
        cx, cy = num(x.get("COORD_X_COMUNE")), num(x.get("COORD_Y_COMUNE"))
        if cx and cy:
            coord_comune[ist] += 1
            fx, fy = float(cx), float(cy)
            estremi = [min(estremi[0], fx), min(estremi[1], fy), max(estremi[2], fx), max(estremi[3], fy)]
        sigla = prov[ist].lower()
        if sigla not in aperti:
            fh = (smistati / f"{sigla}.csv").open("w", newline="", encoding="utf-8")
            aperti[sigla] = (fh, csv.writer(fh))
        aperti[sigla][1].writerow([
            ist, x.get("PROGRESSIVO_NAZIONALE", "").strip(), x.get("ODONIMO", "").strip(), x.get("LOCALITA'", "").strip(),
            x.get("PROGRESSIVO_ACCESSO", "").strip(), x.get("CIVICO", "").strip(), x.get("ESPONENTE", "").strip(),
            x.get("SPECIFICITA", "").strip(), x.get("METRICO", "").strip(), cx, cy, x.get("QUOTA", "").strip(),
            x.get("METODO", "").strip(),
        ])
        civici_comune[ist] += 1
    for fh, _ in aperti.values():
        fh.close()
    (lavoro / "indir.zip").unlink()

    scritti: set[Path] = set()
    for file_prov in sorted(smistati.glob("*.csv")):
        per_comune: dict[str, list] = defaultdict(list)
        with file_prov.open(encoding="utf-8", newline="") as f:
            for r in csv.reader(f):
                per_comune[r[0]].append(r[1:])
        for ist, righe in per_comune.items():
            righe.sort(key=lambda r: (r[1], r[4].zfill(6) if r[4].isdigit() else r[4], r[5], r[3]))
            path = DATI / "civici" / file_prov.stem / f"{ist}.csv.gz"
            scrivi_gz(path, COLONNE_CIVICI, righe)
            scritti.add(path)
        file_prov.unlink()
    for vecchio in (DATI / "civici").glob("*/*.csv.gz"):
        if vecchio not in scritti:
            vecchio.unlink()
    shutil.rmtree(lavoro, ignore_errors=True)
    print(f"Civici: {sum(civici_comune.values())} in {len(civici_comune)} comuni, "
          f"con coordinate: {sum(coord_comune.values())} | x {estremi[0]}..{estremi[2]}, y {estremi[1]}..{estremi[3]}",
          flush=True)

    with (DATI / "comuni.csv").open("w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["codice_istat", "sigla_provincia", "strade", "civici", "civici_con_coordinate", "percentuale_coordinate"])
        for ist in sorted(prov):
            c = civici_comune.get(ist, 0)
            w.writerow([ist, prov[ist], strade_comune.get(ist, 0), c, coord_comune.get(ist, 0),
                        round(100 * coord_comune.get(ist, 0) / c, 1) if c else ""])
    (DATI / "stato.json").write_text(json.dumps({"estrazione_anncsu": data_estrazione}, indent=1) + "\n", encoding="utf-8")
    if sum(civici_comune.values()) < 1_000_000:
        print("Troppi pochi civici: estrazione incompleta", flush=True)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
