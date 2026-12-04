# Reading audited financial statements into SSMxT, and measuring the misreads

A small, reproducible bench: the face statements of two Malaysian ACE Market companies (annual reports in PDF,
from each issuer's own website) are read by Docling, turned into facts with provenance, mapped to concepts of
the SSM taxonomy SSMxT_2022v1 (FS-MFRS entry point), scored against an annotated reference, and written to an
XBRL instance that Arelle validates offline.

The point is the record of what went wrong: the first version of the reader (`f07c02c`) was run once and its
output kept in `runs/initial/`. Each misread was traced to a cause, frozen by a test that fails before the fix
and passes after it, then fixed.

## Documents

| id | issuer | pages read (PDF / printed) | role |
|---|---|---|---|
| ALB2025 | Ancom Logistics Berhad, Annual Report 2025 | 70-71 / 68-69 | development |
| CRG2025 | Carlo Rino Group Berhad, Annual Report 2025 | 88-90 / 86-88 | held out from fix 1 |
| ALB2024 | Ancom Logistics Berhad, Annual Report 2024 | 67-68 / 65-66 | prior-year check only |

URLs and sha256 are in `sources.json`. Only the cropped statement pages are in `pages/`; the full reports are
downloaded by `scripts/fetch_sources.py`. Both companies report under MFRS; MPERS is not covered.

## Reference

`reference/typed/*.txt`: 340 facts (statement of financial position and profit or loss, Group and Company,
current and prior year), typed by our agent from the rendered page images before any reader output existed,
then re-added against every printed total (`python -m bench.reference` stops if a total does not tie).
This is an annotated reference set, not a human-verified one.

## Scores (`python -m bench.score <run>`)

Reading = digits and sign; context = entity, year, unit; mapping = SSMxT concept (8 facts on lines with no
concept in the role are not scored for mapping). Omissions stay in the denominators; abstentions are counted
apart from errors.

| run | ALB2025 exact | CRG2025 exact | reading | context | mapping | abstentions | omissions | errors |
|---|---|---|---|---|---|---|---|---|
| initial | 150/166 | 69/174 | 294/340 | 259/340 | 277/332 | 39 | 7 | 75 |
| after_fix1 | 158/166 | 111/174 | 340/340 | 283/340 | 316/332 | 41 | 0 | 30 |
| corrected | 162/166 | 174/174 | 340/340 | 340/340 | 328/332 | 4 | 0 | 0 |

Fix 1 was written on ALB2025 only; CRG2025 was untouched by it. Fixes 2 to 5 were written after looking at
CRG2025, so CRG2025 is not held out for them.

Checks without the reference (`bench/checks.py`: totals, one value per concept, prior-year column):
first run, 75 of 75 wrong facts were in a failing check, and so were 92 correct facts.
After fix 1, 28 of 30: the two misses are earnings per share printed in sen and read as ringgit.
Prior-year column of ALB2025 against the current-year column of ALB2024: 77 of 77 facts agree.

## Causes

| # | cause | facts made exact by the fix | test | commits |
|---|---|---|---|---|
| 1 | The column header was taken to end at the first amount, so the headings above it ("Non-current assets") were swallowed into the header; on a page whose years sit alone in their cells, the year row became a data row and the note column was read as amounts. | 50 | `test_heading_above_first_amount_stays_a_section` | `e5f7e95` fails, `a7a603b` passes |
| 2 | Docling's grid placed "Group" in one cell only (p86-87) or spread it over all five columns (p88); reading the entity from each column's grid text left a column without an entity, or put the Company 2025 column under Group. | 53 | `test_entity_comes_from_where_the_word_is_printed` | `fb59c76` fails, `1d4bcb2` passes |
| 3 | The local model was offered statement totals as candidates for single lines: "Reserves" went to Equity attributable to owners, "Short term funds" to Current assets. | 8 | `test_model_is_never_offered_a_total_for_a_plain_line` | `f9333b3` fails, `7888c16` passes |
| 4 | The rule for a printed "TOTAL EQUITY" also matched the unlabelled subtotal under "Equity attributable to owners of the parent". | 4 | `test_unlabelled_equity_subtotal_is_not_total_equity` | `f9333b3` fails, `7888c16` passes |
| 5 | Earnings per share printed in sen under a column headed RM was read as ringgit. | 2 | `test_eps_printed_in_sen_under_an_rm_header` | `f9333b3` fails, `7888c16` passes |

Still open: Merger reserve is left without a concept (the model proposed a concept outside role 210000, which
the reader rejects); the impairment line has no concept in role 310000; a label printed on two lines on CRG2025
is split in two rows; comprehensive-income lines (outside the scored scope) give a duplicate owners figure.

## XBRL

`python -m xbrl.build corrected ALB2025` writes `runs/corrected/xbrl/ALB2025.xbrl` (154 facts, Group on the default
member of ConsolidatedAndSeparateFinancialStatementsAxis, Company on SeparateMember, RM'000 with decimals -3).
`xbrl/validate.sh` runs Arelle offline against the official package: XBRL 2.1, Dimensions and Calculation 1.1.
Result: no schema or dimension error on the instance; 8 calculation inconsistencies, all on totals that include
the two lines left without a concept. The messages Arelle raises on the package's own formula and table
linkbases are listed apart. Not run: SSM business rules, mTool. Nothing was lodged.

## Run it

```
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python docling pymupdf pytest arelle-release
.venv/bin/python scripts/fetch_sources.py   # once, needs the network
ollama pull qwen2.5:3b                      # once
./reproduce.sh repro                        # offline from here; ends with "identical to runs/corrected"
```

What ran (Apple M1 Max, 64 GB): Docling 2.156.0 (TableFormer accurate, no OCR, remote services off),
Ollama 0.40.13 with qwen2.5:3b (3.1B, Q4_K_M) on 127.0.0.1 for the 11 lines no rule maps,
Arelle 2.47.6. Full chain: 313 s, peak memory 2.3 GB for the whole process tree,
run with outbound network denied. No paid API call.
