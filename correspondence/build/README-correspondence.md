# Tables of Correspondence of the Codes of Canon Law

This folder builds the page **"Tables of Correspondence of the Codes of Canon Law"**
(`Tables of Correspondence of the Codes of Canon Law.html`). It extends the older
Berljak lookup (`Index - Canon concordance.html`, see `README.md`) with two columns:

| Column | Content |
|---|---|
| CIC 1917 | Berljak, as printed |
| CIC 1983 | Berljak, as printed |
| CIC 1983 (2021) | Book VI as revised by *Pascite gregem Dei* (2021); "rev. 2021" marks a canon or paragraph whose number or text changed. Outside Book VI the same CIC 1983 number is repeated (no badge). |
| CCEO | Berljak, CCEO 1990 numbering, as printed |
| CCEO 1990 (2026) | The CCEO as amended through *Mutua concordia* (2026); "rev." with a year marks a CCEO canon or paragraph whose Latin or number changed since 1990. Where nothing was amended, the 1990 number is repeated. |

Every cell of a result table is filled: where there is truly no correspondent the
cell shows "—" (or "-" where Berljak printed "-").

## Files

| File | Kind | Role |
|---|---|---|
| `Berljak_concordance_CIC1983_CCEO1990.txt` | source | Berljak Table I: CIC 1983 ↔ CCEO 1990 |
| `Berljak_concordance_CIC1983_CIC1917.txt` | source | Berljak Table II: CIC 1983 ↔ CIC 1917 |
| `corrections.tsv` | data | Typographical and omission corrections to the Berljak tables |
| `build_db.py` | script | Builds `concordances.db` from the two Berljak text files |
| `concordances.db` | data | SQLite database of the Berljak tables (read-only for the generators) |
| `unparsed.txt` | generated | Rows `build_db.py` could not parse (currently empty) |
| `gen_html.py` | script | Builds the older `Index - Canon concordance.html` (unchanged) |
| `Index - Canon concordance.html` | generated | The older three-column lookup |
| `book6-2021.tsv` | data | Pre-2021 ↔ 2021 Book VI pairings at paragraph/number level, with badges and Gray's notes. Built from Gray's comparison table and checked against the Latin in `sources/` (the build script for it is not in this folder). |
| `sources/cic1917-latin.docx` | source | CIC 1917, Latin (reference only; not read by the scripts) |
| `sources/cic-bookVI-pre2021.html` | source | "CIC multilingue", Book VI, pre-2021 text (used to decide which Book VI canons changed) |
| `sources/cic-bookVI-2021.html` | source | "CIC multilingue", Book VI, 2021 text |
| `sources/cceo-earlier-versions.html` | source | "CCEO multilingue", earlier versions (1990 text) |
| `sources/cceo-current.html` | source | "CCEO multilingue", current text (through *Mutua concordia* 2026) |
| `build_cceo_tables.py` | script | Builds `cceo-amendments.tsv` and `cceo-2026.tsv` from `sources/`, `concordances.db` and `book6-2021.tsv` |
| `cceo-amendments.tsv` | data | Every CCEO unit whose Latin or number changed 1990 → current, with the amending act(s) and badge |
| `cceo-2026.tsv` | data | CIC 1983 (2021) Book VI unit → current CCEO unit, with evidence and status |
| `gen_correspondence.py` | script | Builds the five-column page from `concordances.db`, `book6-2021.tsv`, `cceo-amendments.tsv`, `cceo-2026.tsv` (imports the template of `gen_html.py`, never modifies it) |
| `Tables of Correspondence of the Codes of Canon Law.html` | generated | The page (copy also placed in `~/Downloads` with `--downloads`) |
| `cceo-cico.pdf`, `CICO-NOTES.md` | source / notes | CCEO–CICO comparative table; not used by these scripts |

Gray's *Book VI Comparison* PDF (a private translation) is not in this folder.

## Build, in order

```
python3 build_db.py                           # Berljak txt -> concordances.db (only if the Berljak tables change)
python3 build_cceo_tables.py                  # sources/ + concordances.db + book6-2021.tsv -> cceo-amendments.tsv, cceo-2026.tsv
python3 gen_correspondence.py --downloads     # -> "Tables of Correspondence of the Codes of Canon Law.html" here and in ~/Downloads
```

`build_cceo_tables.py --sources DIR` reads another folder instead of `./sources`.
Python 3 only; no third-party packages.
