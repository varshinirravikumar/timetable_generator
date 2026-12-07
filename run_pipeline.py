#!/usr/bin/env python3
"""MBA timetable pipeline.

Usage:  python3 run_pipeline.py --inputs /mnt/user-data/uploads --outdir /mnt/user-data/outputs/mba_run
Re-reads every input from disk on each run. Writes new files only; input workbooks are never modified.
Exit code 0 = all validation checks passed; 1 = at least one check failed; 2 = no feasible timetable.
"""
import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from tt_inputs import (find_inputs, load_json, NameMap, read_allotment, read_staff,  # noqa: E402
                       read_template_codes, read_workload)
from tt_outputs import write_class, write_faculty, write_labs  # noqa: E402
from tt_schedule import Solver, build_items  # noqa: E402
from tt_validate import sha, validate  # noqa: E402


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--inputs", required=True)
    ap.add_argument("--outdir", required=True)
    args = ap.parse_args()

    cfg = load_json("rules.json")
    nm = NameMap(load_json("name_aliases.json"))
    out = Path(args.outdir)
    out.mkdir(parents=True, exist_ok=True)
    log = []

    files, warnings = find_inputs(args.inputs)
    input_hashes = {k: sha(v) for k, v in files.items()}

    subjects, incharge = read_allotment(files["allotment"], cfg)
    code_rows = read_template_codes(files["template"], cfg)
    staff = read_staff(files["staff"])
    blocks = read_workload(files["workload"], nm)

    def mobile_of(name):
        rec = staff.get(nm.staff_key(name))
        if not rec:
            warnings.append(f"no staff-list mobile for {name!r}")
            return ""
        return rec["mobile"]

    def staff_name_of(name):
        rec = staff.get(nm.staff_key(name))
        return rec["name"] if rec else name.strip()

    # Faculty mapping report
    block_canons = {b["canon"] for b in blocks}
    for f in sorted({s["faculty"][sec] for s in subjects for sec in cfg["sections"]}):
        if nm.canon(f) not in block_canons:
            warnings.append(f"{f}: no workload block in input; a new block will be created")
    for code in [s["code"] for s in subjects]:
        if code not in code_rows:
            raise SystemExit(f"Subject {code} missing from class template rows 12-20")

    # Existing workload entries are treated as occupied.
    blocked = {(b["canon"], d, p) for b in blocks for (d, p) in b["occupied"]}

    items = build_items(subjects, cfg, nm)
    solver = Solver(items, cfg, blocked)
    try:
        ok = solver.solve()
    except RuntimeError as e:
        print(f"ERROR: {e}")
        return 2
    if not ok:
        print("ERROR: no feasible timetable under the configured rules. Check references/scheduling_rules.md.")
        return 2
    placements = []
    for pl in solver.placements:
        pl = dict(pl)
        pl["room"] = cfg["lab_rooms"][pl["lab"]] if pl["lab"] else None
        placements.append(pl)

    class_out = out / "I_MBA_CLASS_TIME_TABLE_GENERATED.xlsx"
    labs_out = out / "lab_time_table_GENERATED.xlsx"
    fac_out = out / "Faculty_Individual_TimeTable_GENERATED.xlsx"
    write_class(files["template"], class_out, placements, code_rows, subjects, incharge, mobile_of, cfg, log)
    write_labs(files["labs"], labs_out, placements, cfg, mobile_of, log)
    write_faculty(files["workload"], fac_out, blocks, placements, cfg, staff_name_of, log)

    report = validate({"class": class_out, "labs": labs_out, "faculty": fac_out}, files, input_hashes,
                      subjects, incharge, cfg, nm, blocks, files["template"])
    report["warnings"] = warnings + report["warnings"]
    report["actions"] = log
    report["inputs_used"] = {k: v.name for k, v in files.items()}
    report["placements"] = sorted(placements, key=lambda x: (x["sec"], x["day"], x["periods"][0]))
    (out / "validation_report.json").write_text(json.dumps(report, indent=2, default=str), encoding="utf-8")
    write_markdown(out / "validation_report.md", report)

    s = report["summary"]
    print(f"Checks: {s['passed']}/{s['total']} passed, {s['failed']} failed. Outputs in {out}")
    return 1 if s["failed"] else 0


def write_markdown(path, r):
    lines = ["# MBA timetable validation report", "",
             f"**Result: {r['summary']['passed']}/{r['summary']['total']} checks passed.**", "",
             "## Inputs used", ""]
    lines += [f"- {k}: `{v}`" for k, v in r["inputs_used"].items()]
    lines += ["", "## Checks", "", "| ID | Check | Status | Detail |", "|---|---|---|---|"]
    lines += [f"| {c['id']} | {c['name']} | {c['status']} | {c['detail'].replace('|', '/')} |" for c in r["checks"]]
    lines += ["", "## Warnings", ""]
    lines += [f"- {w}" for w in r["warnings"]] or ["- none"]
    lines += ["", "## Actions taken", ""]
    lines += [f"- {a}" for a in r["actions"]] or ["- none"]
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
