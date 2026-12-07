"""Read the five MBA input workbooks. Sheets are located by header text, never by fixed position alone."""
import json
import re
from pathlib import Path

import openpyxl

ZW = "\u2060"
PATTERNS = {
    "allotment": "I_MBA_SUBJECT_ALLOTMENT*.xlsx",
    "template": "I_MBA_CLASS_TIME_TABLE*.xlsx",
    "workload": "Faculty_Individual_WorkLoad*.xlsx",
    "labs": "lab_time_table*.xlsx",
    "staff": "staff*.xlsx",
}
CONFIG_DIR = Path(__file__).resolve().parent.parent / "config"


def norm(s):
    """Canonical key for a person's name: no titles, spaces, punctuation or case."""
    if s is None:
        return ""
    s = str(s).replace("\xa0", " ").replace(ZW, "").strip()
    s = re.sub(r"^(dr|mr|ms|mrs|prof)\.?\s*", "", s, flags=re.I)
    return re.sub(r"[^a-z]", "", s.lower())


def load_json(name):
    return json.loads((CONFIG_DIR / name).read_text(encoding="utf-8"))


def find_inputs(folder):
    """Pick the newest file for each input. Returns (files, warnings)."""
    files, warnings = {}, []
    for key, pat in PATTERNS.items():
        hits = sorted(Path(folder).glob(pat), key=lambda p: p.stat().st_mtime, reverse=True)
        if not hits:
            raise FileNotFoundError(f"No file matching {pat} in {folder}")
        files[key] = hits[0]
        if len(hits) > 1:
            warnings.append(f"{len(hits)} files match {pat}; using newest: {hits[0].name}. "
                            "Keep only the latest saved copy in the input folder.")
    return files, warnings


class NameMap:
    """Maps names from the allotment to workload-block keys and to staff-list names."""

    def __init__(self, records):
        self.by_allot = {r["allotment"].strip(): r for r in records}

    def canon(self, allot_name):
        r = self.by_allot.get(allot_name.strip())
        if r and r.get("workload"):
            return norm(r["workload"])
        return norm(allot_name)

    def staff_key(self, allot_name):
        r = self.by_allot.get(allot_name.strip())
        return norm(r["staff"]) if r and r.get("staff") else norm(allot_name)

    def block_canon(self, raw_name):
        return norm(raw_name)


def read_allotment(path, cfg):
    wb = openpyxl.load_workbook(path, read_only=True)
    ws = wb.worksheets[0]
    rows = list(ws.iter_rows(min_row=1, max_row=60, max_col=16, values_only=True))
    wb.close()
    hdr = next(i for i, r in enumerate(rows) if r and str(r[0]).strip() == "S.No")
    sec_cols = {str(v).strip(): j for j, v in enumerate(rows[hdr]) if v is not None and str(v).strip() in cfg["sections"]}
    if sorted(sec_cols) != sorted(cfg["sections"]):
        raise ValueError(f"Section columns found {sorted(sec_cols)}, expected {cfg['sections']}")
    subjects, incharge = [], {}
    for r in rows[hdr + 1:]:
        if r[0] is None:
            continue
        if str(r[0]).strip() == "Class Incharge":
            incharge = {s: str(r[j] or "").strip() for s, j in sec_cols.items()}
            break
        if str(r[0]).strip().isdigit():
            subjects.append({
                "code": str(r[2]).strip(),
                "name": " ".join(str(r[3]).split()),
                "credits": int(r[4]),
                "hours": int(r[5]),
                "faculty": {s: str(r[j]).strip() for s, j in sec_cols.items()},
            })
    if not incharge:
        raise ValueError("'Class Incharge' row not found in allotment")
    bad = [s["code"] for s in subjects if s["credits"] != s["hours"]]
    if bad:
        raise ValueError(f"credits != hours for {bad}; rules assume credit = weekly hours")
    return subjects, incharge


def read_template_codes(path, cfg):
    """Map subject code -> row number in the class timetable template (rows 12-20)."""
    ws = openpyxl.load_workbook(path)[cfg["sections"][0]]
    out = {}
    for r in range(12, 21):
        v = ws.cell(r, 2).value
        if v:
            out[str(v).strip()] = r
    return out


def read_staff(path):
    ws = openpyxl.load_workbook(path, read_only=True).worksheets[0]
    out = {}
    for r in ws.iter_rows(min_row=2, max_row=300, max_col=6, values_only=True):
        name, mobile = r[2], r[4]
        if not name:
            continue
        if isinstance(mobile, (int, float)):
            mobile = str(int(mobile))
        out[norm(name)] = {"name": " ".join(str(name).replace("\xa0", " ").split()),
                           "mobile": str(mobile or "").strip()}
    return out


def read_workload(path, nm):
    """Return one dict per faculty block across all sheets. Day rows are found by their day-number label."""
    wb = openpyxl.load_workbook(path)
    blocks = []
    for ws in wb.worksheets:
        rows = [list(r) for r in ws.iter_rows(min_row=1, max_row=ws.max_row, max_col=12, values_only=True)]
        name_idx = [i for i in range(len(rows) - 1)
                    if isinstance(rows[i][0], str) and rows[i][0].strip() and rows[i + 1][0] == "Day"]
        for n, i in enumerate(name_idx):
            end = name_idx[n + 1] if n + 1 < len(name_idx) else len(rows)
            raw = rows[i][0]
            day_rows, occ, wl_row = {}, {}, None
            for k in range(i + 2, end):
                a = rows[k][0]
                if isinstance(a, int) and 1 <= a <= 5:
                    day_rows.setdefault(a, k + 1)
                    for p in range(1, 11):
                        v = rows[k][p]
                        if v is not None and str(v).strip():
                            occ[(a, p)] = str(v).strip()
                    lv = rows[k][11]
                    if wl_row is None and (isinstance(lv, (int, float)) or (isinstance(lv, str) and lv.startswith("="))):
                        wl_row = k + 1
            wl_value = None
            if wl_row:
                wl_value = rows[wl_row - 1][11]
            blocks.append({
                "sheet": ws.title,
                "name_row": i + 1,
                "raw_name": str(raw).strip(),
                "canon": nm.block_canon(raw),
                "day_rows": day_rows,
                "occupied": occ,
                "wl_row": wl_row,
                "wl_value": wl_value,
            })
    return blocks
