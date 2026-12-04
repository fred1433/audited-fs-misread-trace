# Reading audited financial statements into SSMxT, and measuring the misreads

A small, reproducible bench: the face statements of two Malaysian ACE Market companies (annual reports in PDF,
from each issuer's own website) are read by Docling, turned into facts with provenance by our reader, mapped to
concepts of the SSM taxonomy SSMxT_2022v1 (FS-MFRS entry point), scored against an annotated reference, and
written to an XBRL instance checked offline with Arelle.

The point is the record of what went wrong: the first version of our reader (`f07c02c`) was run once and its
output kept in `runs/initial/`. Each misread was traced to a cause, frozen by a test that fails before the fix
and passes after it, then fixed.

How the history was recorded: the commits were made after the work, in one sitting (the first eight, from the
reader v1 to the last fix, fall within five minutes). They order the steps; their timestamps prove nothing. The evidence for
each fix is that its test fails at the commit before the fix and passes at the commit after it, which anyone can
rerun (see "Check a fix against its commits" below). One exception, said plainly: at `f9333b3` the test for
cause 3, as then written, failed on a `TypeError` (it called `candidates(total=...)`, which the fix added), not on
the behaviour. It has since been rewritten on `map_line`, which existed before the fix; against the reader code of
`f9333b3` the rewritten test fails because totals are offered to the model, and from `7888c16` it passes.

## Documents

| id | issuer | pages read (PDF / printed) | role |
|---|---|---|---|
| ALB2025 | Ancom Logistics Berhad, Annual Report 2025 | 70-71 / 68-69 | development |
| CRG2025 | Carlo Rino Group Berhad, Annual Report 2025 | 88-90 / 86-88 | held out from fix 1 only |
| ALB2024 | Ancom Logistics Berhad, Annual Report 2024 | 67-68 / 65-66 | prior-year check only |

URLs and sha256 are in `sources.json`. Only the cropped statement pages are in `pages/`; the full reports are
downloaded by `scripts/fetch_sources.py`. Both companies report under MFRS; MPERS is not covered. Ancom prints
RM'000; Carlo Rino prints whole ringgit.

## Reference

`reference/typed/*.txt`: 340 facts (statement of financial position and profit or loss, Group and Company,
current and prior year), typed by our agent from the rendered page images, independently of the reader's output,
then re-added against every printed total (`python -m bench.reference` stops if a total does not tie).
This is an annotated reference set. No person re-checked it line by line.

## Scores (`python -m bench.score <run>`)

Reading = digits and sign; context = entity, year, unit; mapping = SSMxT concept. A fact is exact when all three
agree with the reference. Facts on lines with no dedicated concept in the role are scored for reading and context,
not for mapping, and are never counted exact. Omissions stay in the denominators;
abstentions are counted apart from errors.

<!-- synthesis -->
Final run: 340/340 amounts and contexts agreed; 328/332 evaluated mappings agreed; four abstained; eight facts not scored for mapping. Extra output facts and comprehensive-income lines are outside this score.
<!-- /synthesis -->

<!-- scores -->
| both companies, 340 facts | first run | after fix 1 | final |
|---|---|---|---|
| ALB2025, facts exact | 146/166 | 154/166 | 158/166 |
| CRG2025, facts exact (held out from fix 1) | 69/174 | 109/174 | 170/174 (not held out) |
| Reading right | 294/340 | 340/340 | 340/340 |
| Context right | 259/340 | 283/340 | 340/340 |
| Mapping right | 277/332 | 316/332 | 328/332 |
| Abstentions | 39 | 41 | 4 |
| Omissions | 7 | 0 | 0 |
| Wrong results among scored facts | 75 | 30 | 0 |
<!-- /scores -->

Fix 1 was developed on ALB2025. Its effect on CRG2025 was measured before CRG2025 was used to develop fixes 2 to 5,
so the final CRG2025 score is not held out.

Checks without the reference (`bench/checks.py`: totals, one value per concept, prior-year column, paired
parentheses):
<!-- checks -->
First run: 75 of 75 wrong facts were in a failing check, and so were 92 exact facts. After fix 1, 28 of 30: the two misses are earnings per share printed in sen and read as ringgit. Prior-year column of ALB2025 against the current-year column of ALB2024: 77 of 77 facts agree.
<!-- /checks -->

## Causes

<!-- causes -->
| # | cause | facts made exact | caught by a check, no reference (run before the fix) | test | commits |
|---|---|---|---|---|---|
| 1 | The column header was taken to end at the first amount, so the headings above it ("Non-current assets") were swallowed into the header; on a page whose years sit alone in their cells, the year row became a data row and the note column was read as amounts. | 48 | 31 of 48 | `test_heading_above_first_amount_stays_a_section` | `e5f7e95` fails, `a7a603b` passes |
| 2 | Docling's grid placed "Group" in one cell only (p86-87) or spread it over all five columns (p88); reading the entity from each column's grid text left a column without an entity, or put the Company 2025 column under Group. | 51 | 51 of 51 | `test_entity_comes_from_where_the_word_is_printed` | `fb59c76` fails, `1d4bcb2` passes |
| 3 | The local model was offered statement totals as candidates for single lines: "Reserves" went to Equity attributable to owners, "Short term funds" to Current assets. | 8 | 8 of 8 | `test_model_is_never_offered_a_total_for_a_plain_line` | `f9333b3` fails, `7888c16` passes |
| 4 | The rule for a printed "TOTAL EQUITY" also matched the unlabelled subtotal under "Equity attributable to owners of the parent". | 4 | 4 of 4 | `test_unlabelled_equity_subtotal_is_not_total_equity` | `f9333b3` fails, `7888c16` passes |
| 5 | Earnings per share printed in sen under a column headed RM was read as ringgit. | 2 | 0 of 2 | `test_eps_printed_in_sen_under_an_rm_header` | `f9333b3` fails, `7888c16` passes |
<!-- /causes -->

The last column but one is measured on the run just before each fix (`after_fix2` for causes 3 to 5).

Still open: Merger reserve is left without a concept (the model proposed a concept outside role 210000, which
our reader rejects; the reference puts the line in Other reserves, a mapping our reader does not reach yet); the
impairment line has no dedicated concept in the role (Other income or Other expenses by sign is a preparer's call,
left to a person; scored for reading and context only); a label printed on two lines on CRG2025 is split in two
rows; comprehensive-income lines (outside the scored scope) give a duplicate owners figure; a table whose first
row carries a title in the label column would lose its header (not met on these pages, not handled).

## XBRL

<!-- arelle -->
`python -m xbrl.build corrected ALB2025` writes `runs/corrected/xbrl/ALB2025.xbrl` (156 facts; Group on the default member of ConsolidatedAndSeparateFinancialStatementsAxis, Company on SeparateMember, RM'000 with decimals -3; the line printed "Basic and diluted" written to both concepts). `xbrl/validate.sh` runs Arelle offline against the official package (XBRL 2.1, Dimensions, Calculation 1.1).

Checked offline with Arelle: no reported schema or dimension errors on the instance; eight calculation inconsistencies remain. SSM business rules were not run. Not tested in mTool or lodged.

The eight inconsistencies all sit on totals that include a line left out (Merger reserve, Net gains/(losses) on impairment of financial assets). Arelle's messages about the package's own formula and table linkbases are counted apart in `runs/corrected/xbrl/ALB2025_arelle_summary.json`, where `validation_ran` only means Arelle ran to its end.
<!-- /arelle -->

## Run it

Install, with the exact versions that produced `runs/` (Python 3.12, macOS arm64):

```
uv venv --python 3.12 .venv && uv pip install --python .venv/bin/python -r requirements.txt
```

### Recompute the scores from the recorded outputs (seconds, no model, no network)

```
.venv/bin/python -m bench.reference
for r in initial after_fix1 after_fix2 corrected; do .venv/bin/python -m bench.score $r; done
.venv/bin/python -m bench.report
.venv/bin/python -m pytest -q tests
```

### Check a fix against its commits

```
V="$PWD/.venv/bin/python"; W="$PWD/work"
git worktree add ../check-e5f7e95 e5f7e95 && ln -s "$W" ../check-e5f7e95/work
(cd ../check-e5f7e95 && "$V" -m pytest -q -p no:cacheprovider tests)   # fails
git worktree add ../check-a7a603b a7a603b && ln -s "$W" ../check-a7a603b/work
(cd ../check-a7a603b && "$V" -m pytest -q -p no:cacheprovider tests)   # passes
```

The same holds for `fb59c76` / `1d4bcb2` and `f9333b3` / `7888c16`. `work/` holds the SSMxT package fetched by
`scripts/fetch_sources.py`.

### Rerun the whole extraction (minutes, offline once the models are cached)

```
.venv/bin/python scripts/fetch_sources.py              # once, network: reports and the SSMxT package
.venv/bin/python -m reader.docling_pass runs/scratch/docling
                                                       # once, network: Docling fetches its layout and
                                                       # TableFormer models into ~/.cache/huggingface
ollama pull qwen2.5:3b                                 # once, network
./reproduce.sh repro                                   # offline; ends with "identical to runs/corrected"
```

What ran (Apple M1 Max, 64 GB): Docling 2.156.0 (TableFormer accurate, no OCR, remote services off),
Ollama 0.40.13 with qwen2.5:3b (3.1B, Q4_K_M) on 127.0.0.1 for the 11 lines no rule maps,
Arelle 2.47.6. Full chain: 313 s, peak memory 2.3 GB for the whole process tree,
run with outbound network denied. No paid API call.
