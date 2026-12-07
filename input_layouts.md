# Input workbook layouts (as found in the uploaded files)

## Subject allotment (`I_MBA_SUBJECT_ALLOTMENT*.xlsx`)
- One sheet. The data is in about 13 rows, but the sheet is 1.2 MB because formatting runs to the end of the sheet.
  The reader scans only rows 1-60, columns 1-16, in read-only mode.
- Header row: `S.No | Semester | Subject Code | Subject Name | Credits | Hours | A | B | C | D | E`.
- Subject rows have an integer in column A. The `Class Incharge` row has the incharge name per section.
- Current content: 7 subjects (5 theory, 2 labs ending in `L`); 16 credits and 16 hours per section.

## Class timetable template (`I_MBA_CLASS_TIME_TABLE*.xlsx`)
- Sheets `A` to `E`. Identical except for the section letter and room (A M403, B M404, C M201, D M202, E M203).
- Period headers in row 4, columns B to K (periods 1 to 10).
- Day orders in rows 5 to 9 (day 1 to day 5). Lunch column G is merged over G5:G9.
- Subject table: rows 12 to 20, code in B, name in C, credits F, hours G, faculty H:I merged, mobile J:K merged.
  Rows 19 and 20 are `S1 STREAM` and `S2 STREAM`.
- Row 21 is labelled `Class Incharge` but holds `=SUM` totals (F21, G21).
- Footer rows 23 and 24 hold signatories. Leave them alone.

## Lab timetable (`lab_time_table*.xlsx`)
- Sheets `DS ` (trailing space), `BA`, `DL`. Each is empty except for titles and the lunch label.
- Period headers in row 4. Column positions differ slightly between sheets, so the reader finds period
  columns by the header text (the number after the newline).
- Day orders in rows 5 to 9. Lunch merged in H5:H9.
- Booking table from row 11: Year (B), Subject Code (C), Subject Name (D:F), Faculty Name (G:I), Mobile (J:L).
- Room numbers are in the title area: DS M101, BA M106, DL M407.

## Faculty workload (`Faculty_Individual_WorkLoad*.xlsx`)
- Sheet1 and Sheet2. Each faculty block is: name row (column A), header row (`Day`, then `1 (8:00-8:50)`
  ... `10 (4:05 - 4:55)`, then `Work Load`), five day rows (day number in A, periods 1 to 10 in B to K), and
  a workload cell in L on the first day row (merged L over the five day rows).
- Name rows and day rows are detected by content, not by row number. Day numbers may repeat in corrupted blocks, so the reader merges occupancy across all rows for a day.
- Existing cells contain codes from this and other programmes (for example `UBA20601T/IRM`). Treated as occupied.
- Some workload cells hold hard-coded totals rather than formulas. Those are replaced only for faculty who receive new allocations.
- Duplicate blocks exist for some faculty (see open_decisions.md). Occupancy is merged across duplicates. Writes go to the first block in sheet order.

## Staff list (`staff*.xlsx`)
- Single sheet. Columns: S.No, ID No, Name of the staff, Designation, Mobile No, Official Email ID.
- Names are inconsistently formatted (titles, spaces, non-breaking spaces, zero-width characters).
  Matching uses a normalised key plus the aliases in `config/name_aliases.json`.
