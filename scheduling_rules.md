# I MBA scheduling rules

Source: `Instructions.docx` as clarified by the user in the conversation. Where the user's answer
differs from the instructions, the answer is used. Anything not listed here is not a rule.

## 1. Periods
| Period | Time | Use |
|---|---|---|
| 1 | 8:00-8:50 | Not used (user decision) |
| 2 | 8:50-9:40 | Usable |
| 3 | 9:45-10:35 | Usable |
| 4 | 10:40-11:30 | Usable |
| 5 | 11:35-12:25 | Usable |
| 6 | 12:30-1:20 | Lunch (12:30-1:25 for all). Lunch column and lunch break are the same thing. |
| 7 | 1:25-2:15 | Usable |
| 8 | 2:20-3:10 | Usable |
| 9 | 3:15-4:05 | Usable |
| 10 | 4:05-4:55 | Not used (periods end at 4:05 PM) |

Usable periods: 2, 3, 4, 5, 7, 8, 9. Five day orders, Day 1 to Day 5.

## 2. Hours and blocks
- Credit = weekly hours (checked for every subject; the run stops if they differ).
- A block is a run of consecutive usable periods inside one run (a block never crosses lunch).
- Split rule:
  - 1 hr: one block of 1
  - 2 hrs: one continuous block of 2 on one day order
  - 3 hrs: a block of 2 and a separate block of 1, on different day orders
  - 4 hrs: two blocks of 2, on two different day orders
- Blocks are never longer than 2 periods, since the user specified 2-hour continuous blocks.

## 3. Same subject on the same day order (per class)
A subject may appear at most once per day order for a class. Its blocks go on different day orders.

## 4. Faculty
- A faculty member cannot be in two places in the same period, across all sections and existing workload entries.
- The same faculty member may teach the same subject to two classes on the same day order, as long as the periods differ (user decision).
- Existing entries in the workload file are fixed. Their cells are not reused.

## 5. Labs
- Subject codes ending in `L` are labs.
- Each lab session is a continuous block of 2 periods in one lab room.
- Lab order (first lab first; the next lab is tried only when the first has no free slot):
  1. `DS ` (Data Science and System Lab), room M101
  2. `BA` (Business Analytics Lab), room M106
  3. `DL` (Deep Learning Lab), room M407
- One section per lab room per period (user decision: no sharing).
- `MBG24207L` (Personal Effectiveness and Leadership) is **not** placed in a lab. It appears in the class timetable and the faculty timetable only, as a 2-hour continuous block.

## 6. Ignored template rows
`S1 STREAM` and `S2 STREAM` are ignored: no faculty, no periods, rows left as they are in the template.

## 7. Class timetable fill-in
- Subject rows: faculty name (column H) and mobile (column J) from the allotment and staff list.
- Row 21 "Class Incharge": incharge name and mobile only. The credit and hour totals (`=SUM`) are removed, per instruction.
- Lunch column (G, merged G5:G9): the label `LUNCH BREAK` is written in G5.
- Period cell: `CODE` newline faculty name; labs add `Lab ROOM` on a third line.

## 8. Permitted template changes (each is logged in the report)
- Writing `LUNCH BREAK` into the merged lunch column G5.
- Unmerging a template merge only when a cell in it must be written (for example BA lab D5:E5 on Day 1).
- Replacing the row-21 totals with blank cells.
No other template label, header, merge, or format is changed.

## 9. Faculty timetable fill-in
- Cell text: `CODE/SHORT-SEC`, for example `MBG24201T/MA-A`; labs add ` (Lab M106)`.
  Short codes are in `config/rules.json`.
- Workload cell: `=COUNTA(B{day1}:K{day5})` for every block that is written, replacing any hard-coded total.
- A faculty member with no block gets a new block on the `Added Faculty` sheet, with the same layout as the workload file.

## 10. Name aliases (accepted by the user)
Allotment names are mapped to workload block names and staff-list names in `config/name_aliases.json`.
All accepted matches are the same person, per the user's answer.

## 11. Lab booking table
Each lab's booking table (rows 12 onward) gets: year label, subject code, subject name with section,
faculty name, mobile.

## 12. Validation (must all pass before delivery)
Run by `scripts/tt_validate.py` against the written files, not against scheduler memory:
- Input workbooks unchanged (SHA-256 before and after).
- Lunch column holds only the lunch label; periods 1, 6 and 10 hold no classes.
- Each subject has the right hours and block shape per section; faculty matches the allotment.
- Class-to-faculty and class-to-lab consistency in both directions; no faculty clash; no room clash.
- Existing workload entries unchanged; every allotment faculty has a block.
- Workload formulas are live and point at the right rows.
- Template labels and subject rows preserved.
