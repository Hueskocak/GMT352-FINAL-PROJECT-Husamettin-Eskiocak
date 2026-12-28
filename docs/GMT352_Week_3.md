# Week 3 · Database realisation, real data and queries

**GMT 352 · Final project** · Hüsamettin Eskiocak · 16 December 2026, updated 28 December 2026  
Pilot area: London Borough of Hounslow (22 wards, 288,170 residents)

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
| 2 | [`scripts/exposure_pipeline.py`](../scripts/exposure_pipeline.py) | Estimates zero-coded cells, classifies every 10 m cell as E, B or U, allocates residents to residential building cells and aggregates by ward. |
| 3 | [`scripts/facilities_and_scores.py`](../scripts/facilities_and_scores.py) | Evaluates sensitive sites within 15 m and calculates the official END score and two sensitivity rankings. |
| 4 | [`scripts/load_real_data.py`](../scripts/load_real_data.py) | Loads the real data and results (`is_synthetic = false`). |
| 5 | [`scripts/generate_synthetic.py`](../scripts/generate_synthetic.py) | Adds at least 200 labelled synthetic rows to every table (fixed seed). |
| 6 | [`sql/02_constraint_tests.sql`](../sql/02_constraint_tests.sql) | Tries 29 permitted and forbidden inserts and rolls them back. |
| 7 | [`sql/03_queries.sql`](../sql/03_queries.sql) | Runs the six queries. |

The input files are not stored in the repository because of their size. To rerun steps 2–4, download them from the sources under [Real data](#real-data) and arrange them as follows. Steps 6 and 7 need only the dump.

```
DATA_DIR/raw/   six Defra Round 4 GeoTIFF extracts and facilities.geojson (OpenStreetMap schools)
DATA_DIR/ons/   hounslow_wards_2022_bfc.geojson, hounslow_oa21.geojson, census2021_ts001_hounslow_oa.csv
DATA_DIR/osm/   hounslow_buildings.gpkg, hounslow_important_buildings.gpkg (Ordnance Survey, despite the folder name)
```

The complete database is also available as a PostgreSQL dump, [`database/gmt352_noise.dump`](../database/gmt352_noise.dump) (5.0 MB). To open it:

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
| Hospitals and care homes | Ordnance Survey OpenMap Local, Important Building (`Hospital`, `Medical Care Accommodation`, `Hospice`), one point per named site, checked against the [CQC register](https://www.cqc.org.uk/about-us/transparency/using-cqc-data) of 1 December 2026 | 1 hospital, 8 nursing homes |
| Buildings | Ordnance Survey OpenMap Local, Building (tile TQ) | 85,638 footprints used by the zero rule and the population allocation |

The six noise rasters reproduce every statistic in Section 1.2 of the specification exactly.

### Changes from the Weeks 1–2 specification

| Specification | Implementation | Reason |
|---|---|---|
| WorldPop 2021 grid, validated against Census 2021 | Census 2021 output areas as the population cells | The WorldPop file server refused connections from the work environment. Census output areas are official, average about 370 residents in Hounslow and make the WorldPop–Census comparison unnecessary. |
| OSM buildings and facilities | Ordnance Survey buildings; OS hospitals and care sites; OSM schools | OSM recorded only one care home and tagged a medical centre as a hospital. The Ordnance Survey layers are official. The CQC check removed two sites, Bridgewater House and Bristol Court, which are registered only as homecare agencies, and found no missing nursing home site. |
| WorldPop grid cells in `PopulationGrid` | Output-area polygons, with the area code in a new `cell_code` column and `resolution_m` left null | Irregular cells, as allowed in Section 6.2. |
| Lower-confidence label in BR-24 | New Boolean column `PriorityAssessment.lower_confidence` | The label introduced in Revision 1 needed a field. |
| BR-09: residents spread uniformly over each population cell | Residents spread uniformly over the **residential building cells** of each output area: 10 m cells whose centre lies inside an Ordnance Survey building, excluding non-residential Important Buildings (schools, places of worship, stations, airport buildings and similar). Care homes and hospices stay residential because Census usual residents include them. | Uniform spreading placed 77% of residents on roads, railways, parks and gardens, which are the loudest or the quietest cells. Building cells follow the END practice of counting residents in dwellings. They take the mapped level at their own position; only zero-coded cells take the loudest level within 20 m. The effect of using the most exposed façade is tested in the [method review](#method-review). Every output area contains residential building cells, so no fallback was needed. |

Output areas extend to the middle of the Thames, while wards stop at the bank. Output areas are clipped to the ward layer, and because residents are placed only in buildings, all 288,170 residents fall inside the 22 wards.

## Database contents

All rows produced by the generator carry `is_synthetic = true`. Synthetic zones lie in a separate 20 km × 10 km test area, so they never overlap real wards. Complaints, interventions and decisions are hypothetical by nature; they are placed in real Hounslow wards to demonstrate the workflows and remain labelled synthetic.

| Table | Real rows | Synthetic rows | Total |
|---|---:|---:|---:|
| analysis_zone | 22 | 200 | 222 |
| population_grid | 777 | 200 | 977 |
| noise_polygon | 70,910 | 200 | 71,110 |
| sensitive_facility | 108 | 200 | 308 |
| citizen_complaint | 0 | 220 | 220 |
| analysis_run | 2 | 200 | 202 |
| config_version | 1 | 200 | 201 |
| exposure_assessment | 44 | 200 | 244 |
| exposure_result | 352 | 400 | 752 |
| priority_assessment | 66 | 260 | 326 |
| mitigation_proposal | 0 | 220 | 220 |
| decision | 0 | 252 | 252 |

### Constraint tests

[`sql/02_constraint_tests.sql`](../sql/02_constraint_tests.sql) passes **29 of 29** tests ([output](../results/constraint_tests.txt)). The database rejects, among others: a result whose scenario differs from its assessment, a configuration calibrated on a WHO run, E + B + U that does not equal the ward total, a decision with two targets or none, a planner approving their own proposal or weight change, a second decision on the same proposal version, a revision of a proposal that was not returned, an unverified complaint and a repeated report of the same event.

## Queries and first insights

Borough-wide results for the official END scenario:

| Indicator | Exposed (E) | Below (B) | Unknown (U) |
|---|---:|---:|---:|
| Lden ≥ 55 dB | 217,047 (75.3%) | 71,100 | 23 |
| Lnight ≥ 50 dB | 140,839 (48.9%) | 147,307 | 23 |

By source, aircraft exposes more residents than road traffic even in the pandemic year 2021: 146,487 (50.8%) against 119,563 (41.5%) for Lden; railways 15,231 (5.3%). At least 62,830 residents (21.8% of the borough) are exposed to two or more sources.

**Q1 · Exposure and uncertainty by ward.** Night exposure ranges from 16% in Bedfont to 80% in Hounslow Heath. Under END the unknown share is at most 0.14% (the southern edge of Hanworth Village that the noise extracts do not cover), so no ward carries a lower-confidence label. Under WHO every upper bound is 100%: the Heathrow data do not report levels below 49 dB Lden and 44 dB Lnight, so aircraft exposure against the 45 and 40 dB WHO values cannot be resolved outside the mapped contours. This confirms the design choice to rank on END and report WHO as intervals.

**Q2 · Multiple-source exposure.** In Hounslow Central, 56% of the exposed residents face two or more sources; in five of the ten listed wards the share exceeds 40%. Aircraft is the dominant source in every one of them. A road-only intervention there would leave most residents exposed, which is exactly the situation the four benefit measures are designed to reveal.

**Q3 · Sensitive facilities (PostGIS `ST_DWithin`, 15 m).** Five of the nine hospitals and nursing homes reach 50 dB Lnight outdoors; the two Hounslow West care homes reach the 60 dB band from road traffic. 80 of 99 schools (81%) lie within 15 m of the 55 dB Lden band. West Middlesex University Hospital stays below 50 dB Lnight within 15 m of its representative point, which falls inside the large hospital footprint; the result illustrates the point-sampling limitation noted in Section 1.2.

**Q4 · Official and exploratory rankings.** The first-review wards are Hounslow West (89.9), Heston Central (84.3), Isleworth (69.4), Hounslow Heath (68.7) and Cranford (67.0). Equal weights keep the same five wards on top and move no ward by more than one place. Entropy weights give 78.8% of the weight to sensitive facilities, because only four wards contain an exposed hospital or care home, and move Chiswick Homefields from 8th to 4th. This is the instability anticipated in Section 10.4 and supports fixed, approved weights for the official ranking. The governance check confirms that every official score uses an independently approved configuration.

**Q5 · Shared investigations (synthetic).** Eight lead complaints carry one set of findings for 12–15 linked complaints each, every complaint with its own private tracking code and outcome. A spatial join places seven of the eight leads in the 55–70 dB aircraft Lden bands; the Bedfont lead lies outside the mapped aircraft contours. Complaint counts per ward do not enter the official score (BR-25): Feltham North has as many complaints as any ward (20) but ranks 17th.

**Q6 · Intervention alternatives (synthetic).** A recursive query reconstructs each proposal's revision history and review trail in Hounslow West and compares alternatives by cost per definite beneficiary. The proposals are synthetic, so the figures demonstrate the workflow rather than a recommendation.

### What the results say about the method

- **The zero rule matters little for the result.** Of the 217,047 residents classified E for END Lden, only 501 owe that classification to estimated levels alone (at most 1.4% in any ward).
- **Bedfont ranks 20th because of geography, not an error.** Only 22% of Bedfont's residents are above 55 dB Lden from aircraft, against 100% in Hounslow West and 96% in Cranford. The southern flight path crosses only the north of Bedfont, while almost all of Hounslow West and Cranford lies under the flight paths. The 2021 reference year widens the gap: Heathrow's 55 dB Lden contour shrank from 176.2 km² in 2019 to 75.6 km² in 2021.
- **C3 discriminates between wards.** The END Lden exposed share ranges from 34% to 100%, so the saturation risk raised in the specification did not occur.

## Method review

After the first run, each methodological choice was tested by changing it and recomputing the ranking. The scripts are deterministic. [`checks/planned_tests.py`](../checks/planned_tests.py) reproduces the allocation, criterion and sensitivity figures ([output](../results/planned_tests.txt)); the façade test and the recalculation have their own scripts. Only the count of all care homes in the CQC paragraph was a one-off check without a published script.

**Population allocation.** The first run spread residents uniformly over every 10 m cell of an output area, which put 77% of them on roads, railways, parks and gardens. The final run places them in residential buildings (see [changes](#changes-from-the-weeks-12-specification)).

| END result | Uniform over output area | Residential buildings (final) |
|---|---:|---:|
| Lden exposed | 222,800 (77.3%) | 217,047 (75.3%) |
| Lnight exposed | 144,213 (50.0%) | 140,839 (48.9%) |
| Road, Lden | 45.5% | 41.5% |
| Two or more sources, Lden | 24.1% | 21.8% |
| First-review wards | same five | same five |
| Largest rank change | – | 2 places |

The change lowers road exposure most, as expected, because road cells themselves no longer hold residents. The ranking is robust to it.

**Criterion C5 is the most influential.** Only four wards contain a hospital or nursing home at or above 50 dB Lnight, yet the criterion carries 20 points. Its 95th percentile reference is one site, so a single exposed site earns all 20. Without C5 (other weights rescaled), Isleworth falls from 3rd to 11th and Chiswick Homefields from 8th to 16th.

**Care sites checked against the CQC register.** The Care Quality Commission lists every regulated care location in England. The check removed two Ordnance Survey sites that are not care homes, which raised Heston Central from 74.3 to 84.3 and moved Chiswick Homefields from 11th to 8th. The first-review wards and their order did not change. The register also lists small residential care homes without nursing, which the specification does not count. Counting them all, located by postcode, would move Isleworth from 3rd to 9th and Osterley & Spring Grove from 7th to 2nd, so the definition of C5 should be agreed with the municipality.

**C3 and C4 overlap.** The day and night exposed shares correlate at r = 0.95 (Spearman 0.93). Removing C3 moves no ward by more than two places, so the overlap does not distort the ranking, but together the two criteria count one dimension twice.

**Effective weights differ from nominal weights.** C1, C2 and C5 are scaled to their 95th percentile, while C3, C4 and C6 enter as raw fractions. As a result C6 never exceeds 5.6 of its 10 points (the highest multiple-source share is 56%) and C3 contributes at least 3.4 points to every ward. The weights in Section 10 therefore describe the maximum contribution of each criterion, not its actual influence.

**Sources are not summed energetically.** A cell is exposed when any single source reaches its threshold, as END reporting does per source. Two sources each just below 55 dB can together exceed it, so combined exposure is a lower estimate.

**Most exposed façade.** END reporting assigns residents the level at the most exposed façade, while this pipeline reads the level at the building cell. Taking the loudest level within 20 m of each building gives an upper estimate: 97.0% of residents at or above 55 dB Lden, 65.8% at or above 50 dB Lnight and 52.5% exposed to two or more sources. The top three wards stay the same; Chiswick Homefields rises from 8th to 4th and Cranford falls to 6th. The official shares are therefore cautious ([script](../checks/facade_sensitivity.py)).

**Zero-coded cells.** Section 1.2 of the specification asked how the estimated levels are distributed. The table covers all cells inside the 22 wards under END; no estimate was left U.

| Source, indicator | Location | Zero-coded cells | Share of all cells | Estimated E | Estimated B | Median estimate |
|---|---|---:|---:|---:|---:|---:|
| Road, Lden | Building | 296 | 0.1% | 23.0% | 77.0% | 50.4 dB |
| Road, Lden | Other | 1,480 | 0.3% | 0.1% | 99.9% | 40.6 dB |
| Road, Lnight | Building | 3,270 | 0.6% | 7.4% | 92.6% | 42.4 dB |
| Road, Lnight | Other | 14,206 | 2.5% | 0.1% | 99.9% | 35.8 dB |
| Rail, Lden | Building | 58,211 | 10.4% | 1.0% | 99.0% | 40.6 dB |
| Rail, Lden | Other | 264,469 | 47.3% | 0.0% | 100.0% | 40.3 dB |
| Rail, Lnight | Building | 68,803 | 12.3% | 0.9% | 99.1% | 35.5 dB |
| Rail, Lnight | Other | 330,877 | 59.1% | 0.0% | 100.0% | 35.3 dB |

Most railway zeros lie far from any railway and take the reporting floor. The estimates matter mainly beside loud roads, where nearly a quarter of the few masked building cells become E for Lden. WHO shares are in the [output](../results/planned_tests.txt).

**Tests planned in Section 10.4.** All tests are exploratory and leave the official ranking unchanged.

| Test | Result |
|---|---|
| Raw criteria, minimum / median / maximum | C1 4.2 / 6.2 / 8.3 dB; C2 4,480 / 9,175 / 16,030 residents; C3 0.34 / 0.83 / 1.00; C4 0.16 / 0.53 / 0.80; C5 0 / 0 / 2 sites; C6 0.00 / 0.23 / 0.56 |
| Hybrid weights, 21 values of α | Hounslow West, Heston Central and Isleworth are the first three in all 21. The official first five hold only for α of 0.95 and 1; for smaller values Chiswick Homefields replaces Cranford. |
| Scaling by the 99th percentile or the maximum | Largest change four places. Osterley & Spring Grove replaces Isleworth in the first five. |
| Leaving out one criterion | Two places for C1, C3, C4 or C6, four for C2 and eight for C5. |
| Spearman correlation of 0.80 or higher | C3–C4 (0.93) and C3–C6 (0.80) |
| Zero estimation: ring mean, 10 m ring, 30 m ring, every estimate U | Largest change one place; the first five keep their order. The strict variant leaves 16.7% of residents U for Lden, so the estimates add certainty but do not drive the order. |
| Lower-confidence limit of 1%, 10% or 20% | No effect. The largest unknown share is 0.14%, so no ward would carry the label. |
| E/B/U rule, 27 combinations | 19 E, 1 B and 7 U, as in the specification, with no mismatch. |
| Exceptional exposure, 99th percentile | The rule as specified flags almost every ward, because one populated road or rail cell is enough. Only the aircraft cutoff is selective: 2,442 of the residents above 65.9 dB Lden live in Cranford. The rule needs a minimum number of residents, so `extreme_flag` stays `unknown` in the official results. |

Hounslow West is first in every test. **Isleworth's third place is not stable**: it depends on one exposed care site and on the scaling reference.

**Independent recalculation.** A second script with different spatial operations (point-in-polygon joins and nearest-neighbour trees) reproduces every ward rank, every score within 0.01 points and the borough totals within two residents ([script](../checks/independent_recalculation.py)).

## Limitations

- Noise levels are modelled outdoors at 4 m for 2021 and do not describe indoor exposure.
- Only usual residents at home are counted. People at work, school or outdoors during the day are not represented. Dynamic population mapping would address this, but needs hourly noise maps and mobility data that the Defra Lden and Lnight rasters do not provide. Ganić, Rajé and van Oosten (2023) built such maps for Heathrow with London Travel Demand Survey data and found 10.9% more highly annoyed people than with census-based contours ([Journal of Transport Geography 106](https://ideas.repec.org/a/eee/jotrge/v106y2023ics0966692322002502.html)). The night indicator is unaffected, because people sleep at home.
- Residents are spread uniformly over the residential buildings of each output area; flats on upper floors and quiet rear façades are not distinguished.
- Facilities are sampled within 15 m of one representative point; large sites such as hospitals can be under- or over-estimated.
- Schools are compared using Lden because Lday rasters were not loaded; they are reported in Q3 and do not enter the score, which uses night exposure of residential care.
- Complaints, proposals and decisions are synthetic and test the workflow only.

## Final report

The [final report](GMT352_Final_Report.pdf) summarises the whole project in ten pages.
