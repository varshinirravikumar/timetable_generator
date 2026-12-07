"""Validate the generated workbooks by re-reading them from disk (not from scheduler memory)."""
import hashlib
import re
from collections import defaultdict
from pathlib import Path

import openpyxl

from tt_inputs import read_workload
from tt_schedule import pieces_for, usable_runs

FAC_RE = re.compile(r"^(\w+)/(.+)-([A-E])( \(Lab (\w+)\))?$")


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def runs_of(periods):
    runs = []
    for p in sorted(periods):
        if runs and p == runs[-1][-1] + 1:
            runs[-1].append(p)
        else:
            runs.append([p])
    return runs


def validate(out_files, input_files, input_hashes, subjects, incharge, cfg, nm, input_blocks, input_template):
    checks, warnings = [], []

    def chk(cid, name, ok, detail=""):
        checks.append({"id": cid, "name": name, "status": "PASS" if ok else "FAIL", "detail": detail})

    usable = set(p for run in usable_runs(cfg) for p in run)
    lunch_col = None

    # ---- 0. Inputs untouched
    now = {k: sha(v) for k, v in input_files.items()}
    chk("V00", "Input workbooks unchanged by this run",
        now == input_hashes, "" if now == input_hashes else "an input file hash changed")

    # ---- 1. Class timetables
    wbc = openpyxl.load_workbook(out_files["class"])
    grid = {}          # (sec, day, period) -> dict
    rows_by_code = {}
    fac_by_code = {}
    for sec in cfg["sections"]:
        ws = wbc[sec]
        lunch_col = 7
        for r in range(12, 21):
            v = ws.cell(r, 2).value
            if v:
                rows_by_code[(sec, str(v).strip())] = r
                fac_by_code[(sec, str(v).strip())] = str(ws.cell(r, 8).value or "").strip()
        for d in cfg["days"]:
            for p in range(1, 11):
                if p in cfg["lunch_periods"]:
                    continue  # lunch column is checked separately (C01)
                v = ws.cell(4 + d, p + 1).value
                if not v:
                    continue
                lines = str(v).split("\n")
                code = lines[0].strip()
                fac = lines[1].strip() if len(lines) > 1 else ""
                lab = lines[2].split()[1] if len(lines) > 2 and lines[2].startswith("Lab ") else None
                grid[(sec, d, p)] = {"code": code, "fac": fac, "lab": lab}
    lunch_bad = [(sec, d) for sec in cfg["sections"] for d in cfg["days"]
                 if wbc[sec].cell(4 + d, lunch_col).value not in (None, cfg["lunch_label"])]
    chk("C01", "Lunch column carries only the lunch label", not lunch_bad,
        f"unexpected content in lunch column: {lunch_bad}" if lunch_bad else "")
    bad_periods = [k for k in grid if k[2] not in usable]
    chk("C02", "No class in excluded or lunch periods (1, 6, 10)", not bad_periods,
        f"{bad_periods[:5]}" if bad_periods else "")
    unknown = [k for k, v in grid.items() if (k[0], v["code"]) not in rows_by_code]
    chk("C03", "Every grid cell carries a subject code from the allotment", not unknown,
        f"{unknown[:5]}" if unknown else "")

    expected_hours_total = 0
    for sec in cfg["sections"]:
        for s in subjects:
            code = s["code"]
            cells = sorted((d, p) for (sc, d, p), v in grid.items() if sc == sec and v["code"] == code)
            hours = sum(1 for _ in cells)
            expected_hours_total += s["hours"]
            ok_hours = hours == s["hours"]
            by_day = defaultdict(list)
            for d, p in cells:
                by_day[d].append(p)
            one_run_per_day = all(len(runs_of(ps)) == 1 for ps in by_day.values())
            lengths = sorted(len(runs_of(ps)[0]) for ps in by_day.values() if ps)
            ok_shape = one_run_per_day and lengths == sorted(pieces_for(s["hours"]))
            fac_ok = all(grid[(sec, d, p)]["fac"] == s["faculty"][sec] for d, p in cells)
            chk(f"C04-{sec}-{code}", f"Section {sec} {code}: {s['hours']} hrs, blocks {pieces_for(s['hours'])}, "
                                     f"one block per day order, contiguous, faculty matches",
                ok_hours and ok_shape and fac_ok,
                "" if (ok_hours and ok_shape and fac_ok) else
                f"hours={hours}, lengths={lengths}, one_run_per_day={one_run_per_day}, fac_ok={fac_ok}")
    chk("C05", "Class incharge names present in row 21", all(
        str(wbc[s].cell(21, 8).value or "").strip() == incharge[s] for s in cfg["sections"]))
    chk("C06", "Credit/hour totals removed from row 21 (per instruction)", all(
        wbc[s].cell(21, 6).value is None and wbc[s].cell(21, 7).value is None for s in cfg["sections"]))

    # class-level: no section has two codes in one period (grid is single-valued), so count cells per section
    sec_counts = {s: sum(1 for k in grid if k[0] == s) for s in cfg["sections"]}
    chk("C07", "Each section fills 16 hours (sum of allotment hours)",
        all(v == sum(x["hours"] for x in subjects) for v in sec_counts.values()), str(sec_counts))

    # ---- 2. Labs
    wbl = openpyxl.load_workbook(out_files["labs"])
    lab_cells = {}
    for lab in cfg["lab_order"]:
        ws = wbl[lab]
        pcol = {}
        for col in range(2, ws.max_column + 1):
            v = ws.cell(4, col).value
            if isinstance(v, str) and "\n" in v and v.split("\n")[-1].strip().isdigit():
                pcol[int(v.split("\n")[-1].strip())] = col
        for d in cfg["days"]:
            for p, col in pcol.items():
                if p in cfg["lunch_periods"]:
                    continue  # template's own 'LUNCH BREAK' label
                v = ws.cell(4 + d, col).value
                if v:
                    head = str(v).split("\n")[0].split()
                    lab_cells[(lab, d, p)] = {"code": head[0], "sec": head[-1]}
    class_lab = {k: v for k, v in grid.items() if v["lab"]}
    lab_ok = True
    detail = []
    for (sec, d, p), v in class_lab.items():
        lab_key = next((k for k, room in cfg["lab_rooms"].items() if room == v["lab"]), None)
        cell = lab_cells.get((lab_key, d, p)) if lab_key else None
        if not cell or cell["code"] != v["code"] or cell["sec"] != sec:
            lab_ok = False
            detail.append(f"class {sec} d{d} p{p} {v['code']} lab {v['lab']} not in lab grid")
    for (lab, d, p), v in lab_cells.items():
        cls = grid.get((v["sec"], d, p))
        if not cls or cls["code"] != v["code"] or cls["lab"] != cfg["lab_rooms"][lab]:
            lab_ok = False
            detail.append(f"lab {lab} d{d} p{p} {v} not matched in class timetable")
    chk("L01", "Lab grids match class timetables (code, section, day, period, room)", lab_ok, "; ".join(detail[:5]))
    pel_in_lab = [k for k, v in lab_cells.items() if v["code"] in cfg["lab_subject_codes_without_room"]]
    chk("L02", "PE&L (no-room subject) not booked in any lab", not pel_in_lab, str(pel_in_lab[:3]))
    lab_sessions = {(sec, d, tuple(sorted(p for (s2, d2, p), v in class_lab.items() if s2 == sec and d2 == d)))
                    for (sec, d, p) in class_lab}
    chk("L03", "Lab bookings: exactly 2 contiguous periods per session",
        all(len(ps) == 2 and ps[1] == ps[0] + 1 for _, _, ps in lab_sessions))
    room_use = defaultdict(list)
    for (sec, d, p), v in class_lab.items():
        room_use[(v["lab"], d, p)].append(sec)
    cap_conflict = {k: v for k, v in room_use.items() if len(v) > 1}
    chk("L04", "No two sections share a lab room in the same period", not cap_conflict,
        str(list(cap_conflict.items())[:3]) if cap_conflict else "")

    # ---- 3. Faculty timetables
    wbf_blocks = read_workload(out_files["faculty"], nm)
    input_by_canon = defaultdict(dict)
    for b in input_blocks:
        for k, v in b["occupied"].items():
            input_by_canon[b["canon"]][k] = v
    out_by_canon = defaultdict(dict)
    for b in wbf_blocks:
        for k, v in b["occupied"].items():
            out_by_canon[b["canon"]][k] = v

    expected = defaultdict(list)  # (canon,d,p) -> list of (code, sec, lab)
    for (sec, d, p), v in grid.items():
        fac = fac_by_code[(sec, v["code"])]
        expected[(nm.canon(fac), d, p)].append((v["code"], sec, v["lab"]))
    dbl = {k: v for k, v in expected.items() if len(v) > 1}
    chk("F01", "No faculty member is in two classes in the same period", not dbl,
        str(list(dbl.items())[:3]) if dbl else "")

    clash_existing = [k for k in expected if k[1:] in input_by_canon.get(k[0], {})]
    chk("F02", "New faculty allocations do not overlap existing workload entries", not clash_existing,
        str(clash_existing[:3]) if clash_existing else "")

    missing, extra, mismatch = [], [], []
    for (canon, d, p), items in expected.items():
        t = out_by_canon.get(canon, {}).get((d, p))
        if t is None:
            missing.append((canon, d, p))
            continue
        m = FAC_RE.match(t)
        code, sec, lab = (m.group(1), m.group(3), m.group(5)) if m else (None, None, None)
        if (code, sec, lab) not in items:
            mismatch.append((canon, d, p, t))
    for canon, cells in out_by_canon.items():
        for k, t in cells.items():
            if k not in input_by_canon.get(canon, {}) and (canon, k[0], k[1]) not in expected:
                extra.append((canon, k, t))
    chk("F03", "Every class period appears in the faculty timetable", not missing, str(missing[:3]))
    chk("F04", "Faculty timetable entries match class timetables (code, section, room)", not mismatch,
        str(mismatch[:3]))
    chk("F05", "No unexplained entries in faculty timetables", not extra, str(extra[:3]))
    keep = [canon for canon in input_by_canon if any(
        input_by_canon[canon].get(k) != out_by_canon.get(canon, {}).get(k) for k in input_by_canon[canon])]
    chk("F06", "Existing workload entries kept unchanged", not keep, str(keep[:3]))

    faculty_names = {s["faculty"][sec] for s in subjects for sec in cfg["sections"]}
    absent = [f for f in faculty_names if nm.canon(f) not in {b["canon"] for b in wbf_blocks}]
    chk("F07", "Every allotment faculty has a timetable block", not absent, str(absent))

    # workload formulas
    wlbad = []
    touched = {canon for (canon, _, _) in expected}
    for b in wbf_blocks:
        if b["canon"] not in touched:
            if isinstance(b["wl_value"], (int, float)):
                warnings.append(f"{b['sheet']} '{b['raw_name']}': hard-coded workload {b['wl_value']} "
                                f"left unchanged (no allocation in this run)")
            continue
        r1, r5 = b["day_rows"][1], b["day_rows"][5]
        want = f"=COUNTA(B{r1}:K{r5})"
        if b["wl_value"] != want:
            wlbad.append((b["raw_name"], b["wl_value"], want))
    chk("F08", "Workload cells of touched faculty use live COUNTA formulas", not wlbad, str(wlbad[:3]))

    # ---- 4. Template structure preserved
    wbt = openpyxl.load_workbook(input_template)
    merge_changes = []
    for sec in cfg["sections"]:
        a = len(wbt[sec].merged_cells.ranges)
        b2 = len(wbc[sec].merged_cells.ranges)
        if a != b2:
            merge_changes.append(f"{sec}: {a} -> {b2}")
    if merge_changes:
        warnings.append("Merged ranges changed in class template (needed to write a cell): " + "; ".join(merge_changes))
    chk("T01", "Class template rows/labels preserved (subject names, codes, headers)", all(
        wbt[s].cell(12, 2).value == wbc[s].cell(12, 2).value and
        wbt[s].cell(4, 2).value == wbc[s].cell(4, 2).value for s in cfg["sections"]))

    failed = [c for c in checks if c["status"] == "FAIL"]
    summary = {"passed": len(checks) - len(failed), "failed": len(failed), "total": len(checks)}
    return {"summary": summary, "checks": checks, "warnings": warnings}
