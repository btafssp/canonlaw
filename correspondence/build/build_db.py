#!/usr/bin/env python3
"""Build a SQLite cross-reference of CIC/1917, CIC/1983, and CCEO/1990
from Berljak's concordance tables.

Regenerates concordances.db (and unparsed.txt) from the two source .txt
files in the same directory, or from paths given on the command line.
"""

from __future__ import annotations

import re
import sqlite3
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_CCEO = HERE / "Berljak_concordance_CIC1983_CCEO1990.txt"
DEFAULT_CIC1917 = HERE / "Berljak_concordance_CIC1983_CIC1917.txt"
DB_PATH = HERE / "concordances.db"
UNPARSED_PATH = HERE / "unparsed.txt"
CORRECTIONS_PATH = HERE / "corrections.tsv"
HTML_PATH = HERE / "Index - Canon concordance.html"

HEADER_RE = re.compile(r"^(1983|1990|1917)\.\s*$|^(1983|1990|1917)\.\s")
PAGEBREAK_RE = re.compile(r"^-- \d+ of \d+ --$")
SECTION_RE = re.compile(r"^(Knjiga|Naslov|Uvodni)\b")
TOC_KNJIGA_RE = re.compile(r"knjiga:", re.I)
FIELD_SPLIT_RE = re.compile(r" \t|\t")
FIRST_NUM_RE = re.compile(r"^\s*(\d+)(?:\s*-\s*(\d+))?")
# After a comma, a 1–2 digit "n" (canon number subdivision) vs a new canon.
TIGHT_NUMBER_RE = re.compile(r",(\d{1,2})(?:-(\d{1,2}))?(?!\d)")
# Book starting canons, used only as a hint when a Knjiga marker appears
# in the 1917 concordance (both codes have books).
CIC1983_BOOK_START = {1: 1, 2: 204, 3: 747, 4: 834, 5: 1254, 6: 1311, 7: 1400}
CIC1917_BOOK_START = {1: 1, 2: 87, 3: 726, 4: 1552, 5: 2195}

# Continue a sequence if the next left-hand start is this close.
SEQ_SLACK = 8


def split_fields(line: str) -> list[str]:
    return [p.strip() for p in FIELD_SPLIT_RE.split(line) if p.strip() != ""]


def is_pagebreak(line: str) -> bool:
    return bool(PAGEBREAK_RE.match(line.strip()))


def is_header(line: str) -> bool:
    return bool(HEADER_RE.match(line.strip()))


def is_page_num(line: str) -> bool:
    """Book pages are 1086–1162. A lone number, or a number plus the running
    title, is a page header. A second field that is a canon reference is data:
    `1086  1101` must not be treated as a page number.
    """
    s = line.strip()
    if re.fullmatch(r"(10(8[6-9]|9\d)|11([0-5]\d|6[0-2]))", s):
        return True
    if re.match(
        r"^(10(8[6-9]|9\d)|11([0-5]\d|6[0-2]))(\s|\t)+(I+\.\s*)?Usporedni\b",
        s,
        re.I,
    ):
        return True
    return False


def is_section(line: str) -> bool:
    return bool(SECTION_RE.match(line.strip()))


def is_skippable(line: str) -> bool:
    s = line.strip()
    if not s or s in ("*", "**", "...", ".....", "......"):
        return True
    if is_pagebreak(line) or is_header(line) or is_page_num(line):
        return True
    if re.search(r"Usporedni popis", s, re.I):
        return True
    if TOC_KNJIGA_RE.search(s):
        return True
    if re.match(
        r"^(USPOREDNI|Priredio|ZAKONIK|Naslovi|Ovdje|Crkvu |Neki se |"
        r"Zakonik kanona|nije podijeljen|I\. \*|II\. \*)",
        s,
    ):
        return True
    if is_section(line):
        return False
    # Prose / titles that start with a letter (including PDF mojibake).
    if re.match(r"^[A-Za-zÊæËπ»ÂâČčĆćŽžŠš*(]", s):
        return True
    return False


def looks_like_ref(field: str) -> bool:
    f = field.strip()
    if f == "-":
        return True
    if not re.match(r"^\d", f):
        return False
    # Allowed typography: digits, §/§§, commas, hyphens, and Croatian "i" (and).
    t = re.sub(r"\b[iI]\b", " ", f)
    t = re.sub(r"§+", " ", t)
    t = re.sub(r"[\d,\-–\s]", "", t)
    return t == ""


def first_range(field: str) -> tuple[int | None, int | None]:
    if field.strip() == "-":
        return None, None
    m = FIRST_NUM_RE.match(field)
    if not m:
        return None, None
    a = int(m.group(1))
    b = int(m.group(2)) if m.group(2) else a
    return a, b


def extract_canons(field: str) -> list[int]:
    """Integer canon numbers mentioned in a source field, for lookup.

    Paragraph marks (§/§§) and `,n` subdivisions (e.g. 1323,4 or 188, 6-8)
    are not canons. Loose lists such as `5, 27-28, 30` and `401,406` are.
    Ranges are expanded inclusively. Returns [] for `-` or unparsable.
    """
    s = field.strip()
    if not s or s == "-":
        return []
    # Drop paragraph/section tails. `(?!\d)` keeps "§ 1, 1710" from
    # swallowing the first digits of the next canon.
    s = re.sub(
        r"§+\s*\d{1,2}(?!\d)(?:\s*-\s*\d{1,2}(?!\d))?"
        r"(?:\s*[,i]\s*\d{1,2}(?!\d)(?:\s*-\s*\d{1,2}(?!\d))?)*",
        " ",
        s,
    )
    # Tight `,n` subdivisions (no space, 1–2 digits), e.g. 1323,4.
    s = TIGHT_NUMBER_RE.sub(" ", s)
    found: list[int] = []
    first = True
    for tok in re.split(r"\s*,\s*|\s+i\s+", s):
        tok = tok.strip()
        if not tok:
            continue
        m = re.match(r"(\d+)(?:\s*-\s*(\d+))?", tok)
        if not m:
            continue
        a = int(m.group(1))
        b = int(m.group(2) or m.group(1))
        if not first and a < 10 and b < 10:
            # A one-digit follow-on (e.g. "188, 6-8" or "6, 1") is a number,
            # not a new canon.
            continue
        first = False
        if b < a or b - a > 2000:
            found.append(a)
            continue
        found.extend(range(a, b + 1))
    seen: set[int] = set()
    out: list[int] = []
    for n in found:
        if n not in seen:
            seen.add(n)
            out.append(n)
    return out


def is_continuation(prev_fields: list[str], line: str) -> bool:
    s = line.strip()
    if not s or is_skippable(line) or is_section(line):
        return False
    parts = split_fields(line)
    # A new two- or four-column row is never a wrap, even if the previous
    # right-hand field ended with a trailing comma.
    if len(parts) >= 2:
        return False
    if s.startswith("§"):
        return True
    # A lone `730-` (canon plus dangling hyphen) is a new left-hand entry
    # whose right-hand `-` was run into the number, not a wrapped list item.
    if re.fullmatch(r"\d+-", s):
        return False
    if prev_fields and prev_fields[-1].endswith(","):
        return True
    return False


class Unparsed:
    def __init__(self) -> None:
        self.rows: list[str] = []

    def add(self, path: Path, lineno: int, reason: str, text: str) -> None:
        self.rows.append(f"{path.name}:{lineno}: {reason}: {text}")


def join_and_collect(path: Path, unparsed: Unparsed) -> list[dict]:
    """Yield parsed events: pagebreak, section, or data (with joined wraps)."""
    lines = path.read_text(encoding="utf-8").splitlines()
    events: list[dict] = []
    i = 0
    n = len(lines)
    while i < n:
        raw = lines[i]
        lineno = i + 1
        if is_pagebreak(raw):
            events.append({"kind": "pagebreak", "lineno": lineno, "text": raw})
            i += 1
            continue
        if is_skippable(raw):
            i += 1
            continue
        # Section or data, possibly with wrapped continuation lines.
        block_lines = [raw]
        block_start = lineno
        fields = split_fields(raw)
        i += 1
        while i < n:
            nxt = lines[i]
            if is_pagebreak(nxt) or (is_skippable(nxt) and not nxt.strip().startswith("§")):
                break
            if is_continuation(fields, nxt):
                # Append to the last field (the right-hand side being wrapped).
                cont = nxt.strip()
                if fields:
                    sep = "" if fields[-1].endswith(",") or fields[-1].endswith(",") else " "
                    # If previous ended with comma, keep a space after it.
                    if fields[-1].endswith(","):
                        fields[-1] = fields[-1] + " " + cont
                    else:
                        fields[-1] = fields[-1] + " " + cont
                else:
                    fields = [cont]
                block_lines.append(nxt)
                i += 1
                continue
            break
        text = " / ".join(s.strip() for s in block_lines)
        if is_section(raw):
            events.append(
                {
                    "kind": "section",
                    "lineno": block_start,
                    "fields": fields,
                    "text": text,
                }
            )
        else:
            events.append(
                {
                    "kind": "data",
                    "lineno": block_start,
                    "fields": fields,
                    "text": text,
                }
            )
    return events


def knjiga_number(fields: list[str]) -> int | None:
    if not fields:
        return None
    m = re.match(r"Knjiga\s+([IVX]+)\.", fields[0], re.I)
    if not m:
        return None
    roman = {"I": 1, "II": 2, "III": 3, "IV": 4, "V": 5, "VI": 6, "VII": 7}
    return roman.get(m.group(1).upper())


def section_direction_cceo(fields: list[str]) -> str | None:
    if not fields:
        return None
    head = fields[0]
    if head.startswith("Knjiga"):
        return "1983→1990"
    if head.startswith("Naslov") or head.startswith("Uvodni"):
        return "1990→1983"
    return None


def section_data_pairs(fields: list[str]) -> list[tuple[str, str]]:
    """A section line may carry a trailing data pair, e.g.
    `Knjiga II.  ......  223  339`."""
    # Drop the heading and any dots placeholder.
    rest: list[str] = []
    for f in fields[1:]:
        if re.fullmatch(r"\.+", f):
            continue
        if SECTION_RE.match(f):
            # e.g. Knjiga I. ...... Knjiga I. ......
            break
        rest.append(f)
    pairs = []
    if rest and (looks_like_ref(rest[0]) or FIRST_NUM_RE.match(rest[0])):
        if len(rest) >= 2:
            pairs.append((rest[0], rest[1]))
        if len(rest) >= 4:
            pairs.append((rest[2], rest[3]))
    return pairs


def continues(n: int | None, last: int | None) -> bool:
    if n is None or last is None:
        return False
    return last <= n <= last + SEQ_SLACK


def parse_file(
    path: Path,
    other_code: str,
    unparsed: Unparsed,
) -> list[dict]:
    """Return list of pair dicts with keys left/right already oriented
    as cic1983 and other (cceo or cic1917), plus direction and nums.
    """
    events = join_and_collect(path, unparsed)
    last_1983: int | None = None
    last_other: int | None = None
    direction: str | None = None
    after_page = True
    pairs: list[dict] = []
    is_cceo = other_code == "cceo"
    dir_fwd = f"1983→{'1990' if is_cceo else '1917'}"
    dir_rev = f"{'1990' if is_cceo else '1917'}→1983"

    def record(left: str, right: str, direction: str, lineno: int, note: str | None = None) -> None:
        nonlocal last_1983, last_other
        # Orient so cic1983 is always the 1983 reference.
        if direction == dir_fwd:
            cic1983, other = left, right
        else:
            cic1983, other = right, left
        if not looks_like_ref(left) or not looks_like_ref(right):
            unparsed.add(path, lineno, "unrecognised reference typography", f"{left!r} ↔ {right!r}")
            return
        a0, a1 = first_range(cic1983)
        b0, b1 = first_range(other)
        pairs.append(
            {
                "cic1983": cic1983,
                "other": other,
                "note": note,
                "cic1983_num": a0,
                "cic1983_num_to": a1,
                "other_num": b0,
                "other_num_to": b1,
                "direction": direction,
                "src_line": lineno,
                "cic1983_canons": extract_canons(cic1983),
                "other_canons": extract_canons(other),
            }
        )
        left_from, left_to = first_range(left)
        if left_to is None:
            return
        if direction == dir_fwd:
            last_1983 = left_to
        else:
            last_other = left_to

    def resolve_2col(left: str, lineno: int, section_hint: str | None) -> str | None:
        nonlocal direction
        n, _ = first_range(left)
        if n is None:
            return None
        c1983 = continues(n, last_1983)
        cother = continues(n, last_other)
        if c1983 and not cother:
            return dir_fwd
        if cother and not c1983:
            return dir_rev
        if c1983 and cother:
            # Prefer the current direction if it still fits; else 1983 after a
            # page break (pages usually resume the 1983 column first).
            if direction in (dir_fwd, dir_rev) and (
                (direction == dir_fwd and c1983) or (direction == dir_rev and cother)
            ):
                # both fit: keep going if current still fits, but if BOTH fit
                # equally, prefer 1983 after a page break.
                if after_page and c1983:
                    return dir_fwd
                return direction
            if after_page:
                return dir_fwd
            return direction or dir_fwd
        # A section marker (Knjiga / Naslov) may confirm a direction, but
        # must not force a backward jump that would corrupt the running
        # sequence (e.g. "1041" after CCEO c. 1400 under Naslov XXVII).
        if section_hint == dir_fwd and (last_1983 is None or n >= last_1983):
            return dir_fwd
        if section_hint == dir_rev and (last_other is None or n >= last_other):
            return dir_rev
        if after_page and last_1983 is not None and n >= (last_1983 - 1):
            # New page almost always resumes the 1983 column, even after a
            # large gap at a book boundary (handled by Knjiga markers too).
            return dir_fwd
        # Neither sequence fits. Do not guess.
        return None

    pending_section_hint: str | None = None

    for ev in events:
        if ev["kind"] == "pagebreak":
            after_page = True
            pending_section_hint = None
            continue

        if ev["kind"] == "section":
            fields = ev["fields"]
            if is_cceo:
                hint = section_direction_cceo(fields)
            else:
                hint = None
                book = knjiga_number(fields)
                # Peek at the first trailing data number or wait for next row.
                trailing = section_data_pairs(fields)
                peek_n = first_range(trailing[0][0])[0] if trailing else None
                if book and peek_n is not None:
                    if CIC1983_BOOK_START.get(book) == peek_n:
                        hint = dir_fwd
                    elif CIC1917_BOOK_START.get(book) == peek_n:
                        hint = dir_rev
            if hint:
                direction = hint
                pending_section_hint = hint
            extra = section_data_pairs(fields)
            if extra:
                # Trailing pair on a section line is in the direction of
                # that pair's left-hand sequence, or the hint.
                for left, right in extra:
                    d = resolve_2col(left, ev["lineno"], hint or pending_section_hint or direction)
                    if d is None:
                        unparsed.add(
                            path,
                            ev["lineno"],
                            "could not resolve direction on section line",
                            ev["text"],
                        )
                        continue
                    direction = d
                    record(left, right, d, ev["lineno"])
                    after_page = False
            continue

        # data
        fields = ev["fields"]
        lineno = ev["lineno"]
        if not fields:
            unparsed.add(path, lineno, "empty data line", ev["text"])
            continue

        if len(fields) >= 4:
            # Printed four-column row: 1983→other | other→1983.
            a, b, c, d = fields[0], fields[1], fields[2], fields[3]
            if len(fields) > 4:
                unparsed.add(path, lineno, f"{len(fields)} fields (expected 2 or 4)", ev["text"])
            if SECTION_RE.match(a):
                direction = dir_fwd if is_cceo else direction
            else:
                record(a, b, dir_fwd, lineno)
            if SECTION_RE.match(c) or re.fullmatch(r"\.+", c or ""):
                pass  # e.g. `94-95  -  Knjiga II.  ......`
            else:
                record(c, d, dir_rev, lineno)
            after_page = False
            pending_section_hint = None
            continue

        if len(fields) == 3:
            unparsed.add(path, lineno, "3 fields (ambiguous)", ev["text"])
            continue

        if len(fields) == 1:
            m = re.fullmatch(r"(\d+)-?", fields[0])
            if m:
                left, right = m.group(1), "-"
                d = resolve_2col(left, lineno, pending_section_hint)
                if d is None:
                    unparsed.add(path, lineno, "could not resolve direction", ev["text"])
                    continue
                direction = d
                record(left, right, d, lineno)
                after_page = False
                pending_section_hint = None
            else:
                unparsed.add(path, lineno, "single field after wrap join", ev["text"])
            continue

        # Two-column row.
        left, right = fields[0], fields[1]
        d = resolve_2col(left, lineno, pending_section_hint)
        if d is None:
            unparsed.add(path, lineno, "could not resolve direction", ev["text"])
            continue
        direction = d
        record(left, right, d, lineno)
        after_page = False
        # A mid-page switch consumes the section hint.
        pending_section_hint = None if d else pending_section_hint

    return pairs


SCHEMA = """
PRAGMA journal_mode = WAL;
PRAGMA foreign_keys = ON;

CREATE TABLE cic1983_cceo (
    id             INTEGER PRIMARY KEY,
    cic1983        TEXT NOT NULL,
    cceo           TEXT NOT NULL,
    note           TEXT,
    cic1983_num    INTEGER,
    cic1983_num_to INTEGER,
    cceo_num       INTEGER,
    cceo_num_to    INTEGER,
    direction      TEXT NOT NULL,
    src_line       INTEGER
);

CREATE TABLE cic1983_cic1917 (
    id              INTEGER PRIMARY KEY,
    cic1983         TEXT NOT NULL,
    cic1917         TEXT NOT NULL,
    note            TEXT,
    cic1983_num     INTEGER,
    cic1983_num_to  INTEGER,
    cic1917_num     INTEGER,
    cic1917_num_to  INTEGER,
    direction       TEXT NOT NULL,
    src_line        INTEGER
);

CREATE TABLE canon_index (
    table_name TEXT    NOT NULL,
    row_id     INTEGER NOT NULL,
    code       TEXT    NOT NULL,
    canon      INTEGER NOT NULL
);

CREATE INDEX idx_cceo_1983 ON cic1983_cceo (cic1983_num);
CREATE INDEX idx_cceo_cceo ON cic1983_cceo (cceo_num);
CREATE INDEX idx_1917_1983 ON cic1983_cic1917 (cic1983_num);
CREATE INDEX idx_1917_1917 ON cic1983_cic1917 (cic1917_num);
CREATE INDEX idx_canon_lookup ON canon_index (code, canon);

CREATE TABLE corrections (
    id          INTEGER PRIMARY KEY,
    table_name  TEXT NOT NULL,
    cic1983     TEXT NOT NULL,
    other       TEXT NOT NULL,
    direction   TEXT NOT NULL,
    note        TEXT NOT NULL
);

CREATE VIEW cic1917_cceo AS
SELECT DISTINCT
    a.cic1917,
    a.cic1917_num,
    b.cceo,
    b.cceo_num,
    a.cic1983_num AS cic1983_num
FROM cic1983_cic1917 AS a
JOIN cic1983_cceo AS b
  ON a.cic1983_num = b.cic1983_num
WHERE a.cic1917 != '-'
  AND b.cceo != '-'
  AND a.cic1983_num IS NOT NULL;
"""


def insert_pairs(
    cur: sqlite3.Cursor,
    table: str,
    other_col: str,
    pairs: list[dict],
) -> None:
    sql = f"""
        INSERT INTO {table}
            (cic1983, {other_col}, note,
             cic1983_num, cic1983_num_to,
             {other_col}_num, {other_col}_num_to,
             direction, src_line)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    for p in pairs:
        cur.execute(
            sql,
            (
                p["cic1983"],
                p["other"],
                p["note"],
                p["cic1983_num"],
                p["cic1983_num_to"],
                p["other_num"],
                p["other_num_to"],
                p["direction"],
                p["src_line"],
            ),
        )
        row_id = cur.lastrowid
        for n in p["cic1983_canons"]:
            cur.execute(
                "INSERT INTO canon_index (table_name, row_id, code, canon) VALUES (?, ?, 'cic1983', ?)",
                (table, row_id, n),
            )
        for n in p["other_canons"]:
            cur.execute(
                "INSERT INTO canon_index (table_name, row_id, code, canon) VALUES (?, ?, ?, ?)",
                (table, row_id, other_col, n),
            )


def spot_check(cur: sqlite3.Cursor) -> list[str]:
    """Return human-readable check lines. Failures are prefixed with FAIL."""
    out: list[str] = []

    def q(sql: str, args: tuple = ()) -> list[tuple]:
        return cur.execute(sql, args).fetchall()

    checks = [
        (
            "1983 c. 10 → CCEO 1495",
            "SELECT cic1983, cceo FROM cic1983_cceo WHERE cic1983_num = 10 AND direction = '1983→1990'",
            lambda rows: any(r[1] == "1495" or "1495" in r[1] for r in rows),
        ),
        (
            "1983 c. 124 → CCEO 931",
            "SELECT cic1983, cceo FROM cic1983_cceo WHERE cic1983_num = 124 AND direction = '1983→1990'",
            lambda rows: any("931" in r[1] for r in rows),
        ),
        (
            "1983 c. 10 → 1917 c. 11",
            "SELECT cic1983, cic1917 FROM cic1983_cic1917 WHERE cic1983 = '10' AND direction = '1983→1917'",
            lambda rows: any(r[1] == "11" for r in rows),
        ),
        (
            "1983 c. 1 → CCEO 1 and 1917 c. 1",
            "SELECT 'cceo', cic1983, cceo FROM cic1983_cceo WHERE cic1983 = '1' AND direction = '1983→1990' "
            "UNION ALL SELECT '1917', cic1983, cic1917 FROM cic1983_cic1917 WHERE cic1983 = '1' AND direction = '1983→1917'",
            lambda rows: any(r[0] == "cceo" and r[2] == "1" for r in rows)
            and any(r[0] == "1917" and r[2] == "1" for r in rows),
        ),
        (
            "1983 c. 7 → 1917 8 § 1; 1917 c. 7 → 1983 361",
            "SELECT direction, cic1983, cic1917 FROM cic1983_cic1917 "
            "WHERE (cic1983 = '7' AND direction = '1983→1917') "
            "   OR (cic1917 = '7' AND direction = '1917→1983')",
            lambda rows: any(r[0] == "1983→1917" and r[2].startswith("8") for r in rows)
            and any(r[0] == "1917→1983" and r[1] == "361" for r in rows),
        ),
    ]
    for label, sql, pred in checks:
        rows = q(sql)
        ok = bool(rows) and pred(rows)
        prefix = "OK  " if ok else "FAIL"
        out.append(f"{prefix} {label}: {rows}")
    return out



def load_corrections(path: Path = CORRECTIONS_PATH) -> list[dict]:
    rows: list[dict] = []
    if not path.is_file():
        return rows
    for lineno, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
        s = line.strip()
        if not s or s.startswith("#"):
            continue
        parts = s.split("\t")
        if len(parts) < 5:
            raise SystemExit(f"{path.name}:{lineno}: expected 5 tab-separated fields")
        table, direction, cic1983, other, note = parts[0], parts[1], parts[2], parts[3], parts[4]
        other_col = "cceo" if table == "cic1983_cceo" else "cic1917"
        rows.append(
            {
                "table": table,
                "other_col": other_col,
                "direction": direction,
                "cic1983": cic1983,
                "other": other,
                "note": note,
                "src_line": None,
                "cic1983_num": first_range(cic1983)[0],
                "cic1983_num_to": first_range(cic1983)[1],
                "other_num": first_range(other)[0],
                "other_num_to": first_range(other)[1],
                "cic1983_canons": extract_canons(cic1983),
                "other_canons": extract_canons(other),
            }
        )
    return rows


def apply_corrections(cur: sqlite3.Cursor, unparsed: Unparsed) -> int:
    """Insert correction rows into the main tables (if not already present)
    and into the corrections table. Drop matching parser leftovers from
    unparsed.txt, since they have been resolved explicitly.
    """
    rows = load_corrections()
    added = 0
    for r in rows:
        cur.execute(
            "INSERT INTO corrections (table_name, cic1983, other, direction, note) VALUES (?, ?, ?, ?, ?)",
            (r["table"], r["cic1983"], r["other"], r["direction"], r["note"]),
        )
        other_col = r["other_col"]
        exists = cur.execute(
            f"SELECT id FROM {r['table']} WHERE cic1983 = ? AND {other_col} = ? AND direction = ?",
            (r["cic1983"], r["other"], r["direction"]),
        ).fetchone()
        if exists:
            # Keep the existing row but attach the note if it is empty.
            cur.execute(
                f"UPDATE {r['table']} SET note = COALESCE(note, ?) WHERE id = ?",
                (r["note"], exists[0]),
            )
            continue
        pair = {
            "cic1983": r["cic1983"],
            "other": r["other"],
            "note": r["note"],
            "cic1983_num": r["cic1983_num"],
            "cic1983_num_to": r["cic1983_num_to"],
            "other_num": r["other_num"],
            "other_num_to": r["other_num_to"],
            "direction": r["direction"],
            "src_line": None,
            "cic1983_canons": r["cic1983_canons"],
            "other_canons": r["other_canons"],
        }
        insert_pairs(cur, r["table"], other_col, [pair])
        added += 1
    # The four typographical leftovers are now resolved; drop them from the log.
    resolved_markers = (
        "626 \t654, 655",
        "729 § 1 \t960",
        "1041 \t-",
        "389 §§ 1-2 \t489",
    )
    unparsed.rows = [
        row for row in unparsed.rows if not any(m in row for m in resolved_markers)
    ]
    return added


def main(argv: list[str]) -> int:
    cceo_path = Path(argv[1]) if len(argv) > 1 else DEFAULT_CCEO
    cic1917_path = Path(argv[2]) if len(argv) > 2 else DEFAULT_CIC1917
    for p in (cceo_path, cic1917_path):
        if not p.is_file():
            print(f"missing source file: {p}", file=sys.stderr)
            return 1

    unparsed = Unparsed()
    cceo_pairs = parse_file(cceo_path, "cceo", unparsed)
    cic1917_pairs = parse_file(cic1917_path, "cic1917", unparsed)

    if DB_PATH.exists():
        DB_PATH.unlink()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.executescript(SCHEMA)
    insert_pairs(cur, "cic1983_cceo", "cceo", cceo_pairs)
    insert_pairs(cur, "cic1983_cic1917", "cic1917", cic1917_pairs)
    n_corr = apply_corrections(cur, unparsed)
    conn.commit()

    UNPARSED_PATH.write_text(
        ("\n".join(unparsed.rows) + "\n") if unparsed.rows else "",
        encoding="utf-8",
    )

    n_cceo = cur.execute("SELECT COUNT(*) FROM cic1983_cceo").fetchone()[0]
    n_1917 = cur.execute("SELECT COUNT(*) FROM cic1983_cic1917").fetchone()[0]
    n_idx = cur.execute("SELECT COUNT(*) FROM canon_index").fetchone()[0]
    n_view = cur.execute("SELECT COUNT(*) FROM cic1917_cceo").fetchone()[0]
    print(f"cic1983_cceo     {n_cceo} rows")
    print(f"cic1983_cic1917  {n_1917} rows")
    print(f"canon_index      {n_idx} rows")
    print(f"cic1917_cceo     {n_view} view rows")
    n_corr_tbl = cur.execute("SELECT COUNT(*) FROM corrections").fetchone()[0]
    print(f"corrections      {n_corr_tbl} rows ({n_corr} newly inserted into the pair tables)")
    print(f"unparsed         {len(unparsed.rows)} lines ({UNPARSED_PATH})")
    checks = spot_check(cur)
    print("spot checks:")
    for line in checks:
        print(" ", line)
    try:
        from gen_html import generate as generate_html
        html_path = generate_html(DB_PATH, HTML_PATH)
        print(f"html             {html_path}")
    except Exception as exc:
        print(f"html             not generated ({exc})")
    conn.close()
    return 0 if all(l.startswith("OK") for l in checks) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv))
