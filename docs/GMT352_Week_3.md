# Week 3 · Database realisation, real data and queries

**GMT 352 · Final project** · Hüsamettin Eskiocak · 16 December 2026  
Pilot area: London Borough of Hounslow (22 wards, 288,154 residents)

This document reports the Week 3 milestone: the PostgreSQL/PostGIS implementation of the 12-entity design in [`GMT352_Weeks_1_and_2.md`](GMT352_Weeks_1_and_2.md), the integration of real data, labelled synthetic records and six queries with first insights.

| Course requirement | Evidence |
|---|---|
| Database realisation, at least 200 rows per table | 12 tables; every table holds at least 200 labelled synthetic rows next to the real data ([row counts](#database-contents)) |
| Use of real-life datasets | Defra noise maps, ONS boundaries, Census 2021, Ordnance Survey and OpenStreetMap ([data](#real-data)) |
| At least five queries with first insights | Six queries in [`sql/03_queries.sql`](../sql/03_queries.sql), outputs in [`results/query_results.txt`](../results/query_results.txt) ([insights](#queries-and-first-insights)) |

## How to reproduce

| Step | File | What it does |
|---|---|---|
| 1 | [`sql/01_schema.sql`](../sql/01_schema.sql) | Creates the 12 tables, keys, checks and three integrity triggers in schema `noise`. |
| 2 | [`scripts/exposure_pipeline.py`](../scripts/exposure_pipeline.py) | Estimates zero-coded cells, classifies every 10 m cell as E, B or U, allocates residents and aggregates by ward. |
| 3 | [`scripts/facilities_and_scores.py`](../scripts/facilities_and_scores.py) | Evaluates sensitive sites within 15 m and calculates the official END score and two sensitivity rankings. |
| 4 | [`scripts/load_real_data.py`](../scripts/load_real_data.py) | Loads the real data and results (`is_synthetic = false`). |
| 5 | [`scripts/generate_synthetic.py`](../scripts/generate_synthetic.py) | Adds at least 200 labelled synthetic rows to every table (fixed seed). |
| 6 | [`sql/02_constraint_tests.sql`](../sql/02_constraint_tests.sql) | Tries 29 permitted and forbidden inserts and rolls them back. |
| 7 | [`sql/03_queries.sql`](../sql/03_queries.sql) | Runs the six queries. |

The complete database is also available as a PostgreSQL dump, [`database/gmt352_noise.dump`](../database/gmt352_noise.dump) (4.9 MB). To open it:

```bash
createdb gmt352
psql -d gmt352 -c "CREATE EXTENSION postgis; CREATE EXTENSION pgcrypto;"
pg_restore -d gmt352 --no-owner database/gmt352_noise.dump
psql -d gmt352 -f sql/03_queries.sql
```

Tested with PostgreSQL 16 and PostGIS 3.4. The pipeline takes about 10 seconds on a laptop.

## Real data

| Layer | Source | Records in the database |
|---|---|---:|
| Wards | ONS Wards (December 2022) Boundaries UK BFC, `LAD22CD = E09000018` | 22 |
| Residents | Census 2021 TS001 usual residents by output area (Nomis `NM_2021_1`), output areas 2021 BFE V9 clipped to the ward layer | 777 output areas, 288,170 residents |
| Outdoor noise | Defra Strategic Noise Mapping Round 4 (2021): all roads, all railways and Heathrow, Lden and Lnight, 10 m grid | 70,910 band polygons |
| Schools | OpenStreetMap (`amenity=school`), Overpass export of 16 December 2026 | 99 |
| Hospitals and care homes | Ordnance Survey OpenMap Local, Important Building (`Hospital`, `Medical Care Accommodation`, `Hospice`), one point per named site | 1 hospital, 10 care sites |
| Buildings | Ordnance Survey OpenMap Local, Building (tile TQ) | 85,638 footprints used by the zero rule |

The six noise rasters reproduce every statistic in Section 1.2 of the specification exactly.

### Changes from the Weeks 1–2 specification

| Specification | Implementation | Reason |
|---|---|---|
| WorldPop 2021 grid, validated against Census 2021 | Census 2021 output areas as the population cells | The WorldPop file server refused connections from the work environment. Census output areas are official, average about 370 residents in Hounslow and make the WorldPop–Census comparison unnecessary. Residents are still spread uniformly within each cell (BR-09). |
| OSM buildings and facilities | Ordnance Survey buildings; OS hospitals and care sites; OSM schools | OSM recorded only one care home and tagged a medical centre as a hospital. The Ordnance Survey layers are official and complete for these types. |
| WorldPop grid cells in `PopulationGrid` | Output-area polygons, with the area code in a new `cell_code` column and `resolution_m` left null | Irregular cells, as allowed in Section 6.2. |
| Lower-confidence label in BR-24 | New Boolean column `PriorityAssessment.lower_confidence` | The label introduced in Revision 1 needed a field. |

Output areas extend to the middle of the Thames, while wards stop at the bank. Clipping the output areas to the ward layer keeps residents on land; only 16 residents (0.006%) fall on sliver cells outside the ward layer.

## Database contents

All rows produced by the generator carry `is_synthetic = true`. Synthetic zones lie in a separate 20 km × 10 km test area, so they never overlap real wards. Complaints, interventions and decisions are hypothetical by nature; they are placed in real Hounslow wards to demonstrate the workflows and remain labelled synthetic.

| Table | Real rows | Synthetic rows | Total |
|---|---:|---:|---:|
| analysis_zone | 22 | 200 | 222 |
| population_grid | 777 | 200 | 977 |
| noise_polygon | 70,910 | 200 | 71,110 |
| sensitive_facility | 110 | 200 | 310 |
| citizen_complaint | 0 | 220 | 220 |
| analysis_run | 2 | 200 | 202 |
| config_version | 1 | 200 | 201 |
| exposure_assessment | 44 | 200 | 244 |
| exposure_result | 352 | 400 | 752 |
| priority_assessment | 66 | 260 | 326 |
| mitigation_proposal | 0 | 220 | 220 |
| decision | 0 | 248 | 248 |

### Constraint tests

[`sql/02_constraint_tests.sql`](../sql/02_constraint_tests.sql) passes **29 of 29** tests ([output](../results/constraint_tests.txt)). The database rejects, among others: a result whose scenario differs from its assessment, a configuration calibrated on a WHO run, E + B + U that does not equal the ward total, a decision with two targets or none, a planner approving their own proposal or weight change, a second decision on the same proposal version, a revision of a proposal that was not returned, an unverified complaint and a repeated report of the same event.

## Queries and first insights

Borough-wide results for the official END scenario:

| Indicator | Exposed (E) | Below (B) | Unknown (U) |
|---|---:|---:|---:|
| Lden ≥ 55 dB | 222,800 (77.3%) | 65,238 | 116 |
| Lnight ≥ 50 dB | 144,213 (50.0%) | 143,806 | 135 |

By source, aircraft exposes more residents than road traffic even in the pandemic year 2021: 145,612 (50.5%) against 130,994 (45.5%) for Lden; railways 17,233 (6.0%). About 69,400 residents (24% of the borough) are exposed to two or more sources.

**Q1 · Exposure and uncertainty by ward.** Night exposure ranges from 18% in Bedfont to 80% in Hounslow Heath. Under END the unknown share is at most 0.85% (the southern edge of Hanworth Village that the noise extracts do not cover), so no ward carries a lower-confidence label. Under WHO every upper bound is 100%: the Heathrow data do not report levels below 49 dB Lden and 44 dB Lnight, so aircraft exposure against the 45 and 40 dB WHO values cannot be resolved outside the mapped contours. This confirms the design choice to rank on END and report WHO as intervals.

**Q2 · Multiple-source exposure.** In Hounslow Central, 53% of the exposed residents face two or more sources; in eight of the ten listed wards the share exceeds 40%. Aircraft is the dominant source in every one of them. A road-only intervention there would leave most residents exposed, which is exactly the situation the four benefit measures are designed to reveal.

**Q3 · Sensitive facilities (PostGIS `ST_DWithin`, 15 m).** Six of the eleven hospitals and care sites exceed 50 dB Lnight outdoors; the two Hounslow West care homes reach the 60 dB band from road traffic. 80 of 99 schools (81%) lie within 15 m of the 55 dB Lden band. West Middlesex University Hospital stays below 50 dB Lnight within 15 m of its representative point, which falls inside the large hospital footprint; the result illustrates the point-sampling limitation noted in Section 1.2.

**Q4 · Official and exploratory rankings.** The first-review wards are Hounslow West (89.0), Heston Central (74.5), Isleworth (69.4), Hounslow Heath (67.5) and Cranford (66.7). Equal weights keep the same five wards on top and move no ward by more than three places. Entropy weights give 81.5% of the weight to sensitive facilities, because only four wards contain an exposed hospital or care home, and move Chiswick Homefields from 9th to 4th. This is the instability anticipated in Section 10.4 and supports fixed, approved weights for the official ranking. The governance check confirms that every official score uses an independently approved configuration.

**Q5 · Shared investigations (synthetic).** Eight lead complaints carry one set of findings for 10–15 linked complaints each, every complaint with its own private tracking code and outcome. A spatial join places the leads in the 50–65 dB aircraft Lden bands. Complaint counts per ward do not enter the official score (BR-25): Hounslow Heath has the most complaints but ranks fourth.

**Q6 · Intervention alternatives (synthetic).** A recursive query reconstructs each proposal's revision history and review trail in Hounslow West and compares alternatives by cost per definite beneficiary. The proposals are synthetic, so the figures demonstrate the workflow rather than a recommendation.

### What the results say about the method

- **The zero rule matters little for the result.** Of the 222,800 residents classified E for END Lden, only 152 owe that classification to estimated levels alone (at most 1.1% in any ward).
- **The 2021 reference year understates aircraft exposure.** Bedfont, next to Heathrow, ranks 20th. Heathrow's 55 dB Lden contour shrank from 176.2 km² in 2019 to 75.6 km² in 2021, so this ranking should be read as a pandemic-year baseline.
- **C3 discriminates between wards.** The END Lden exposed share ranges from 42% to 100%, so the saturation risk raised in the specification did not occur.

## Limitations

- Noise levels are modelled outdoors at 4 m for 2021 and do not describe indoor exposure.
- Residents are spread uniformly over each output area, including gardens and roads.
- Facilities are sampled within 15 m of one representative point; large sites such as hospitals can be under- or over-estimated.
- Schools are compared using Lden because Lday rasters were not loaded; the school comparison stays experimental.
- Complaints, proposals and decisions are synthetic and test the workflow only.

## Next step

The final report (maximum ten pages) is due on 27 December at 23:59 on HADI.
