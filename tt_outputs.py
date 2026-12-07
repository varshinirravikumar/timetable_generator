"""Write generated workbooks. Inputs are copied and saved under new names; originals are never modified."""
from collections import defaultdict

import openpyxl
from openpyxl.cell.cell import MergedCell
from openpyxl.styles import Alignment
from openpyxl.utils import get_column_letter


def put(ws, row, col, value, log, wrap=True):
    cell = ws.cell(row=row, column=col)
    if isinstance(cell, MergedCell):
        for rng in ws.merged_cells.ranges:
            if rng.min_row <= row <= rng.max_row and rng.min_col <= col <= rng.max_col:
                log.append(f"{ws.title}: unmerged {rng} to write {get_column_letter(col)}{row}")
                ws.unmerge_cells(str(rng))
                break
        cell = ws.cell(row=row, column=col)
    cell.value = value
    if wrap:
        cell.alignment = Alignment(wrap_text=True, horizontal="center", vertical="center")
    return cell


def class_text(pl):
    text = f"{pl['code']}\n{pl['faculty']}"
    if pl["lab"]:
        text += f"\nLab {pl['room']}"
    return text


def write_class(template_path, out_path, placements, code_rows, subjects, incharge, mobile_of, cfg, log):
    wb = openpyxl.load_workbook(template_path)
    sub_by_code = {s["code"]: s for s in subjects}
    for sec in cfg["sections"]:
        ws = wb[sec]
        # Subject rows: faculty name and mobile (S1/S2 STREAM rows are left untouched).
        for code, row in code_rows.items():
            if code in sub_by_code:
                fname = sub_by_code[code]["faculty"][sec]
                put(ws, row, 8, fname, log)
                put(ws, row, 10, mobile_of(fname), log)
        # Class-incharge row: name only. Credit and hour totals are dropped per instruction.
        ws["F21"].value = None
        ws["G21"].value = None
        put(ws, 21, 8, incharge[sec], log)
        put(ws, 21, 10, mobile_of(incharge[sec]), log)
        put(ws, 5, 7, cfg["lunch_label"], log)  # lunch column (merged G5:G9)
        for pl in placements:
            if pl["sec"] != sec:
                continue
            for p in pl["periods"]:
                put(ws, 4 + pl["day"], p + 1, class_text(pl), log)
    wb.save(out_path)


def period_columns(ws):
    """Map period number -> column index, read from the header row (row 4)."""
    out = {}
    for col in range(2, ws.max_column + 1):
        v = ws.cell(4, col).value
        if isinstance(v, str) and "\n" in v:
            tail = v.split("\n")[-1].strip()
            if tail.isdigit():
                out[int(tail)] = col
    return out


def write_labs(labs_path, out_path, placements, cfg, mobile_of, log):
    wb = openpyxl.load_workbook(labs_path)
    for lab in cfg["lab_order"]:
        ws = wb[lab]
        pcol = period_columns(ws)
        bookings = sorted([pl for pl in placements if pl["lab"] == lab],
                          key=lambda x: (x["day"], x["periods"][0]))
        for pl in bookings:
            for p in pl["periods"]:
                put(ws, 4 + pl["day"], pcol[p], f"{pl['code']} Sec {pl['sec']}\n{pl['faculty']}", log)
        for i, pl in enumerate(bookings):
            r = 12 + i
            put(ws, r, 2, cfg["year_label"], log, wrap=False)
            put(ws, r, 3, pl["code"], log, wrap=False)
            put(ws, r, 4, f"{pl['name']} - Section {pl['sec']}", log, wrap=False)
            put(ws, r, 7, pl["faculty"], log, wrap=False)
            put(ws, r, 10, mobile_of(pl["faculty"]), log, wrap=False)
    wb.save(out_path)


def faculty_text(pl, cfg):
    short = cfg["short_codes"].get(pl["code"], pl["code"])
    text = f"{pl['code']}/{short}-{pl['sec']}"
    if pl["lab"]:
        text += f" (Lab {cfg['lab_rooms'][pl['lab']]})"
    return text


def write_faculty(workload_path, out_path, blocks, placements, cfg, staff_name_of, log):
    wb = openpyxl.load_workbook(workload_path)
    by_canon = defaultdict(list)
    for pl in placements:
        by_canon[pl["canon"]].append(pl)
    primary = {}
    for b in blocks:  # first occurrence (sheet order) is the primary block
        primary.setdefault(b["canon"], b)

    # Faculty with no workload block (per instruction 9): create one block each on a new sheet.
    new_canons = [c for c in by_canon if c not in primary]
    new_ws = None
    cursor = 1
    if new_canons:
        new_ws = wb.create_sheet("Added Faculty")
        template_block = blocks[0]
        src = wb[template_block["sheet"]]
        hdr_src_row = template_block["name_row"] + 1
    for canon in by_canon:
        pls = by_canon[canon]
        if canon in primary:
            b = primary[canon]
            ws = wb[b["sheet"]]
            day_rows = b["day_rows"]
            first_row = day_rows[1]
        else:
            b = None
            ws = new_ws
            name = staff_name_of(pls[0]["faculty"])
            ws.cell(row=cursor, column=1).value = name
            for col in range(1, 13):
                ws.cell(row=cursor + 1, column=col).value = src.cell(row=hdr_src_row, column=col).value
            day_rows = {}
            for d in cfg["days"]:
                r = cursor + 1 + d
                day_rows[d] = r
                ws.cell(row=r, column=1).value = d
            first_row = day_rows[1]
            cursor = cursor + 8
            log.append(f"Added Faculty: created timetable block for {name}")
        for pl in pls:
            for p in pl["periods"]:
                put(ws, day_rows[pl["day"]], p + 1, faculty_text(pl, cfg), log, wrap=False)
        # Workload count is a live formula over the 5 day rows (replaces any hard-coded total).
        old = ws.cell(row=first_row, column=12).value
        put(ws, first_row, 12, f"=COUNTA(B{day_rows[1]}:K{day_rows[5]})", log, wrap=False)
        if old is not None and not (isinstance(old, str) and old.startswith("=")):
            log.append(f"{ws.title}: replaced hard-coded workload {old!r} with formula for {canon}")
    wb.save(out_path)
