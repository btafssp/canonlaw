# CCEO–CICO table: notes (paused 20 November 2026)

Source PDF: `cceo-cico.pdf` in this directory (138,587 bytes, md5 `b1c595666a334444e02234a4b2b00684`). Eleven pages, book pages 740–750 of the Ukrainian *Putivnyk po Skhidnomu Kodeksu*. Linked from the PUG Comparative Tables page as http://canonlaw.byethost7.com/cceo-cico.pdf. Creator: ABBYY FineReader 9.0 (7 December 2019). Crop box 425.372×671.622 pt; media box 595.45×841.7 pt.

CICO was not loaded into `concordances.db` or the HTML lookup. Work stopped mid-parse at Father Austin’s request. Resume from these notes rather than from the text layer alone.

## Abbreviation key

Confirmed from the printed table itself (no legend appears on these eleven pages) and checked against EDUSC *Trattato* abbreviations (CA, CS, SN, PAL) and the Vatican CIC introduction *fontes* list (CAl, CS, SN):

| Abbr. | Motu proprio | Year | In this table |
|---|---|---|---|
| **CA** | *Crebrae allatae* | 1949 | Used here (not CM, not CAl). Clear on page 6 / book p. 745: CCEO 776 § 1 = CA 2 § 1, 776 § 2 = CA 1 § 1-2, 776 § 3 = CA 2 § 2, 777 = CA 100. Also later, e.g. CCEO 1378 § 1 = CA 119-120. |
| **SN** | *Sollicitudinem nostram* | 1950 | Procedure, from about CCEO 989. Page 8 left, first lines: 989 = SN 6 § 1; CS 141 § 1 (printed Latin SN, not a Cyrillic lookalike). |
| **PA** | *Postquam apostolicis litteris* | 1952 | Used here (some literature uses PAL). Throughout, e.g. CCEO 25 § 1 = PA 233; CCEO 1546 § 2 = PA 324 § 3, 3°-4°. |
| **CS** | *Cleri sanctitati* | 1957 | Persons. The most frequent abbreviation, from the first page onward (e.g. CCEO 16 = CS 527). |

## Layout

- Three side-by-side CCEO \| CICO column pairs per page.
- Left cell: CCEO canon, often with § and parts (e.g. `24 § 2-3`, `86 § 1, 3-е`, ranges such as `563-572`, `595-656`, `1411-1467`).
- Right cell: CICO source as motu-proprio abbreviation + canon (e.g. `CS 527`, `PA 233`, `SN 168`, `CS 175-215`). Several sources may be joined by `;` or `+`. `1-е` / `2-е` / `3-є` = 1° / 2° / 3°. An en-dash `–` means no counterpart.
- Ukrainian title headings (*Вступні канони*, *Титул* I–XXX) should be skipped. The text layer’s “Титул 11” is typographically *Титул II*.
- The table runs CCEO 1 through 1546. It ends on page 11, right column, Title XXX: 1546 § 2 = PA 324 § 3, 3°-4°. Title XVI (marriage) and CA begin at CCEO 776 on page 6. Large stretches without a CICO counterpart appear as ranges with a dash (e.g. 563-572, 584-587, 589-594, 595-656, 658-666, 746-757, 768-775, 1388-1400, 1411-1467, 1506-1538).
- A lone en-dash a few points below a CCEO number whose own line has an empty CICO cell belongs to that preceding CCEO (e.g. 17 = –; 18 = CS 531; 24 § 2-3 = –; 25 § 1 = PA 233). If a CICO cell begins with a dash *and* an abbreviation, the dash belongs to the previous empty CCEO and the abbreviation to the current line (e.g. 560 § 2 = – above 561 = PA 229 § 1).
- A CICO-only line that does not start with an abbreviation and follows a CICO ending in `;` or `,` is a wrap (e.g. 58 = CS 185 § 1, 21-е; 215 § 2; 283, 11-е). 745 on page 6 wraps across three CICO lines.

## OCR / parsing caveats

Do not trust the text layer. Render pages with `pdftoppm` (200 dpi, media box; `img_x = pdf_x * 200/72`) and check by eye. Typical FineReader confusions: Latin C vs Cyrillic С; CS read as СБ or ČS; PA as РА; SN as БЫ, БИ, БІ, $N, and similar; CA as СА or ČA; `§` read as `g` or `J`; `86 § 2` on page 1 right as `861)2`.

Column detection: k-means on all word `x0` values is biased toward the denser CICO columns and failed on page 1 right and on page 11 (where mid/right hold CCEO 1357–1546). Prefer equal-thirds of the content width, or cluster only CCEO-number left edges, and detect the CCEO/CICO gap inside each pair. The running title sits near y = 122 pt; column heads *CCEO*/*CICO* and the first data of a right-hand pair can share y ≈ 145 (page 1 starts at 86 § 1, 3-е = CS 256 § 1, 3-е). A body cutoff of y > 150 therefore drops the top of the right column. Skip headers by text (ТАБЛИЦІ…, CCEO, CICO, *Титул*…, page numbers 740–750 at the top), not by a high y threshold. Page 10’s left margin starts near x = 93 pt; other pages are nearer x = 114.

A draft geometric pass from `pdftotext -bbox` (ephemeral; not saved as a table) reached about 1,300 of 1,546 CCEO numbers before those column and y-cutoff errors, and was never verified line by line. No `cceo_cico` rows were written.

## Intended schema (not yet built)

- `cceo_cico`: `cceo` (printed typography), `cico` (cleaned printed source string), perhaps `cico_raw` (OCR before cleanup), `note`, `cceo_num`, `cceo_num_to`, `src_page`.
- `cico_index`: `(row_id, mp, canon)` with `mp` in CA/SN/PA/CS, ranges expanded.
- Log leftovers in `unparsed.txt` and resolve them from the page images before loading.
