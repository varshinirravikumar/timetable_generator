---
name: mba-timetable-generator
description: Generate the I MBA class timetables (sections A-E), individual faculty timetables and lab timetables from the latest saved input workbooks (subject allotment, class timetable template, faculty workload, lab timetable, staff list). Use when the user asks to build, regenerate or validate MBA timetables, class/faculty/lab schedules, or workload counts for the I MBA even-semester timetable.
---

# MBA timetable generator

Builds conflict-free timetables from the uploaded workbooks, writes them as new files, and validates
every output by re-reading it from disk. Input workbooks are never modified.

## When to use
- The user asks to create, regenerate, update or check I MBA class, faculty or lab timetables.
- The user uploads new versions of any of the five input workbooks and asks to run again.

## Inputs (found by filename pattern in the input folder)
| Role | Pattern | Notes |
|---|---|---|
| Subject allotment | `I_MBA_SUBJECT_ALLOTMENT*.xlsx` | Subjects, credits=hours, faculty per section A-E, class incharges |
| Class timetable template | `I_MBA_CLASS_TIME_TABLE*.xlsx` | Sheets A-E; structure is preserved |
| Faculty workload | `Faculty_Individual_WorkLoad*.xlsx` | One block per faculty; existing entries are treated as occupied |
| Lab timetable | `lab_time_table*.xlsx` | Sheets `DS `, `BA`, `DL` (note the trailing space in `DS `) |
| Staff list | `staff*.xlsx` | Mobile numbers only |

If several files match one pattern, the newest is used and a warning is recorded. Ask the user to keep only the latest copy in the input folder.

## Run the workflow
1. Confirm the five input files are present in the input folder. Ask the user to upload any missing or updated file. Do not reuse data from a previous run.
2. Check that `references/open_decisions.md` has no unresolved item that the user has not already accepted. If one is open, ask first.
3. Run the pipeline from the skill folder (the directory that contains SKILL.md). It reads all inputs fresh:
   ```
   python3 scripts/run_pipeline.py --inputs <input_folder> --outdir <output_folder>
   ```
   Requires `openpyxl`. Exit codes: `0` all checks passed, `1` at least one check failed, `2` no feasible timetable under the rules.
4. Read `validation_report.md` in the output folder. Report the pass count, every FAIL with its detail, and every warning.
5. Only report the task complete when every check passes. If a check fails, do not hand over the files as final. Fix the cause or report it.
6. Deliver the three generated workbooks (`I_MBA_CLASS_TIME_TABLE_GENERATED.xlsx`, `Faculty_Individual_TimeTable_GENERATED.xlsx`, `lab_time_table_GENERATED.xlsx`) with `present_files`, plus the validation report.

## Outputs
- **Class timetables:** the template copied with faculty name and mobile per subject row, class-incharge name in row 21, lunch label in the lunch column, and each allocated period filled with `CODE` / faculty name (plus `Lab ROOM` for labs).
- **Faculty timetables:** the workload workbook with each allocated period filled as `CODE/SHORT-SEC` (labs add `(Lab ROOM)`), and workload counts as live `COUNTA` formulas. Faculty without a block get a new block on the `Added Faculty` sheet.
- **Lab timetables:** each lab's day-order grid and booking table.
- **validation_report.md** (human-readable) and **validation_report.json** (checks, warnings, actions, every placement).

## Rules
All scheduling rules, with the user's decisions, are in `references/scheduling_rules.md`. Layout of each input sheet is in `references/input_layouts.md`. Items still awaiting a decision are in `references/open_decisions.md`.

Configuration lives in `config/`:
- `rules.json`: usable periods, lunch, lab order and rooms, subject short codes, search limit.
- `name_aliases.json`: the name mapping between allotment, workload and staff list.

Change a rule or alias there, never in the scripts. Record each change in `open_decisions.md` and tell the user.

## Things you must not do
- Do not invent a scheduling rule that is not in the references. Ask the user.
- Do not edit the input workbooks or overwrite earlier outputs.
- Do not hand-edit generated cells to make a check pass. Fix the rule or the data and rerun.
- Do not silently change template labels. The only template changes are the ones listed in `scheduling_rules.md` section 8, and each is logged in the report's Actions section.

## Scripts
- `scripts/run_pipeline.py`: entry point; reads inputs, schedules, writes outputs, validates, writes report.
- `scripts/tt_inputs.py`: input readers (header-based), name normalisation, alias mapping.
- `scripts/tt_schedule.py`: block splitting and backtracking scheduler.
- `scripts/tt_outputs.py`: writers that preserve template formatting and merges where possible.
- `scripts/tt_validate.py`: independent checks run against the written files.
