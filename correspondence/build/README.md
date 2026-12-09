# Canon cross-reference (CIC 1917 / CIC 1983 / CCEO 1990)

A local SQLite lookup built from Matija Berljak's comparative tables (*[Usporedni popis kanona](https://www.iuscangreg.it/tavolecomparative.php?lang=EN)*) in the Croatian edition of the Code of Canon Law, pp. 1086–1162. The Gasparri *fontes* are not included.

To rebuild the database from the two source text files in this directory:

```
python3 build_db.py
```

That regenerates `concordances.db` and `unparsed.txt`.

## Files

| File | Role |
|---|---|
| `Berljak_concordance_CIC1983_CCEO1990.txt` | Table I: CIC 1983 ↔ CCEO 1990 (pp. 1086–1121) |
| `Berljak_concordance_CIC1983_CIC1917.txt` | Table II: CIC 1983 ↔ CIC 1917 (pp. 1122–1162) |
| `build_db.py` | Parser and schema; safe to re-run |
| `concordances.db` | The SQLite database |
| `unparsed.txt` | Rows the parser would not guess at |
| `corrections.tsv` | Explicit typographical and omission corrections, with source and reason |
| `gen_html.py` | Builds the standalone `Index - Canon concordance.html` lookup |
| `cceo-cico.pdf` | CCEO–CICO comparative table (Ukrainian *Putivnyk po Skhidnomu Kodeksu*, pp. 740–750); not yet loaded into the database or the HTML lookup |
| `CICO-NOTES.md` | Abbreviation key, layout, and parsing notes for that table |

## Schema

Canon and paragraph references are stored as Berljak printed them (`24 § 1`, `13 §§ 2-3`, `29-35`, `1323,4`, `-` for no correspondent). Croatian *i* means “and”. Integer columns hold the first (and, for a leading range, last) canon number, for numeric lookup. `canon_index` lists every canon number mentioned in a field, including later items in a list and inclusive ranges.

**`cic1983_cceo`** — one row per printed pair, from either side of the table.

- `cic1983`, `cceo` (TEXT), `note` (TEXT, unused at present)
- `cic1983_num`, `cic1983_num_to`, `cceo_num`, `cceo_num_to` (INTEGER; null when the field is `-`)
- `direction` — `1983→1990` or `1990→1983`
- `src_line` — line number in the CCEO source file

**`cic1983_cic1917`** — the same shape, with `cic1917` in place of `cceo`, and `direction` `1983→1917` or `1917→1983`.

**`canon_index`** — `(table_name, row_id, code, canon)` where `code` is `cic1983`, `cceo`, or `cic1917`.

**`cic1917_cceo`** (view) — 1917 and CCEO references that share a 1983 canon *number* (paragraphs are ignored in the join). This is a convenient through-1983 link, not a claim that the two correspondents are identical in scope.

## Example queries

Correspondents of 1983 cc. 10 and 124 in the CCEO (the pairs Gray and Soule note for *Cod.* 1.14.5):

```sql
SELECT cic1983, cceo, direction
FROM cic1983_cceo
WHERE cic1983_num IN (10, 124)
  AND direction = '1983→1990'
ORDER BY cic1983_num;
-- 10  → 1495
-- 124 → 931
```

1917 correspondent of 1983 c. 10, and the reverse:

```sql
SELECT cic1983, cic1917, direction
FROM cic1983_cic1917
WHERE (cic1983_num = 10 AND direction = '1983→1917')
   OR (cic1917_num = 10 AND direction = '1917→1983');
-- 1983 c. 10 → 1917 c. 11
-- 1917 c. 10 → 1983 c. 9
```

CCEO correspondents reached through a 1917 canon (here 1917 c. 8):

```sql
SELECT cic1917, cic1983_num, cceo
FROM cic1917_cceo
WHERE cic1917_num = 8;
```

For a paragraph-level row rather than a whole-canon search, match the text column (`cic1983 = '8 § 1'`). To find a canon that occurs only in a list or range, use `canon_index`.


## Corrections

A few typographical errors and skipped canons in the extracted Berljak tables are recorded in `corrections.tsv` and loaded into a `corrections` table (and into the main pair tables) at build time. Each row notes the source of the fix: usually Berljak's other column, confirmed against J. Gray's tables linked from the PUG comparative-tables page. Rebuild with `python3 build_db.py`, which also regenerates the HTML lookup.

## Coverage and leftover rows

After a successful rebuild the parser records both directions of both tables, covering every canon of all three codes with four exceptions that Berljak (or the extraction) simply skips, and four source lines left in `unparsed.txt` rather than corrected by guesswork:

- 1983 c. 1025 does not appear in the 1983→1990 column (1024 is followed by 1026). It does appear on the CCEO side.
- 1983 c. 65 does not appear in the 1983→1917 column (64 is followed by 66).
- 1917 c. 57 does not appear in the 1917→1983 column (56 is followed by 58).

Unparsed lines (probable typography errors in the source text; not loaded):

| Source | Line | Text | Why it was left |
|---|---|---|---|
| CCEO table | 1104 | `626  654, 655` | Stands between 525 and 527; not a continuation of either sequence |
| CCEO table | 1528 | `729 § 1  960` | Stands between 719 and 720 §§ 2–3 |
| CCEO table | 3088 | `1041  -` | Follows CCEO c. 1400 under *Naslov* XXVII (Title 27 begins at c. 1401) |
| 1917 table | 570 | `389 §§ 1-2  489` | Stands between 378 and 379 §§ 3–4 |

## Wishlist / status (20 November 2026)

**Done**

- The words *Usporedni popis kanona* in the HTML source note, and in the opening of this README, now link to the Pontifical Gregorian University [Comparative Tables](https://www.iuscangreg.it/tavolecomparative.php?lang=EN) page.
- The CCEO–CICO source PDF linked from that same page (`cceo-cico.pdf`) is in this directory. Notes on the abbreviation key, page layout, OCR pitfalls, and a first look at the page images are in `CICO-NOTES.md`.

**Remains**

- Parse the eleven-page CCEO–CICO table into a `cceo_cico` table, verifying the parse against page images (`pdftoppm`). The FineReader text layer is not trustworthy on its own.
- Add CICO as a fourth selectable code in the HTML lookup: entering a CICO canon (after choosing the motu proprio, named in full with its abbreviation) should show CCEO matches and, through CCEO, the 1983 and 1917 matches, with derived links labelled “via CCEO”; entering a CCEO, 1983, or 1917 canon should show CICO where it is reachable.
- CICO is not exposed in the current HTML lookup.
