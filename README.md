# GIS-Based Urban Transportation Noise Exposure Assessment and Mitigation Prioritization System

**Hüsamettin Eskiocak** · Hacettepe University · Department of Geomatics Engineering  
**GMT 352 · Geographical Information Systems** · Final project  
**Pilot area** · London Borough of Hounslow, England · **Tools** · QGIS and PostgreSQL/PostGIS

> This page is a short summary. The complete Weeks 1–2 specification, with all requirements, business rules, diagrams, methods and sources, is in [`docs/GMT352_Weeks_1_and_2.md`](docs/GMT352_Weeks_1_and_2.md).

## The question

**Which wards should a municipality investigate first for transport noise, and how many residents would still be exposed after an intervention?**

A busy road may expose thousands of people to moderate noise, while a small community under a flight path faces much higher levels at night. A road barrier can cut traffic noise while aircraft still pass overhead. The system combines road, rail and aircraft noise maps with a population grid so that planners can see both the improvement and the exposure that remains.

Transport noise is a problem shared by cities everywhere. The European Environment Agency estimates that more than one in five Europeans live above the END reporting thresholds, and ranks transport noise among the top three environmental health risks in Europe. Hounslow is a demanding test case because road, rail and Heathrow aircraft noise overlap.

## Link to the Sustainable Development Goals

- **SDG 11** (Sustainable Cities and Communities), target 11.6, and **SDG 3** (Good Health and Well-Being) for night-time exposure.
- Local indicator: the **share of ward residents exposed to at least one transport source**, reported as a range with its uncertainty. It complements Eurostat's self-reported noise indicator `sdg_11_20` with modelled, ward-level evidence.

## How the system works

| Step | What happens |
|---|---|
| 1. Data | Defra Round 4 noise maps (road, rail, Heathrow; 2021, 10 m grid), WorldPop 2021 population, ONS December 2022 wards (22 in Hounslow), OpenStreetMap sensitive sites and buildings. |
| 2. Classification | Every location is **E** (exposed), **B** (below threshold) or **U** (unknown) for each source and indicator (Lden, Lnight). Undocumented zero cells in the road and rail maps receive an estimated level from their surroundings. |
| 3. Two scenarios | **WHO** reference values for health reporting and **END** reporting thresholds (55 dB Lden / 50 dB Lnight) for the official ranking. |
| 4. Population | Residents are allocated from the population grid to each ward. Exposure is reported as a range: at least E, at most E + U. |
| 5. Priority score | Six criteria (severity, exposed people, exposed share, night exposure, hospitals and care homes, multiple sources) are combined with fixed, approved weights into a 0–100 score. Unknown shares are shown beside every score. |
| 6. Interventions | Planners test a hypothetical reduction and see four benefit measures, including residents who move below every threshold and those still exposed to another source. |
| 7. Decisions | An independent decision-maker approves or rejects proposals and weight changes, and the reasons are recorded and published. |

Citizen complaints are handled in a separate, privacy-protecting workflow and never change the official score.

## Design artefacts

| Artefact | Where |
|---|---|
| Problem, SDGs, legal and ethical aspects, research, initial requirements (Week 1) | [Specification, Week 1](docs/GMT352_Weeks_1_and_2.md#week-1--problem-and-initial-requirements) |
| Mini-world, actors, functional and non-functional requirements, business rules (Week 2) | [Specification, Sections 1–5](docs/GMT352_Weeks_1_and_2.md#1-mini-world-definition) |
| Entity–relationship diagram (12 entities) | [Section 6](docs/GMT352_Weeks_1_and_2.md#6-entityrelationship-diagram) |
| Use case diagrams (UML, draw.io) | [Section 7](docs/GMT352_Weeks_1_and_2.md#7-use-case-diagram) · [`docs/diagrams`](docs/diagrams/) |
| Sequence and state machine diagrams | [Section 8](docs/GMT352_Weeks_1_and_2.md#8-sequence-diagram) · [Section 9](docs/GMT352_Weeks_1_and_2.md#9-state-machine-diagram) |
| Priority method and sensitivity tests | [Section 10](docs/GMT352_Weeks_1_and_2.md#10-priority-assessment-method) |

![Key use cases](docs/diagrams/UC_Overview_for_report.png)

## Status

| Milestone | Status |
|---|---|
| Week 1 · Problem, SDGs, legal and ethical aspects, initial requirements | Done. The original proposal is kept in the first commit. |
| Week 2 · Detailed requirements and design diagrams | Done (Revision 1, 16 December 2026). |
| Week 3 · Database with at least 200 rows per table, real data and queries (22 December) | In progress |
| Final report, maximum ten pages (27 December) | Planned |

## Main limitations

- The noise maps describe 2021, a pandemic year. Road traffic was close to normal, but Heathrow's noise contours were much smaller than in 2019, so aircraft exposure is likely underestimated.
- Levels are modelled outdoors at 4 m, not measured, and say nothing about indoor exposure.
- The Heathrow extract does not report levels below about 49 dB Lden and 44 dB Lnight, so WHO aircraft results remain ranges.
- Criterion weights are project judgements without a local expert survey. Sensitivity tests show how much the ranking depends on them.

## Repository structure

```
README.md                          this summary
docs/GMT352_Weeks_1_and_2.md       full Weeks 1–2 specification
docs/diagrams/                     UML use case diagrams (draw.io file and PNG exports)
```

Data credits: Defra (Open Government Licence), ONS, WorldPop and © OpenStreetMap contributors. Complaint, proposal and decision records used for testing are synthetic.
