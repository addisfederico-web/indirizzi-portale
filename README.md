# Strade e numeri civici dei comuni italiani

Tutte le strade e tutti i numeri civici d'Italia, comune per comune, presi dall'**Archivio nazionale
dei numeri civici delle strade urbane (ANNCSU)** di Agenzia delle Entrate e Istat. L'archivio è
certificato dai comuni e viene pubblicato in open data ogni mese; questa repository si aggiorna da sola
il 3 di ogni mese.

| File | Contenuto |
|---|---|
| `dati/stradario/<regione>.csv.gz` | Strade (odonimi) di ogni comune della regione: codice Istat, codice catastale, progressivo nazionale della strada, nome, località, numero di civici, nome nelle lingue minoritarie |
| `dati/civici/<sigla provincia>/<codice Istat>.csv.gz` | Numeri civici del comune: strada, civico, esponente (es. `A`, `bis`), specificità, metrico, coordinate e quota quando il comune le ha inserite, metodo di rilevazione delle coordinate |
| `dati/comuni.csv` | Per ogni comune: strade, civici, civici con coordinate e percentuale |
| `dati/stato.json` | Data dell'estrazione ANNCSU usata |

Note:

- C'è un file per comune, così ogni mese cambiano solo i file dei comuni che hanno modificato qualcosa.
- Le coordinate (longitudine `x` e latitudine `y`, WGS84) sono presenti dove il comune le ha inserite o
  validate: a dicembre 2026 circa tre civici su quattro. `dati/comuni.csv` indica la copertura di ogni comune.
- `progressivo_strada` collega i civici alla strada nello stradario; `progressivo_civico` è
  l'identificativo nazionale del civico.

Fonte: ANNCSU – Agenzia delle Entrate e Istat, open data
(<https://www.anncsu.gov.it>). Elenco dei comuni: Istat.
