# canonlaw

Clean-text editions of canon-law sources, by Brian T. Austin.

## CICF 9 — *Codicis Iuris Canonici Fontes*, vol. IX: tabellae et indices

- **PDF:** [`cicf9/pdf/CICF9-tabellae-et-indices-clean-text.pdf`](cicf9/pdf/CICF9-tabellae-et-indices-clean-text.pdf) (329 pp.) — also attached to the GitHub Release.
- **Source:** the public-domain print of *Codicis Iuris Canonici Fontes*, vol. IX (ed. Iustinianus Card. Serédi), as digitized by Gallica (Bibliothèque nationale de France): [ark:/12148/bpt6k9735668j](https://gallica.bnf.fr/ark:/12148/bpt6k9735668j).
- **Edition:** a re-typeset clean text built from OCR (Kraken + Tesseract) with rule-based checking of canon references.

### Rebuilding

`cicf9/tools/` holds the pipeline scripts (`build_full.py`, `paginate.py`, `fit_pairs.py`, `title.html`, `book.css`, and the parsing/resolving helpers); `cicf9/src/` holds the corrected source text; `cicf9/fonts/` holds EB Garamond (SIL Open Font License). Page images and OCR intermediates are not included — download the scan from [Gallica](https://gallica.bnf.fr/ark:/12148/bpt6k9735668j) and set `CICF9_WORK` to your work folder. Every script reads it through `cicf9/tools/paths.py` (Python) or `cicf9/tools/config.sh` (shell); CI fails if a script hard-codes its own folder.

## Credit and license

© 2026 Brian T. Austin for the clean-text edition, licensed [CC BY 4.0](LICENSE). The underlying print is in the public domain. EB Garamond fonts are under the SIL OFL 1.1.
