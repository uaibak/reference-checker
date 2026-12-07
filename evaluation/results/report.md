# Reference verification evaluation

Generated: `2026-12-07T11:12:58.962776+00:00`
Gold set: `/Users/uaibak/Work Stuff/reference-checker/evaluation/gold_set.jsonl`
Source mode: `replay`
Scholar provider: `serpapi`
Parser version: `2026-12-06-gbt`
Matcher version: `2026-12-07-calibration-ready-v1`

References evaluated: **25**

## Label coverage

| Layer | Labelled references |
|---|---|
| WSC | 1 |
| SCHOLAR | 1 |
| CROSSREF | 0 |
| OPENALEX | 0 |
| DATACITE | 0 |
| SEMANTIC_SCHOLAR | 0 |
| Combined | 1 |

## Parser accuracy

| Field | Labelled | Exact match |
|---|---|---|
| title | 25 | 100.0% |
| first_author | 25 | 100.0% |
| year | 25 | 100.0% |
| journal | 25 | 100.0% |
| volume | 25 | 100.0% |
| issue | 25 | 100.0% |
| pages | 25 | 100.0% |
| doi | 25 | 100.0% |
| publication_type | 25 | 100.0% |

## Source verification

### WSC

| Metric | Value |
|---|---|
| Labelled | 1 |
| Status accuracy | 100.0% |
| Found precision | 100.0% |
| Found recall | 100.0% |
| Found F1 | 100.0% |
| Fixtures missing | 0 |

| Status | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| FOUND | 100.0% | 100.0% | 100.0% | 1 |

### SCHOLAR

| Metric | Value |
|---|---|
| Labelled | 1 |
| Status accuracy | 100.0% |
| Found precision | 100.0% |
| Found recall | 100.0% |
| Found F1 | 100.0% |
| Fixtures missing | 0 |

| Status | Precision | Recall | F1 | Support |
|---|---|---|---|---|
| FOUND | 100.0% | 100.0% | 100.0% | 1 |

### CROSSREF

| Metric | Value |
|---|---|
| Labelled | 0 |
| Status accuracy | 0.0% |
| Found precision | 0.0% |
| Found recall | 0.0% |
| Found F1 | 0.0% |
| Fixtures missing | 0 |

### OPENALEX

| Metric | Value |
|---|---|
| Labelled | 0 |
| Status accuracy | 0.0% |
| Found precision | 0.0% |
| Found recall | 0.0% |
| Found F1 | 0.0% |
| Fixtures missing | 0 |

### DATACITE

| Metric | Value |
|---|---|
| Labelled | 0 |
| Status accuracy | 0.0% |
| Found precision | 0.0% |
| Found recall | 0.0% |
| Found F1 | 0.0% |
| Fixtures missing | 0 |

### SEMANTIC_SCHOLAR

| Metric | Value |
|---|---|
| Labelled | 0 |
| Status accuracy | 0.0% |
| Found precision | 0.0% |
| Found recall | 0.0% |
| Found F1 | 0.0% |
| Fixtures missing | 0 |

## Combined status

Labelled: **1**
Accuracy: **100.0%**

## Confidence calibration

Status: **insufficient_labels**
Labelled score pairs: **2**
Parameters: `a=1.0`, `b=0.0`

Calibration was not fitted. Runtime keeps the heuristic confidence scale until enough manually labelled source decisions are available.

## Candidate ranking

| Source | Labelled | Accepted @1 | Accepted @3 |
|---|---|---|---|
| WSC | 1 | 1 | 1 |
| SCHOLAR | 1 | 1 | 1 |
| CROSSREF | 0 | 0 | 0 |
| OPENALEX | 0 | 0 | 0 |
| DATACITE | 0 | 0 | 0 |
| SEMANTIC_SCHOLAR | 0 | 0 | 0 |

## Parser errors

No parser errors on labelled fields.

## Interpretation

Status metrics are computed only where the gold set contains a manually verified expected status. References with missing replay fixtures are reported as such and are not counted as failures.

## Limitations

- The gold set contains 25 references from a single GB/T 7714 style; high parser accuracy is not evidence of generalisation.
- Labels were curated by a single annotator from the supplied citations, not by independent double annotation.
- Source labels are incomplete for: WSC, SCHOLAR, CROSSREF, OPENALEX, DATACITE, SEMANTIC_SCHOLAR. Precision, recall and combined-status accuracy will remain low-coverage until more records are manually labelled and their fixtures recorded.
- Combined-status labels are incomplete; combined accuracy is computed only on fully labelled references.
