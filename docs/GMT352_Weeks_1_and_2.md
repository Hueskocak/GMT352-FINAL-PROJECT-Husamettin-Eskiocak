# GIS-Based Urban Transportation Noise Exposure Assessment and Mitigation Prioritization System

> **Revision 1 — 16 December 2026**
>
> The Hounslow extracts contain unresolved background cells and incomplete coverage. This revision distinguishes exposed, below-threshold and unknown locations. It separates WHO health reporting from END ranking, gives population bounds and reports uncertainty beside every score. Zero-coded road and railway cells receive an estimated level from their surroundings. Fixed weights govern multi-criteria decision analysis (MCDA). The design reports four measures of intervention benefit and expands the data model from 9 to 12 entities.

> **Status, 28 December 2026.** This is the design document written before implementation. Where the implementation differs, a **Week 3** note marks the place, and the [Week 3 report](GMT352_Week_3.md#changes-from-the-weeks-12-specification) lists all changes. The web interface, accounts and complaint portal described here are design requirements; only the database, analysis and queries were built.

**Hüsamettin Eskiocak** · Hacettepe University · Department of Geomatics Engineering  
**GMT 352 · Geographical Information Systems** · Final project · Weeks 1 and 2 · Original specification dated 15 December 2026  
**Pilot area** · London Borough of Hounslow, England · **Tools** · PostgreSQL/PostGIS and Python; the layers can be opened in QGIS  
[Project repository](https://github.com/Hueskocak/GMT352-FINAL-PROJECT-Husamettin-Eskiocak) · [Week 1 proposal at its first commit](https://github.com/Hueskocak/GMT352-FINAL-PROJECT-Husamettin-Eskiocak/blob/1501383ebeef42dab009e8a17b1c54a4c14317c2/README.md)

**Which Hounslow wards should the municipality investigate first, and how many residents would still be exposed after an intervention?**

A road barrier may reduce traffic noise while aircraft still pass overhead. Planners need to see both improvements and the exposure that remains. The system uses modelled outdoor levels around homes, reports uncertainty and records the reasons for municipal decisions.

**Terminology.** A *screening threshold* is the value used to classify a noise level for a source and indicator. A *WHO reference value* is the health-based value used in the WHO scenario. An *END reporting threshold* is the common reporting value used in the Environmental Noise Directive (END) scenario. Equality counts as exposure in both scenarios. Neither comparison establishes a legal violation.

## Project milestones

| Course milestone | Evidence in this document |
|---|---|
| Week 1 · 8 December | [Problem and scope](#problem-and-scope), [SDGs and local measures](#sustainable-development-goals), [legal and ethical considerations](#legal-and-ethical-considerations), [research](#research-informing-the-design) and [seven initial requirements](#initial-system-requirements). The repository and the Week 1 proposal are linked above. |
| Week 2 · 15 December | [Mini-world](#1-mini-world-definition), [actors and stakeholders](#2-actors-and-stakeholders), [functional requirements](#3-functional-requirements), [quality requirements](#4-non-functional-requirements) and [business rules](#5-business-rules). |
| Week 2 · Design diagrams | [Entity–relationship model](#6-entityrelationship-diagram), [use cases](#7-use-case-diagram), [intervention sequence](#8-sequence-diagram) and [complaint states](#9-state-machine-diagram). The diagrams use Mermaid and are embedded in this document. A UML version of the use cases is in the [`diagrams`](diagrams/) folder. |
| Design method and checks | [Priority assessment](#10-priority-assessment-method) and [implementation checks](#verification-and-handover). |

These are course milestones. The first visible [repository commit](https://github.com/Hueskocak/GMT352-FINAL-PROJECT-Husamettin-Eskiocak/commit/1501383ebeef42dab009e8a17b1c54a4c14317c2), dated **15 December 2026**, adds the Week 1 proposal as `README.md`. The dates of the milestones and the Git history serve different purposes. Section 1.2 reports actual raster checks. Worked examples are illustrative. Database implementation, resident estimates and query results belong to Week 3.

## Week 1 · Problem and initial requirements

### Problem and scope

A busy road may expose thousands of residents to moderate noise. A smaller community under a flight path may experience much higher levels at night. Ranking neighbourhoods by the loudest location alone overlooks how many people live there. Ranking them by population alone can overlook severe exposure in smaller communities.

Municipal planners can use PostGIS, with QGIS as a viewer, to compare outdoor noise around homes and estimate how many residents each source affects. The [European Environment Agency](https://www.eea.europa.eu/en/analysis/publications/environmental-noise-in-europe-2025) estimates that road traffic exposes 92 million people in Europe to levels above the 55 dB Lden END reporting threshold. The corresponding estimates are 18 million for rail and 2.6 million for aircraft. A resident can belong to more than one group. Section 1.3 lists the WHO reference values for individual sources. The [EEA's 2025 assessment](https://www.eea.europa.eu/en/newsroom/news/europeans-exposed-to-harmful-noise-pollution-levels/) finds that more than 20% of Europeans are exposed above END reporting thresholds and more than 30% above the stricter WHO recommendations. [Among environmental health threats](https://www.eea.europa.eu/en/analysis/publications/environmental-noise-in-europe-2025), transport noise ranks in the top three, behind air pollution and temperature-related factors. The problem is therefore common to cities everywhere, while Hounslow provides a demanding test because road, rail and aircraft sources overlap.

[Hounslow’s Tall Building Study, Section 4.6.4](https://www.hounslow.gov.uk/downloads/file/13810/hounslow-tall-building-study-2024-compressed-1-#page=38) identifies Heathrow flight paths and major road corridors, including the M4 and A4, as local noise sources. The pilot will examine road, rail and aircraft layers wherever they provide sufficient evidence. Another municipality can apply the same process with its own reporting boundaries, maps, population grid and guidance.

**Expected outputs.** Staff will see noise bands, resident exposure intervals, uncertainty, sensitive sites, wards in priority order with their uncertainty, reasons for any missing score and comparable intervention outcomes. Residents will see aggregate results, the limits of the evidence and released municipal decisions.

### Sustainable Development Goals

The primary goal is [SDG 11, Sustainable Cities and Communities](https://sdgs.un.org/goals/goal11). Target 11.6 calls for reducing the environmental impact of cities per person. [SDG 3, Good Health and Well-Being](https://sdgs.un.org/goals/goal3) provides a public health rationale for a separate analysis of night-time exposure because [environmental noise can disturb sleep](https://www.who.int/europe/health-topics/noise/protecting-people-from-harmful-exposure-to-environmental-noise).

The local indicator is the **share of all ward residents exposed to at least one transport source**. For each scenario and indicator, E counts residents confirmed exposed, B counts those confirmed below every applicable screening threshold and U counts those whose combined status is unknown. T denotes the total resident population. The range expresses uncertainty in classification.

This local measure complements [Eurostat’s noise indicator, sdg_11_20](https://ec.europa.eu/eurostat/databrowser/product/page/sdg_11_20), which records what households report about noise from neighbours or the street. The maps cannot establish how residents feel. UN indicators 11.6.1 and 11.6.2 measure municipal waste management and particulate matter respectively. The pilot reports noise as a supplementary local measure. It cannot establish changes in disease or mortality under SDG 3.

| Local monitoring question | Measure for a ward and one indicator |
|---|---|
| What share of residents is exposed? | Report the percentage between E divided by T and (E + U) divided by T for Lden and Lnight separately. |
| How complete is the evidence? | Report the classified share (E and B together) and the unknown share (U), both relative to T. |
| Where do sources overlap? | Report both bounds for residents exposed to at least two sources. Count triple overlaps once. |
| What could an intervention change? | Compare the same residents before and after the intervention. Show the four benefit measures in Section 6.4 and the remaining exposure interval. |

A zero or unknown denominator makes the corresponding percentage unavailable. For comparisons over time, hold boundaries, population definitions, source coverage and screening thresholds constant or document a break in the series. Keep simulated effects separate from observed changes.

### Legal and ethical considerations

- **Privacy.** An event location, time or free-text description could identify someone even without a name. Treat reports as restricted records. Limit public disclosure, review small counts and apply a documented retention schedule. The pilot follows the design principles in the ICO guidance on [identifiability](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/how-do-we-ensure-anonymisation-is-effective/) and [storage limitation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/storage-limitation/).
- **Accountability.** Keep the submitter and decision-maker separate. Record reasons for decisions, including departures from the recommended order. Keep severe exposure visible in small communities and do not give additional weight to areas with more active complainants.
- **Regulatory context.** Use the [English strategic noise mapping framework](https://www.gov.uk/government/publications/strategic-noise-mapping-2022/explaining-the-2022-noise-maps) for the pilot. Identify the authority, jurisdiction, effective date and purpose of any legally binding limit separately from a health guideline.
- **Licensing.** Keep the licence and attribution for every release. Credit Defra, ONS, Ordnance Survey, the Care Quality Commission and [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright) where their data are used. Use the Open Government Licence identified on the Defra releases. Keep the attribution required by each release. WorldPop was planned but not used in Week 3. Apply ODbL attribution and any applicable share-alike terms when distributing OpenStreetMap data or derived databases. Review licence compatibility before publishing combined layers.
- **Handling reports.** Use synthetic complaints in the course database. Before any live collection, the operator must document its purpose and [lawful basis under the UK GDPR](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/lawfulness-fairness-and-transparency/), inform residents, set a retention period, assess privacy risks and restrict access. Verification does not guarantee anonymity. Apply the ICO principles of [data minimisation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-protection-principles/a-guide-to-the-data-protection-principles/data-minimisation/) and [data protection by design](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/accountability-and-governance/guide-to-accountability-and-governance/data-protection-by-design-and-by-default/).
- **Indoor exposure.** The main analysis uses residential outdoor levels. A separate sensitivity exercise could test assumptions about [window position and insulation](https://pubmed.ncbi.nlm.nih.gov/29346318/). The system has no evidence about individual dwellings or time spent outdoors.

### Research informing the design

**GIS exposure assessment.** Ko, J. H., Chang, S. I. and Lee, B. C. (2011). [Noise impact assessment by utilizing noise map and GIS. A case study in the city of Chungju, Republic of Korea](https://doi.org/10.1016/j.apacoust.2010.09.002). *Applied Acoustics*, 72(8), 544–550. [Scopus record 79954629043](https://www.scopus.com/pages/publications/79954629043) · [University of Seoul publication record](https://pure.uos.ac.kr/en/publications/noise-impact-assessment-by-utilizing-noise-map-and-gis-a-case-stu/)

In Chungju, the authors compared a road noise map with applicable standards to locate exceedances. They used a three-dimensional façade map to estimate the population exposed at different levels. This distinction matters because a large area of noisy land may have very few residents. Our design first classifies noise polygons and then intersects them with population cells (FR-06 to FR-13). This makes neighbourhood comparisons feasible without floor counts, building occupancy or individual addresses. It cannot distinguish different façades of one building.

**Intervention priorities.** Ruiz-Padillo, A., Torija, A. J., Ramos-Ridao, A. F. and Ruiz, D. P. (2016). [Application of the fuzzy analytic hierarchy process in multi-criteria decision in noise action plans. Prioritizing road stretches](https://doi.org/10.1016/j.envsoft.2016.03.009). *Environmental Modelling & Software*, 81, 45–55.

The authors used the fuzzy analytic hierarchy process (FAHP) to weight 9 variables for prioritising road sections from 19 expert questionnaires returned and processed ([author manuscript](https://salford-repository.worktribe.com/OutputFile/1488938), Section 2.3). In Section 3.1, the original FAHP calculation, which the authors preferred, assigns **21.00%** to the exposed population, **18.97%** to exposed noise-sensitive centres and **14.77%** to the attenuation required. These findings support the inclusion of population, sensitive sites and severity in Section 10. The same panel gave citizen complaints 9.05%. This project deliberately keeps complaint volume out of the score (BR-25) so that more active complainants cannot raise a ward's priority. Hounslow compares entire wards exposed to several transport sources. The six pilot weights reflect project judgements and require independent approval.

**Contribution of this project.** The pilot tests whether an intervention that helps many people for one source still ranks highly when other sources are considered. It links ward-level exposure, the remaining exposed population, a separate complaint investigation process and the recorded municipal decision. The contribution lies in how the municipality can use these results together.

### Initial system requirements

The last column links the original seven capabilities to the detailed functional requirements (FR), non-functional requirements (NFR) and business rules (BR).

| ID | User | Initial requirement | Week 2 detail |
|---|---|---|---|
| R1 | GIS analyst | Record the source, reference year, licence, spatial resolution and coverage of each layer. Flag missing data and separate modelled values from synthetic test records. | FR-01–05 |
| R2 | GIS analyst | Map each transport source for Lden and Lnight under WHO and END. Estimate exposure bounds from the population grid and count overlapping residents once. | FR-06–13 |
| R3 | Environmental health officer | Compare the outdoor maximum within 15 m of each site by source. Use Lday for schools and Lnight for hospitals and nursing homes. | FR-14–17 |
| R4 | Municipal planner | Review the official END ranking of wards. Compare the order by confirmed night exposure, exposed share and multiple-source exposure. | FR-24–31 |
| R5 | Municipal planner | Select a source and a hypothetical reduction in decibels. Compare four measures of benefit and identify the other sources that continue to affect residents. | FR-32–37 |
| R6 | Decision-maker | Review each recommendation, inspect the underlying data and record a reason for accepting or changing the priority. | FR-40–42, FR-47–48, BR-59 |
| R7 | Resident | View neighbourhood summaries with data dates, coverage gaps and an explanation of the noise indicators. | FR-43–46, NFR-25–28 |

## Week 2 · System requirements and design

Sections 1–9 define the scope, actors, requirements, rules, data model and workflows. Section 10 defines the official ranking and the sensitivity checks.

## 1. Mini-world Definition

### 1.1. Purpose and scope

A municipal planner needs to see both the number of residents affected by transport noise and the share of each neighbourhood that they represent. A busy road may affect many people, while a smaller community under a flight path may experience exceptionally high noise. The system maps both situations, flags areas needing review and records why an official chose a particular intervention.

The pilot focuses on **Hounslow, London**. The wider London ward dataset supplies administrative boundaries for comparison and testing. Each result identifies its study area, boundary year and analysis run. London-wide boundaries alone do not establish London-wide noise coverage. A different municipality can supply its own boundaries, population grid, noise maps and screening thresholds.

The system covers road, railway and aircraft noise outdoors. It uses residential population estimates as a proxy for exposure at home. A separate workday distribution can support daytime analysis when available. When a daytime layer is missing, the residential grid may be used only as an explicitly labelled proxy. The system does not infer indoor levels, insulation, time spent outdoors, individual movements or medical outcomes. Industrial, construction and recreational noise fall outside the pilot.

### 1.2. Data and spatial representation

| Input | Pilot source | Use |
|---|---|---|
| Administrative areas | Office for National Statistics (ONS), [December 2022 UK ward boundaries](https://www.data.gov.uk/dataset/b6b33be9-01ab-4720-a43e-8992ce2a84e6/wards-december-2022-boundaries-uk-bfc), full resolution and clipped to the coastline | Select the 22 wards of Hounslow using `LAD22CD = 'E09000018'`. Keep the boundary version with the run. |
| Outdoor noise | Defra Round 4 [road](https://environment.data.gov.uk/dataset/562c9d56-7c2d-4d42-83bb-578d6e97a517), [railway](https://environment.data.gov.uk/dataset/3fb3c2d7-292c-4e0a-bd5b-d8e4e1fe2947) and [Heathrow](https://environment.data.gov.uk/dataset/dac9cba4-abe7-43bd-b8e9-8a83da52edd8) GeoTIFF extracts | Use the all-road and all-rail layers once. Major routes are already included. Retain the original grid and its background codes. |
| Resident population | [WorldPop UK 2021](https://hub.worldpop.org/geodata/summary?id=75899), provisional release R2025A. **Week 3:** replaced by Census 2021 output areas, with residents placed in residential building cells, see the [Week 3 report](GMT352_Week_3.md#changes-from-the-weeks-12-specification) | Allocate people per original 3 arc-second WGS 84 grid cell using area fractions. Compare ward totals with Census 2021. |
| Population reference | Census 2021 usual residents by ward | Match the geographical definition and ward codes before calculating the relative error. |
| Sensitive sites and buildings | **Week 3:** Ordnance Survey OpenMap Local for buildings, hospitals and care sites; OSM for schools. Originally planned: OpenStreetMap (OSM), [Geofabrik Greater London snapshot](https://download.geofabrik.de/europe/united-kingdom/england/greater-london/index.html) `greater-london-220101.osm.pbf` | Check site coverage by type and use building footprints when interpreting zero-coded road and railway cells. |
| Complaints, proposals and decisions | Labelled synthetic records | Test verification, case handling and independent municipal review without collecting residents' personal information. |

**Spatial processing.** Use British National Grid (EPSG:27700) for area and distance calculations. Defra's [2022 strategic noise mapping](https://www.gov.uk/government/publications/strategic-noise-mapping-2022/explaining-the-2022-noise-maps) provides modelled outdoor levels. The pilot uses the 10 m grid at a receiver height of 4 m. The input maps already account for sound propagation. No additional sound propagation simulation is performed.

Keep original population cell IDs and transform their full footprints before clipping. Read the noise band for the correct source and indicator. Split decibel classes at the applicable screening thresholds before merging adjacent cells into polygons. Preserve unknown areas, original levels and source version keys. Use the original grid whenever a class straddles a threshold after an intervention.

#### Classifying locations

Use one state per location, transport source, indicator and scenario. First distinguish a valid acoustic level from a missing or background code.

| State | Interpretation | Evidence |
|---|---|---|
| E | Exposed | A valid level equals or exceeds the screening threshold. |
| B | Below threshold | A valid level is lower, or a documented bound or an estimated level from the rules below falls below the threshold. |
| U | Unknown | The available evidence cannot resolve the comparison. |

Each release has an immutable key in the external, versioned dataset catalogue. The catalogue retains the provider, location, acquisition date, reference year, version, licence, checksum, CRS, resolution, spatial coverage, origin, reporting limits and processing history. Distinguish a missing layer from a confirmed absence of a source. A replacement receives a new key.

| Noise catalogue field | Meaning |
|---|---|
| `observed_min_db` | Lowest valid acoustic level after decoding the file. Retain the raw background codes separately. |
| `documented_cutoff_db` | Lower reporting limit supplied by the provider for the metric. Record whether the limit varies by airport. |
| `edge_level_db` | Representative level at the valid side of a truncation boundary, supported by the edge distribution. Leave unavailable when the boundary cannot be identified. |
| `nodata_reason` | Evidence for truncation, a location outside coverage or an unresolved cause. Document any spatial differences. |
| `zero_semantics` | Meaning of zero in that release, the evidence supporting the interpretation and the estimation rule used. |

For confirmed lower-level truncation, let D be `documented_cutoff_db`, H be `edge_level_db` and C be the effective cutoff in dB.

$$
C=\max(D,H)
$$

A truncated value is below C. Assign B when C is at or below the screening threshold and U when C is higher. A location outside model coverage, outside the supplied extract or missing for an unknown reason receives U. An unsupported reporting limit cannot establish B. The GeoTIFF sentinel alone cannot identify why a cell is missing.

Defra documents 40 dB Lden and 35 dB Lnight for roads and railways. The corresponding lowest airport limits vary with the data supplied by the airport authority. The Heathrow edges support approximately 49 dB Lden and 44 dB Lnight. Both exceed the WHO reference values for aircraft. A confirmed lower truncation at those floors resolves the END comparison. Any unidentified gap still receives U.

#### Road and railway zero codes

All four road and railway files declare `-96` as NoData. The files contain no pixels with that value. They contain zeros outside the range of positive modelled levels. Some zeros border levels above 60 dB. One explanation is that buildings or other unmodelled surfaces were masked. This hypothesis is **unverified** in the Defra documentation. Preserve the original codes and distinguish them from a documented valid acoustic zero.

For each source and indicator, give every zero-coded cell an **estimated level** before comparing it with the screening threshold. Keep the original code beside the estimate and flag the estimate. Neither rule depends on the scenario.

| Location of the zero-coded cell | Estimated level |
|---|---|
| Inside a building footprint (Ordnance Survey in Week 3) | The highest valid level in the building's *ring*: the grid cells whose centres lie outside the footprint and within 20 m of it. If the ring holds no valid level, apply the rule for other cells. |
| Anywhere else | The level of the nearest valid cell, measured between cell centres. Where several valid cells are equally near, use the highest. |

Compare the estimate with the screening threshold of the scenario. At or above the threshold gives E and below it gives B. Use U only where the supplied extent cuts the evidence: a zero cell lies closer to the raster boundary than to any valid level, or part of a building's ring lies beyond the extent and no valid ring level reaches the threshold.

The building rule follows the END exposure assessment (Annex VI), which counts residents [4 m above the ground at the most exposed façade](https://www.legislation.gov.uk/eudr/2002/49/pdfs/eudr_20020049_adopted_en.pdf). A masked building therefore takes the level of its loudest surroundings. The nearest-level rule fits both explanations for a zero. Far from a source, the nearest valid cell lies on the reporting floor of about 40 dB Lden or 35 dB Lnight, so the zero becomes B. Beside a loud source, a masked cell inherits the loud level and becomes E, however wide the masked strip.

For example, a house 1 km from the nearest railway has no valid rail level in its ring. Its nearest valid level is about 40 dB, so its rail state is B in both scenarios. A house beside a railway viaduct whose ring reaches 62 dB Lden takes 62 dB and is E under END. Estimates are not measurements. Report the share of E residents that rests on estimated levels with every result. The 20 m ring and the use of the maximum are project assumptions tested in Section 10.4.

**Check completed in Week 3.** For each source and indicator, report the shares of zero-coded cells estimated E and B in each scenario and the share left U, separately for building and other cells. Report the distribution of the estimated levels and the share of E residents resting on them. The results are in the [Week 3 report](GMT352_Week_3.md#method-review). The four-neighbour inspection below describes raster edges and serves a separate purpose.

#### Sensitive facilities

Assign each school, hospital or nursing home to one ward using its representative point. For each source and relevant indicator, use the maximum valid outdoor raster level within a **15 m radius** of that point. The point identifies the site. A single point sample can coincide with a masked cell. Keep the coverage status with the maximum. A known exceedance establishes E. If evidence is incomplete and no exceedance is established, retain U unless a supported bound resolves the comparison. Count each distinct facility once.

#### Pilot raster suitability assessment

**Pixel and area measurements only.** These statistics describe the supplied extracts. They do not measure resident exposure. All six rasters use EPSG:27700 and 10 × 10 m cells. The minimum, median and maximum below refer to positive cells and are in dB.

| Layer | Total pixels | Positive pixels | Minimum | Median | Maximum | Zero or NoData pixels |
|---|---:|---:|---:|---:|---:|---:|
| Road Lden | 1,814,770 | 1,754,118 | 40 | 52.83 | 85.18 | 60,652 zero |
| Road Lnight | 1,950,614 | 1,776,483 | 35 | 43.00 | 76.55 | 174,131 zero |
| Rail Lden | 1,814,770 | 735,109 | 40 | 45.36 | 84.11 | 1,079,661 zero |
| Rail Lnight | 1,950,614 | 531,936 | 35 | 39.80 | 75.12 | 1,418,678 zero |
| Aircraft Lden | 1,590,540 | 793,622 | 49 | 55.256 | 88.603 | 796,918 NoData |
| Aircraft Lnight | 1,590,540 | 489,847 | 44 | 49.109 | 76.417 | 1,100,693 NoData |

The aircraft NoData sentinel is approximately `-3.402823e38`. The inspection counted each positive cell sharing an edge with an in-raster zero or NoData cell once. It excluded diagonal contacts and the exterior of the image.

| Layer | Boundary inspected | Edge median (dB) | Edge range (dB) | Adjacent valid cells |
|---|---|---:|---:|---:|
| Road Lden | Zero | 41.57 | 40–63.94 | 11,050 |
| Road Lnight | Zero | 37.02 | 35–59.63 | 89,064 |
| Rail Lden | Zero | 41.25 | 40–68.72 | 118,881 |
| Rail Lnight | Zero | 36.30 | 35–61.25 | 98,140 |
| Aircraft Lden | NoData | 49.020 | 49–49.082 | 3,362 |
| Aircraft Lnight | NoData | 44.048 | 44–44.207 | 3,322 |

The narrow aircraft edge ranges support the approximate reporting floors. The wide ranges bordering road and railway zeros do not establish a single truncation edge. Their medians are descriptive statistics and cannot supply a universal cutoff for zero-coded cells.

**Administrative coverage.** The following comparison uses the ONS December 2022 ward geometries. Full extent coverage says nothing about the availability of levels inside the extent.

| Extract | Wards fully inside | Partial ward | Area beyond extent |
|---|---:|---|---:|
| Road and rail Lden | 21/22 | Hanworth Village | 0.01513 km² |
| Road and rail Lnight | 22/22 | None | 0 km² |
| Aircraft Lden and Lnight | 21/22 | Hanworth Village | 0.12416 km² |

The Heathrow extracts end at northing 170,605 m. Hounslow extends south to 170,317.097 m, a difference of approximately 287.9 m. Keep the missing part of Hanworth Village as U for the affected source. Once zero-coded cells receive estimates, END U arises only where an extract stops short of the borough, as here, or a gap has an unknown cause.

| Heathrow measure | Area in extract | Published airport-wide area in 2021 | Qualifying cells on western edge |
|---|---:|---:|---:|
| Lden at or above 55 dB | 41.0163 km² | 75.6 km² | 270 |
| Lnight at or above 50 dB | 19.5937 km² | 30.6 km² | 128 |

Both qualifying areas reach the western boundary. The extracts are clipped. These files alone cannot isolate any additional contribution from differences in modelling.

**Preliminary classification by area.** This conservative check covered 559,681 cell centres within the 22 wards. It treated all unresolved zero codes, unknown missing values and locations beyond each extract as U before combining sources. It predates the estimation rules for zero-coded cells. The bounds in the table count pixels, including each overlap once. Under WHO, every aircraft location is E, because valid levels start at 49 dB Lden and 44 dB Lnight, or U, because it is a truncated gap or lies beyond the extract. Combined B therefore cannot occur in the WHO rows.

| Scenario | Indicator | E | B | U | E + U | U share |
|---|---|---:|---:|---:|---:|---:|
| WHO | Lden | 504,538 | 0 | 55,143 | 559,681 | 9.85% |
| WHO | Lnight | 423,300 | 0 | 136,381 | 559,681 | 24.37% |
| END | Lden | 407,904 | 31,178 | 120,599 | 528,503 | 21.55% |
| END | Lnight | 259,141 | 22,433 | 278,107 | 537,248 | 49.69% |

**Conditional comparison under an unverified assumption.** An earlier diagnostic treated every road and railway zero as B and every internal Heathrow gap as lower-level truncation. Under that assumption the END unknown pixel shares were approximately 0.15% for Lden and 0.18% for Lnight. The WHO pixel shares did not change. This diagnostic is excluded from the official method. Only the estimation rules above apply to the operational calculation.

#### Time coverage and the Heathrow comparison

The primary reference year is **2021**. Record its difference from the 2022 boundaries and facility snapshot. COVID-19 disrupted transport activity in 2021, particularly aircraft movements. The scope section of the [Heathrow Noise Action Plan 2024–2028](https://static1.squarespace.com/static/63c557a5efd5340d43ea2d49/t/673e0172f9813e2c53353a74/1732116871648/Heathrow_NAP_2024-2028.pdf) describes 2021 as highly anomalous and identifies 2019 as the most representative period. Table 7.1 on page 38 reports the airport-wide figures below.

| Airport-wide published measure | 2016 | 2019 | 2021 |
|---|---:|---:|---:|
| 55 dB Lden contour area (km²) | 198.0 | 176.2 | 75.6 |
| Residents within the 55 dB Lden contour | 689,400 | 664,300 | 215,000 |
| 50 dB Lnight contour area (km²) | 74.0 | 72.2 | 30.6 |

Page 38 of the plan notes that population estimates from the ONS-based data used by Defra and the CACI data used by the Civil Aviation Authority can differ by about 0.5–1%. That difference is small relative to the decline in the population inside the contour between 2019 and 2021. The project attributes almost all of the decline to the smaller contour. The aggregate tables alone cannot provide an exact decomposition.

The published resident figures refer to the entire airport contour. They are separate from the Hounslow pixel diagnostics. Compatible 2019 spatial data remain **unverified**. Use the published tables for external comparison only. Do not reconstruct ward-level contours or populations from airport-wide totals.

#### Population validation

**Week 3:** not needed. Census 2021 residents replaced WorldPop as the input, so there is no separate estimate to validate. The planned method is kept for the record.

For each ward, compare the WorldPop estimate W with the Census 2021 usual-resident population P on compatible boundaries. For a positive reference population, the absolute relative error in percent is

$$
r=100\,\frac{|W-P|}{P}.
$$

Accept errors up to and including 10% within this experimental project tolerance. Flag larger errors for investigation. Where a compatible positive reference or a valid estimate is missing, record validation as unavailable. Agreement at ward level cannot establish the accuracy of the within-ward distribution. Section 6.4 describes the allocation assumption.

### 1.3. Exposure and intervention

Lden represents long-term day–evening–night exposure, including 5 dB and 10 dB penalties for the evening and night periods respectively. Lnight describes the night period separately. Lday and Levening remain distinct indicators. Each `AnalysisRun.scenario_code` selects WHO or END.

| Source | WHO reference value, Lden | WHO reference value, Lnight | END reporting threshold, Lden | END reporting threshold, Lnight |
|---|---:|---:|---:|---:|
| Road | 53 dB | 45 dB | 55 dB | 50 dB |
| Railway | 54 dB | 44 dB | 55 dB | 50 dB |
| Aircraft | 45 dB | 40 dB | 55 dB | 50 dB |

The [WHO compendium](https://cdn.who.int/media/docs/default-source/who-compendium-on-health-and-environment/who_compendium_noise_01042022.pdf) provides the health references. Report WHO results as intervals. Use END for the project's official ranking. Both scenarios can contain U.

Combine the source states for one location, indicator and scenario. Any E gives E. Three B states give B. All remaining combinations give U. The lower population bound counts residents in E. The upper bound also includes U. One known exposure can resolve the combined state while uncertainty persists about a second source or the greatest exceedance. This distinction matters for C1 and C6.

Every END ward with the evidence required by BR-24 receives a score. Its unknown shares for Lden and Lnight appear beside the score, and a share above 5% for either indicator adds a lower-confidence label. Staff can examine exposure intervals before a configuration is approved.

Validated data updates trigger new assessments for affected wards. Planners compare interventions on demand using the population receiving any reduction, the population receiving at least 3 dB, transitions below every screening threshold and the population-weighted reduction in person-dB. Keep definite and possible threshold transitions separate.

The system supports cost-effectiveness comparisons. Reliable municipality-specific budgets are unavailable, so it excludes budget allocation, portfolio optimisation, procurement, construction and financial feasibility decisions. The municipal workflow ends with a recorded decision and publication of its approved public summary.

### 1.4. Participation, ethics and legal context

Residents can view aggregate maps without signing in. A simulated external identity provider verifies a complainant before submission. A private tracking code lets the resident check the case without a permanent local account. An officer can group related complaints and review them together. Only validated changes to the evidence can affect the exposure assessment.

The [Week 1 safeguards](#legal-and-ethical-considerations) apply throughout this process. The planner can propose an alternative weighting scheme with reasons. An independent municipal decision-maker must approve it before it can affect official results. The pilot uses synthetic case records and simulated decisions.

## 2. Actors and Stakeholders

### 2.1. Actors and permissions

The design has five human roles and one supporting external service. Public functions are available to everyone. Restricted functions require the corresponding role.

| Actor | Permitted actions | Limits |
|---|---|---|
| GIS Analyst | Import and validate layers, manage versions, run or repeat spatial analysis, generate maps and export permitted results. | Cannot approve proposals or change official weights. |
| Environmental Health Officer | Inspect exposure and facility results, review complaints, confirm or split groups, authorise field investigations and record findings. | May request a data correction. A validated import by the GIS analyst changes the baseline. |
| Municipal Planner | Inspect rankings, test configurations, propose weight changes, compare interventions, submit proposals and revise them. | Cannot make a configuration official or approve a proposal. |
| Municipal Decision-Maker | Inspect supporting evidence, approve or reject weight requests, approve, reject or return interventions for revision, and release public reasons. | Cannot approve their own request or proposal, even if they hold multiple roles. |
| Citizen | View public maps, statistics and published decisions, submit verified complaints and use a private tracking code. | May view only the limited status and outcome associated with a valid code. |
| External Identity Provider | Return a verification result and an event-scoped identifier for duplicate control. | Has no access to complaint details, rankings or municipal decisions. |

The staff identity service supplies stable role and account identifiers. Local staff account management is outside the database. Authorised staff can filter and export only the information they may view. The officer manages the field investigation within the system. The officer can reference external field records. An additional inspector account is unnecessary.

### 2.2. Stakeholders and competing interests

| Stakeholder | Interest or risk |
|---|---|
| Local residents | Less exposure, understandable results and a way to follow complaints. |
| Municipal authorities | Defensible priorities, transparent costs and an auditable record of decisions. |
| Public health authorities | Exposure estimates with coverage, data dates and uncertainty. |
| Educational institutions | Daytime conditions around teaching sites. |
| Healthcare institutions | Night-time conditions around hospitals and care facilities. |
| Transportation authorities | Effects of traffic interventions on mobility and nearby communities. |
| Airport and railway operators | Evidence about exposure associated with their networks. |
| Environmental protection agencies | A clear distinction between screening thresholds and enforceable requirements. |
| Researchers and academic institutions | Reproducible aggregate results and documented assumptions. |
| Vulnerable population groups | Visibility of affected schools, care settings and smaller communities. |

A measure that benefits many residents may leave a small, severely exposed area untreated. The planner therefore compares counts, shares, coverage and exceptional exposure flags. The decision-maker records the trade-off. Public summaries explain the choice while withholding private case details.

## 3. Functional Requirements

Each identifier refers to one system capability. Sections 6–9 show how the data and interactions support these capabilities. Section 5 gives the rules that apply to every configuration. Section 10 distinguishes proposed test parameters from values approved for use.

### 3.1. Spatial data management

| ID | The system shall |
|---|---|
| FR-01 | allow GIS analysts to import and version noise maps, population grids, sensitive facilities and administrative boundaries. |
| FR-02 | accept raster and vector inputs, retain the source raster reference and derive noise polygons with explicit interval bounds. |
| FR-03 | transform layers into a compatible projected coordinate system before calculating areas or distances. |
| FR-04 | record the provider, acquisition date, reference year, version, licence, coverage, resolution where applicable and data origin for each release. |
| FR-05 | flag missing, invalid, outdated or incompatible data before analysis and identify synthetic records in all outputs. |

### 3.2. Noise exposure analysis

| ID | The system shall |
|---|---|
| FR-06 | analyse road, rail and aircraft noise independently before combining affected areas. |
| FR-07 | support Lday, Levening, Lnight and Lden as separate indicators. |
| FR-08 | flag levels at or above the applicable screening threshold and disclose when no matching threshold exists. |
| FR-09 | allocate population across the complete ward using original cell areas and non-overlapping spatial units classified by source, scenario and indicator. |
| FR-10 | report the total, E, B and U populations, exposure bounds in people and percentages, population coverage and unknown share for each ward, scenario and indicator. |
| FR-11 | calculate both bounds for residents exposed to two or more sources and count each location once in the combined totals. |
| FR-12 | keep residential and available workday estimates separate and label any use of residential data as a daytime proxy. |
| FR-13 | apply the effective cutoff and the zero estimation rules in Section 1.2, retaining the evidence for U, confirmed truncation, estimated levels and below-threshold classifications. |

### 3.3. Sensitive facilities

| ID | The system shall |
|---|---|
| FR-14 | identify schools, hospitals, nursing homes and other configured sites, retain one representative point per facility and construct its 15 m search radius for sampling. |
| FR-15 | retrieve the maximum valid outdoor level within 15 m of the representative point by source and indicator, with the corresponding interval or uncertainty when coverage is incomplete. |
| FR-16 | use daytime results for schools and night-time results for hospitals and nursing homes, with other periods available when relevant. |
| FR-17 | rank comparable sites by source and indicator and display a classification only for a matching screening threshold. |

### 3.4. Citizen complaints

| ID | The system shall |
|---|---|
| FR-18 | accept a location-based complaint about a transport noise event. |
| FR-19 | require successful external verification before accepting a complaint and check for repeat submissions of the same event. |
| FR-20 | record the event location, occurrence time, duration, perceived source, description and submission time. |
| FR-21 | store a verification result and an event-scoped duplicate check without retaining a citizen's name or national identity number. |
| FR-22 | suggest groups of related reports, compare them with available maps and flag concentrations or discrepancies for officer review. |
| FR-23 | allow an officer to confirm or split groups, authorise a shared investigation, record findings once and update linked cases. |

### 3.5. Priority assessment

| ID | The system shall |
|---|---|
| FR-24 | rank residential END assessments under an approved configuration and report both combined population-weighted unknown shares and any lower-confidence label with each score. |
| FR-25 | expose the agreed inputs for noise severity, exposed population, exposure ratio, night exposure, sensitive sites and multiple-source exposure. |
| FR-26 | retain raw and normalised inputs, frozen scaling references, approved fixed weights and criterion contributions. Store alternative weights and results separately for sensitivity analysis. |
| FR-27 | let planners save alternative configurations with a reason, without changing the approved version. |
| FR-28 | store a priority score and class only when the required evidence and an applicable configuration are available. |
| FR-29 | show the official order, criterion contributions and alternative orderings by exposed count or share, including night exposure. |
| FR-30 | flag exceptional exposure independently of population size and of whether the ward has a score, when valid evidence supports the flag. |
| FR-31 | compare configurations on the same assessment run and distinguish exploratory results from official results. |

### 3.6. Mitigation scenarios

| ID | The system shall |
|---|---|
| FR-32 | let planners select an intervention area within a ward and create hypothetical alternatives. |
| FR-33 | support noise barriers, speed restrictions, low-noise surfaces and traffic management as intervention types. |
| FR-34 | record the affected source, indicator, intervention area, assumed reduction, estimated cost and currency. |
| FR-35 | recompute exposure using the original noise values where a class interval alone cannot resolve the result. |
| FR-36 | calculate the population experiencing any reduction, the population experiencing at least 3 dB, definite and possible transitions below all screening thresholds, and the reduction in person-dB. |
| FR-37 | compare baseline and remaining exposure intervals, the four benefit measures, costs and cost per definite beneficiary for comparable alternatives. |

### 3.7. Reporting, decisions and authorisation

| ID | The system shall |
|---|---|
| FR-38 | generate thematic maps of noise bands, population exposure, facility exposure and intervention priorities. |
| FR-39 | let authorised users filter results by ward, source, indicator, period, coverage and exposure level. |
| FR-40 | let planners submit an intervention and resubmit a revised version linked to its predecessor. |
| FR-41 | let an independent decision-maker approve, reject or return a submitted intervention for revision. |
| FR-42 | record the reviewer, target, action, time, internal justification and publication status for each decision. |
| FR-43 | provide public ward summaries with dates, coverage, definitions, assumptions and uncertainty. |
| FR-44 | export permitted maps, tables and summaries with provenance and disclosure controls. |
| FR-45 | issue a private tracking code at submission and return the corresponding status and public-safe outcome after verification of the code. |
| FR-46 | display released approvals and rejections with the intervention, cost, expected benefit and public justification. |
| FR-47 | allow a planner to compare alternative weights and submit a documented change request for a specific configuration version. |
| FR-48 | require an independent municipal decision-maker to approve or reject the request before any change to official rankings. |

## 4. Non-functional Requirements

The following are design targets and acceptance conditions. Their inclusion does not imply that the database or interface has already passed a benchmark.

### 4.1. Performance and efficiency

For the initial benchmark, use one active user, a local PostgreSQL/PostGIS instance, a warm cache and the same versioned pilot dataset for all repetitions. Record hardware, software versions, row counts and spatial extent. Run each test 20 times after a warm-up, sort the durations and use the 19th observation as the nearest-rank 95th percentile.

| ID | Acceptance condition |
|---|---|
| NFR-01 | A saved ward summary and its existing map layer display within 3 seconds at the 95th percentile, measured from selection to display. |
| NFR-02 | A standard spatial query listing facilities in a selected ward finishes within 5 seconds at the 95th percentile, measured at the database. |
| NFR-03 | A background recomputation leaves the last completed results readable with an update or outdated label. |
| NFR-04 | Spatial input layers have spatial indexes. Opening a saved result does not repeat the exposure overlay. |

### 4.2. Accuracy and reliability

| ID | Acceptance condition |
|---|---|
| NFR-05 | Spatial imports preserve the declared reference system, valid geometries and documented area tolerances after transformation. |
| NFR-06 | Users can distinguish measured, modelled, estimated and synthetic inputs throughout the analysis. |
| NFR-07 | For every complete population allocation, E, B and U sum to the ward total. The exposure and multiple-source bounds must satisfy BR-11. The overlap example in Section 6.4 returns 850 confirmed exposed residents. |
| NFR-08 | Valid low levels, zero background codes, estimated levels, confirmed truncation and missing coverage remain distinguishable. Preserve unresolved source evidence even when another source establishes combined E. |
| NFR-09 | A run combining different reference years displays the years and a mismatch warning. |
| NFR-10 | Every population result identifies the allocation assumption, source versions, denominator and coverage limitations. |

### 4.3. Security

| ID | Acceptance condition |
|---|---|
| NFR-11 | Role checks enforce the permissions in Section 2 for all restricted operations. |
| NFR-12 | Restricted staff actions require authentication. Complaint submission requires verification and private tracking requires a valid code. |
| NFR-13 | Connections carrying restricted data use encrypted transport. |
| NFR-14 | Audit records identify the actor, time, target, action and version for data changes, reviews and configuration changes. |
| NFR-15 | An unauthorised update, deletion or self-approval is rejected without changing the official record. |

### 4.4. Privacy and data protection

| ID | Acceptance condition |
|---|---|
| NFR-16 | Complaint records exclude direct identifiers, raw identity credentials and clear-text tracking codes. |
| NFR-17 | A private status response reveals neither the reporter's identity nor the records of other group members. |
| NFR-18 | Public maps, reports and exports use aggregates and suppress or combine groups that could identify individuals. |
| NFR-19 | The system does not collect individual trajectories, medical records or household identities. |
| NFR-20 | A documented schedule controls retention, restricted access, disposal and anonymisation, including records attached to shared investigations. |

### 4.5. Scalability and adaptability

| ID | Acceptance condition |
|---|---|
| NFR-21 | A second study area can use the same relational structure with its own boundary and source versions. |
| NFR-22 | An incremental import identifies affected areas and reuses valid results elsewhere unless a shared comparison or reference changes. |
| NFR-23 | Additional source and facility categories can be registered through configuration. |
| NFR-24 | Jurisdiction, boundary versions and applicable screening thresholds are selectable without changing the core schema. |

### 4.6. Usability and accessibility

| ID | Acceptance condition |
|---|---|
| NFR-25 | A resident can select a ward, read its results and check a complaint without specialist GIS software. |
| NFR-26 | Each map identifies its extent, legend, units, indicator, assessment date and data sources. |
| NFR-27 | Labels, patterns or symbols distinguish priority and coverage classes independently of colour. |
| NFR-28 | A user can distinguish low exposure, missing data, insufficient coverage, provisional results and outdated results. |

### 4.7. Interoperability and maintainability

| ID | Acceptance condition |
|---|---|
| NFR-29 | The import and export workflow supports GeoPackage and GeoJSON for geometry, GeoTIFF for rasters and CSV for tabular results. |
| NFR-30 | PostgreSQL/PostGIS holds the relational and spatial records. QGIS can load authorised layers and result views. |
| NFR-31 | A replacement dataset receives a new version while previous analyses retain their original references. |
| NFR-32 | A permitted change to a threshold or weight configuration requires no source-code edit. |
| NFR-33 | A saved result identifies the data, thresholds, processing version, comparison area and configuration required to reproduce it. |

### 4.8. Transparency, fairness and accountability

| ID | Acceptance condition |
|---|---|
| NFR-34 | A planner can inspect criterion inputs, configured weights, contributions and the reason a ward lacks a score. |
| NFR-35 | The default configuration retains its references, rationale, author and any expert input as an immutable version. Identify any unvalidated assumptions before approval. |
| NFR-36 | A weight change requires a reason and approval by an authorised person other than the proposer. |
| NFR-37 | Submitted, approved, rejected and superseded configurations remain traceable to their authors, dates and decisions. |
| NFR-38 | Alternative rankings display the same run and comparison population as the baseline. |
| NFR-39 | Changing complaint counts alone leaves official priority scores unchanged. |
| NFR-40 | A supported extreme exposure flag remains visible for a small community even if the ward has no definitive score. |
| NFR-41 | Each intervention decision identifies the responsible official and explains any departure from the recommended order. |

## 5. Business Rules

### 5.1. Noise and thresholds

| ID | Rule |
|---|---|
| BR-01 | Evaluate each transport source separately before combining spatial footprints. |
| BR-02 | Match each screening threshold to its source, indicator, jurisdiction, authority, purpose and effective version. |
| BR-03 | Keep Lday, Levening, Lnight and Lden separate. Report the available level and identify the absence of an applicable screening threshold whenever a comparison is unavailable. |
| BR-04 | Never add decibel values arithmetically across sources. Combine the affected areas for population accounting. |
| BR-05 | Assign E at or above the screening threshold and B below it for valid levels. For confirmed lower truncation, assign B if the effective cutoff is at or below that threshold and U otherwise. Use U outside model or extract coverage and for unknown missing-data causes. Give road and railway zeros the estimated levels in Section 1.2: the highest valid level within 20 m for a building, otherwise the nearest valid level. Compare the estimate with the threshold, flag it as estimated and use U only where the supplied extent cuts the evidence. |
| BR-06 | All mapped exposure refers to the outdoor environment. No estimate describes an individual's measured dose or indoor exposure. |
| BR-07 | Distinguish WHO reference values, END reporting thresholds and legally enforceable limits. Equality counts as E for both pilot scenarios. |

### 5.2. Population accounting

| ID | Rule |
|---|---|
| BR-08 | Partition the entire ward by original population cell and source-specific classification. Retain incomplete locations. Any E gives combined E, all B gives B and every other combination gives U. |
| BR-09 | Assume a uniform distribution of people within each original cell. **Week 3:** uniform over the residential building cells of each output area, see the [Week 3 report](GMT352_Week_3.md#changes-from-the-weeks-12-specification). |
| BR-10 | Use the original cell area as the allocation denominator, including when a cell crosses a ward boundary. |
| BR-11 | Require `E + B + U = total_population`, `exposed_min_pop = E`, `exposed_max_pop = E + U` and `0 ≤ exposed_min_pop ≤ exposed_max_pop ≤ total_population`. For combined rows also require `0 ≤ multi_min_pop ≤ multi_max_pop ≤ exposed_max_pop` and `multi_min_pop ≤ exposed_min_pop`. |
| BR-12 | Count each location once in the combined exposure footprint. Calculate the footprint with at least two distinct sources separately. |
| BR-13 | Never add residential and daytime counts, or exposure totals from different indicators. |
| BR-14 | Divide both exposure bounds, the classified population (E + B) and the unknown population (U) separately by the total ward population. A zero or unknown denominator yields an unavailable ratio. |

### 5.3. Priority assessment and configuration control

| ID | Rule |
|---|---|
| BR-15 | Identify the END run, approved fixed weights and frozen normalisation references for every official comparison. WHO results remain health-reference intervals. |
| BR-16 | Compare wards using consistent criteria, population definitions, indicators and processing versions. Store normalised criterion values in the range [0, 1]. |
| BR-17 | Each active weight must be in [0, 1]. The weights must sum to 1 before submission for review. |
| BR-18 | Preserve the documented default and its evidence references independently of local alternatives. |
| BR-19 | A planner may submit an alternative. Only an authorised municipal decision-maker may approve it for official use. |
| BR-20 | Every submission records the proposer, time, proposed version, parent version and reason. |
| BR-21 | Preserve earlier configurations and decisions so that a historical result can be reproduced. |
| BR-22 | A ward with the required evidence receives a score from 0 to 100 and a class under the selected configuration. A missing score cannot be replaced by zero. |
| BR-23 | Evaluate the exceptional exposure flag independently of population size and of whether a score exists. Unknown evidence leaves the flag unknown. |
| BR-24 | Score every END ward with a positive known resident total, all required criteria and an approved END scoring configuration. Use E, including estimated levels, for the score. Report the upper bounds and the population-weighted U shares for Lden and Lnight beside the score. Label a ward whose U share exceeds 5% for either indicator as lower confidence. The label never removes a ward from the ranking. Preserve a null score and the reason when a criterion or the configuration is unavailable. |
| BR-25 | Complaint counts and group sizes cannot enter the official priority calculation. |

### 5.4. Complaints and investigation

| ID | Rule |
|---|---|
| BR-26 | Complete external verification before creating a complaint. A failed verification creates no case. |
| BR-27 | Require location, occurrence time, positive duration and perceived source. Record submission time separately. |
| BR-28 | Reject a duplicate submission for the same verified person and event before creating a second case. Distinct residents may report the same event. |
| BR-29 | Verification confirms the submission's origin. An officer assesses the reported conditions. |
| BR-30 | Compare reports with compatible source, time and coverage information. An annual map alone cannot confirm or disprove a short event. |
| BR-31 | High complaint density triggers *Field Investigation Recommended*, even where maps agree. A credible discrepancy also prompts officer review. Record missing or conflicting evidence separately. Only officer authorisation makes fieldwork required. |
| BR-32 | Only an environmental health officer may authorise a field investigation, record findings or close a case. |
| BR-33 | An officer may request a correction on the basis of validated evidence. A GIS analyst must validate and version the replacement layer before use. |
| BR-34 | A validated update initiates a new run for affected wards. A complaint or an investigation result alone cannot change the baseline. |

### 5.5. Data quality and updates

| ID | Rule |
|---|---|
| BR-35 | Each source release must have a stable dataset key and the metadata listed in FR-04. Each original raster must remain retrievable by version. |
| BR-36 | Verify coordinate reference systems and use a suitable common projected system for area and distance calculations. |
| BR-37 | Quarantine invalid geometries and incomplete mandatory records. Check polygons for overlaps within the same source, indicator and release. |
| BR-38 | Record reference years, boundary changes and exceptional conditions. Disclose the COVID-19 disruption to 2021 transport, especially at Heathrow. Use published 2019 tables as a representative external comparison while compatible spatial data remain unverified. |
| BR-39 | Create a new version on replacement. Never overwrite a baseline referenced by a saved assessment. |
| BR-40 | Separate synthetic test runs from operational runs. Derived outputs inherit the test flag when any input is synthetic. |
| BR-41 | Mark dependent results as outdated after relevant input changes. Replace the current view only after the new run passes validation. |

### 5.6. Mitigation and decisions

| ID | Rule |
|---|---|
| BR-42 | A proposal targets a defined intervention geometry, source and indicator within the ward of its baseline priority assessment. Split cross-ward interventions into linked ward proposals under one project reference. |
| BR-43 | Specify the intervention type, baseline, cost, currency, assumed reduction and supporting assumptions. |
| BR-44 | Estimated cost and assumed reduction must be non-negative. |
| BR-45 | Preserve baseline values. Apply a hypothetical reduction only inside the intervention area and only to the selected source. |
| BR-46 | Report any reduction, a reduction of at least 3 dB, transitions below all screening thresholds and person-dB reduction. For combined states, E → B is definite, E → U and U → B are possible, E → E and B → B have no new crossing and U → U remains unresolved. Count each resident once within each measure. |
| BR-47 | Compare alternatives on the same baseline, scenario, indicator, population and currency. Divide cost only by a supported positive definite beneficiary count. Otherwise report the cost ratio as unavailable. Show possible benefits separately. |
| BR-48 | A proposal submitter cannot approve their own submission. |
| BR-49 | Every approval, rejection and revision request requires a named staff identifier, timestamp and internal reason. |
| BR-50 | Preserve each submitted version and its decisions. A revision receives a new proposal ID and references the earlier version. |
| BR-51 | Only an authorised decision-maker may issue a final decision. A revision request returns the proposal to the planner. |
| BR-52 | The system compares costs and benefits without allocating a municipal budget or guaranteeing financial feasibility. |

### 5.7. Privacy and ethics

| ID | Rule |
|---|---|
| BR-53 | Minimise personal information. Separate duplicate detection from private status tracking. |
| BR-54 | Do not publish precise complaint locations, identifying descriptions, internal notes or tracking credentials. |
| BR-55 | Publish only disclosure-checked aggregates and expressly released public reasons. Suppress small groups where a person could be identified. |
| BR-56 | Exclude personal health records, household identities and individual movement histories. |
| BR-57 | Show relevant sensitive sites and flags for highly exposed communities alongside the ward ranking. |
| BR-58 | A priority score provides advice. It cannot authorise an intervention. |
| BR-59 | A departure from the recommended order requires a recorded explanation. |
| BR-60 | Maintain an audit trail of consequential edits, overrides, submissions and decisions, subject to the retention policy. |

### 5.8. Approval and hybrid processing

| ID | Rule |
|---|---|
| BR-61 | An alternative configuration is inactive until the independent review approves it. |
| BR-62 | The configuration proposer and reviewer must have different staff identifiers. |
| BR-63 | A rejection preserves the submitted version and decision while leaving the active configuration unchanged. |
| BR-64 | Validated changes to noise, population, facilities, boundaries, screening thresholds or missing-data interpretation trigger new affected assessments, uncertainty checks and dependent END ranking updates. Keep the earlier runs available. |
| BR-65 | An independently approved change to fixed weights alone reuses valid END exposure results and the frozen scaling references. Recalculate the comparison set. Exploratory weights never replace official weights automatically. |
| BR-66 | Run exploratory configurations and mitigation scenarios on demand. They cannot replace official results. |
| BR-67 | A changed dependency marks a saved scenario or proposal as outdated. Re-evaluate it before a new decision. Preserve past decisions and their original evidence. |

### 5.9. Shared investigations and closure

| ID | Rule |
|---|---|
| BR-68 | A single complaint does not automatically start a field visit. The officer may authorise one after review. |
| BR-69 | Suggest groups using configurable spatial proximity, occurrence time and source similarity. Grouping is distinct from duplicate rejection. |
| BR-70 | Several complaints may share one investigation. Store the investigation findings once, with a separate outcome and private tracking reference for each complaint. |
| BR-71 | The officer must confirm or split a proposed group before launching a shared investigation. |
| BR-72 | Closed and rejected complaints cannot be reopened. Retain or anonymise records according to the applicable schedule and dispose of identifying details when retention ends. |
| BR-73 | A later, distinct event may generate a new complaint and tracking code. |
| BR-74 | Closing a complaint requires a documented outcome. Rejection requires a reason. Closure does not imply that an intervention has been implemented. |

## 6. Entity–Relationship Diagram

### 6.1. Logical model

The 12 entities connect spatial evidence, runs, exposure intervals, approved scoring configurations and decisions. Each ward assessment belongs to one run. Separate result rows preserve the source, indicator and scenario. Planners can reuse the exposure evidence when the municipality approves new fixed weights.

The diagram shows selected fields. Solid links are foreign keys. Dashed links are spatial matches. A circle permits zero, a bar denotes one and a crow's foot denotes many. Section 6.2 specifies composite keys, the decision target constraint and fields shared across tables.

```mermaid
erDiagram
    AnalysisZone ||--o{ ExposureAssessment : has
    AnalysisRun ||--o{ ExposureAssessment : produces
    ExposureAssessment ||--o{ ExposureResult : contains
    ExposureAssessment ||--o{ PriorityAssessment : supports
    AnalysisRun o|--o{ ConfigVersion : calibrates
    ConfigVersion o|--o{ ConfigVersion : precedes
    ConfigVersion o|--o{ PriorityAssessment : governs
    AnalysisZone ||--o{ SensitiveFacility : contains
    AnalysisZone ||--o{ CitizenComplaint : receives
    PopulationGrid }o..o{ AnalysisZone : overlaps
    NoisePolygon }o..o{ AnalysisZone : overlaps
    NoisePolygon }o..o{ SensitiveFacility : "within radius"
    CitizenComplaint o|--o{ CitizenComplaint : groups
    PriorityAssessment ||--o{ MitigationProposal : informs
    MitigationProposal o|--o{ MitigationProposal : precedes
    MitigationProposal o|--o| Decision : receives
    ConfigVersion o|--o| Decision : receives

    AnalysisZone {
        bigint zone_id PK
        text ward_code
        smallint boundary_year
        MultiPolygon geom
    }
    PopulationGrid {
        bigint grid_id PK
        numeric population
        text population_type
        MultiPolygon geom
    }
    NoisePolygon {
        bigint polygon_id PK
        text source_type
        text indicator
        numeric db_lower
        numeric db_upper
        MultiPolygon geom
    }
    SensitiveFacility {
        bigint facility_id PK
        bigint zone_id FK
        text facility_type
        Point geom
    }
    CitizenComplaint {
        bigint complaint_id PK
        bigint zone_id FK
        bigint investigation_group_id FK
        text status
        Point geom
    }
    AnalysisRun {
        uuid run_id PK
        text scenario_code
        smallint reference_year
        jsonb input_versions
    }
    ConfigVersion {
        bigint config_version PK
        bigint parent_version FK
        uuid baseline_run_id FK
        text baseline_scenario_code FK
        jsonb fixed_weights
        jsonb scaling_references
    }
    ExposureAssessment {
        bigint assessment_id PK
        bigint zone_id FK
        uuid run_id FK
        text scenario_code FK
        numeric total_population
    }
    ExposureResult {
        bigint assessment_id PK, FK
        text source_type PK
        text indicator PK
        text scenario_code PK, FK
        numeric exposed_min_pop
        numeric unknown_pop
        numeric exposed_max_pop
        numeric below_pop
        numeric multi_min_pop
        numeric multi_max_pop
    }
    PriorityAssessment {
        bigint priority_id PK
        bigint assessment_id FK
        bigint config_version FK
        numeric score
        text exclusion_reason
    }
    MitigationProposal {
        bigint proposal_id PK
        bigint priority_id FK
        bigint parent_proposal_id FK
        numeric reduction_db
        numeric estimated_cost
        text status
    }
    Decision {
        bigint decision_id PK
        bigint proposal_id FK
        bigint config_version FK
        text decision_type
        boolean is_published
    }
```

A lead complaint can group several cases. A revised proposal or configuration can refer to an earlier version. Each decision targets exactly one proposal version or configuration version. The two optional diagram links are subject to the exclusive constraint below.

### 6.2. Data dictionary and integrity constraints

PK denotes a primary key, FK a foreign key and UK a unique key. Identifiers use `bigint` unless stated otherwise. `AnalysisRun.run_id` and its references use `uuid`. `ExposureResult` has a composite PK. Use `timestamptz` for event and review times, `numeric` for estimates, levels and costs, and PostGIS geometry types in the declared SRID. Round only for display.

All 12 tables carry `is_synthetic boolean NOT NULL`. The four base layers (AnalysisZone, PopulationGrid, NoisePolygon and SensitiveFacility) also carry `dataset_key`, `provider`, `dataset_version`, `reference_year` and `licence`. Each key resolves to the immutable external catalogue entry described in Section 1.2.

| Entity | Fields and constraints |
|---|---|
| **AnalysisZone** | `zone_id`, `ward_code`, `ward_name`, `borough_name`, `boundary_year`, `geom`. Prefix the ward code with its jurisdiction when necessary. The ward code and boundary year are unique together. Use one boundary version per run. Exclude overlapping ward interiors within that version. |
| **PopulationGrid** | `grid_id`, `cell_code`, `population`, `population_type`, `resolution_m`, `geom`. Keep the original cell footprint and count. For grids in angular units, record the native resolution and unit in the catalogue and leave `resolution_m` null unless a metric resolution is documented. Residential and workday layers are distinct. |
| **NoisePolygon** | `polygon_id`, `source_type`, `indicator`, `db_lower`, `db_upper`, `resolution_m`, `geom`. Each interval includes its lower bound and excludes its upper bound. An open upper bound is allowed for the highest class. Together, `dataset_key` and `indicator` identify the original raster and band. |
| **SensitiveFacility** | `facility_id`, `zone_id`, `facility_name`, `facility_type`, `operating_period`, `geom`. Use one representative point for each distinct site. Merge duplicate point and building entries for the same facility. If two wards cover a boundary point, assign the smallest ward code and record the tie. Use the maximum valid outdoor level within 15 m for each source and indicator, retaining any unresolved coverage. The search radius does not alter the ward assignment. |
| **CitizenComplaint** | `complaint_id`, `zone_id`, `source_type`, `occurred_at`, `submitted_at`, `duration_min`, `description`, `verified`, `event_token_hash`, `tracking_code_hash`, `status`, `reviewed_by`, `investigation_group_id`, `review_details`, `investigation`, `resolution_type`, `outcome_summary`, `closed_at`, `geom`. Both hashes have independent uniqueness constraints while retained. |
| **AnalysisRun** | `run_id` (UUID PK), `scenario_code`, `reference_year`, `study_area`, `boundary_year`, `population_type`, `thresholds`, `input_versions`, `processing_version`, `created_at`. Restrict the mandatory scenario to `WHO` or `END`. Enforce `UNIQUE (run_id, scenario_code)`. Retain the source versions and interpretation of background cells. |
| **ConfigVersion** | `config_version` (PK), `parent_version` (optional self-FK), `baseline_run_id`, `baseline_scenario_code` (composite FK to AnalysisRun), `fixed_weights`, `scaling_references`, `classification_settings`, `scope`, `evidence`, `changed_by`, `change_reason`, `submitted_at`. A draft may leave both baseline fields null. A populated pair must identify an END run. Approval requires the pair and frozen scaling references. |
| **ExposureAssessment** | `assessment_id` (PK), `zone_id` (FK), `run_id`, `scenario_code`, `total_population`, `affected_facilities`, `severity_details`, `facility_details`, `coverage_status`, `assessed_at`. Require one row per `(zone_id, run_id)`. Both run fields are mandatory. Enforce `UNIQUE (assessment_id, scenario_code)`. A missing facility count remains null. |
| **ExposureResult** | `assessment_id`, `source_type`, `indicator`, `scenario_code`, `exposed_min_pop`, `unknown_pop`, `exposed_max_pop`, `below_pop`, `multi_min_pop`, `multi_max_pop`. The first four fields form the PK. Restrict `source_type` to `ROAD`, `RAIL`, `AIRCRAFT` or `ALL`. Multiple-source fields are null on individual-source rows and hold both bounds for a complete `ALL` row. Apply BR-11 for the parent population. |
| **PriorityAssessment** | `priority_id` (PK), `assessment_id` (FK), `config_version` (FK), `criterion_values`, `weights`, `contributions`, `result_mode`, `score`, `priority_level`, `lower_confidence`, `extreme_flag`, `exclusion_reason`, `calculated_at`. Keep one result per assessment, configuration and mode. Identify the sensitivity setting in its mode. Exclusion requires a null score and a reason. Only excluded rows can lack a configuration. A partial unique index on assessment and mode covers those rows. |
| **MitigationProposal** | `proposal_id` (PK), `priority_id` (FK), `project_ref`, `parent_proposal_id` (self-FK), `version_number`, `source_type`, `indicator`, `intervention_type`, `estimated_cost`, `currency`, `reduction_db`, `reduced_pop`, `reduced_3db_pop`, `definite_benefit_pop`, `possible_benefit_pop`, `person_db_reduction`, `remaining_exposed_min_pop`, `remaining_exposed_max_pop`, `scenario_details`, `submitted_by`, `submitted_at`, `status`, `is_outdated`, `geom`. Retain the original baseline and project reference. Prevent cycles, self-references and changes of ward across revisions. |
| **Decision** | `decision_id` (PK), `proposal_id` (nullable FK), `config_version` (nullable FK), `decision_maker_id`, `decision_type`, `justification`, `public_justification`, `is_published`, `decided_at`. The review has exactly one target. Public release requires a final intervention decision and a disclosure-checked reason. |

**Scenario integrity.** The PostgreSQL fragments below assume the columns in the dictionary have been declared. Require both components of the scenario foreign keys in ExposureAssessment and ExposureResult to be non-null. Each result inherits its assessment scenario, and each assessment inherits its run scenario.

For ConfigVersion, `MATCH FULL` allows both baseline fields to be null while a draft awaits calibration. It rejects a partially specified pair. The check limits a supplied scenario to `END`, and the composite foreign key verifies that the referenced run actually uses END. The approval workflow in Section 6.3 checks that the baseline and scaling references are present.

```sql
ALTER TABLE AnalysisRun
    ADD CHECK (scenario_code IN ('WHO', 'END')),
    ADD UNIQUE (run_id, scenario_code);

ALTER TABLE ConfigVersion
    ADD CHECK (baseline_scenario_code IS NULL OR baseline_scenario_code = 'END'),
    ADD FOREIGN KEY (baseline_run_id, baseline_scenario_code)
        REFERENCES AnalysisRun (run_id, scenario_code) MATCH FULL;

ALTER TABLE ExposureAssessment
    ADD UNIQUE (zone_id, run_id),
    ADD UNIQUE (assessment_id, scenario_code),
    ADD FOREIGN KEY (run_id, scenario_code)
        REFERENCES AnalysisRun (run_id, scenario_code);

ALTER TABLE ExposureResult
    ADD PRIMARY KEY (assessment_id, source_type, indicator, scenario_code),
    ADD FOREIGN KEY (assessment_id, scenario_code)
        REFERENCES ExposureAssessment (assessment_id, scenario_code),
    ADD CHECK (source_type IN ('ROAD', 'RAIL', 'AIRCRAFT', 'ALL')),
    ADD CHECK (source_type = 'ALL' OR
               (multi_min_pop IS NULL AND multi_max_pop IS NULL));
```

**Decision integrity.** Each target is optional individually. The exclusive check requires exactly one. PostgreSQL's default unique constraints allow repeated nulls and prevent a second decision on a non-null target.

```sql
ALTER TABLE Decision
    ADD FOREIGN KEY (proposal_id)
        REFERENCES MitigationProposal (proposal_id),
    ADD FOREIGN KEY (config_version)
        REFERENCES ConfigVersion (config_version),
    ADD UNIQUE (proposal_id),
    ADD UNIQUE (config_version),
    ADD CHECK ((proposal_id IS NULL) <> (config_version IS NULL));
```

### 6.3. Shared records, versions and permissions

**Sources and runs.** Original rasters, their metadata and release keys remain in the external versioned catalogue. The 12 relational tables store the run, thresholds, source versions, exposure rows, configurations and decisions. The role service supplies staff identities. The audit log links actions to those identifiers. An incremental run records the original assessment ID and source versions for each reused result. Keep boundaries and population definitions consistent within the run.

**Configuration decisions.** An independent decision-maker reviews one submitted ConfigVersion through Decision. A pending version has no final decision. A rejection preserves the active configuration. A resubmission receives a new identifier and records its parent and rationale. The default requires approval before first use. Before recording approval, the application checks that both baseline fields and the frozen scaling references are present. An uncalibrated draft cannot become official. Each official score retains its configuration key, fixed weights and scaling references. Later runs reuse the frozen settings until a new version is approved.

**Intervention decisions.** A formal submission links to a current official priority assessment. An exploratory scenario can still be evaluated separately without submission. A proposal moves from *Submitted* to *Revision Requested*, *Approved* or *Rejected*. Only a returned proposal can be resubmitted as a new version. A unique constraint on non-null `Decision.proposal_id` permits one review action per submitted proposal version. The action and proposal status update belong to the same transaction. The public view shows a final decision only when `is_published` is true and `public_justification` has been checked for disclosure risks.

**Tracking.** A successful submission returns a random tracking code to the citizen once. Store its digest separately from the event token digest. Use the tracking digest only for status lookup. Use the event digest only to check for a duplicate from the same verified person and event. A valid code must not expose the location, raw description, officer notes, group membership or another complaint.

**Shared investigations.** The officer selects a lead complaint after reviewing a suggested group. Set `investigation_group_id` to the lead's `complaint_id` on all members, including the lead. A null value means no assigned investigation. Only the lead holds the shared `investigation` record, including authorisation, times, officer, findings and evidence reference. A single-case investigation uses its own ID. Enforce the lead relationship, prevent chains and update participating records in one transaction. Before removing a lead under the retention policy, transfer any still-required, minimised investigation record to a retained member and repoint the group. No group member receives another person's report.

**Structured results.** Store per-source and combined counts in ExposureResult. Use validated `jsonb` for structured input references, thresholds, severity calculations, site evidence by type and period, normalisation settings, criterion values, weights, contributions and scenario assumptions. Keep frequently queried counts, dates, statuses and foreign keys in typed columns. Retain the six contributions in score points. Store exploratory weighting details with the corresponding sensitivity result. Keep investigation recommendations, grouping evidence and rejection reasons in the restricted `review_details` field.

### 6.4. Spatial calculation and checks

For each scenario, indicator and population layer, partition the entire ward at population cell, source and classification boundaries. Merge overlaps belonging to the same source before counting sources. The parts must be disjoint and retain the locations of incomplete observations. Keep residential and workday results in separate runs.

For each part i in an original cell c, let P be the original cell count and A the projected area. Assume uniform population within each original cell, including cells divided by ward boundaries. Use the original cell area as the denominator.

$$
p_i=P_c\frac{A_i}{A_c}.
$$

A 500-person cell contributes 300 estimated residents to a part covering 60% of the full cell. If the population grid is incomplete, retain the limitation and withhold unsupported population totals and ratios. Never add facility capacity to the resident grid.

#### Combining sources

Assign one explicit E, B or U to each source before combining them. For the same location, indicator and scenario, the following SQL expression returns the combined state.

```sql
CASE
    WHEN 'E' IN (road, rail, aircraft) THEN 'E'
    WHEN road = 'B' AND rail = 'B' AND aircraft = 'B' THEN 'B'
    ELSE 'U'
END
```

#### Population accounting

Let E, B and U now denote the sums of the allocated populations in their respective states. For one full ward and one indicator, use T for the total, L for the lower exposure bound and H for the upper exposure bound.

$$
T=E+B+U,\qquad L=E,\qquad H=E+U,\qquad 0\le L\le H\le T.
$$

For a positive known T, the exposure interval, coverage and unknown share are

$$
\left[\frac{E}{T},\frac{E+U}{T}\right],\qquad
\mathrm{coverage}=\frac{E+B}{T},\qquad
\mathrm{unknown\ share}=\frac{U}{T}.
$$

Multiply fractions by 100 for percentages. Store L, H, B and U as `exposed_min_pop`, `exposed_max_pop`, `below_pop` and `unknown_pop`. In the `ALL` row, combine the states before aggregating population. Summing source totals would count overlaps more than once.

#### Multiple-source bounds

For each part i, count the distinct sources in E and U as e and u respectively. Sum each qualifying population once. Store the following bounds in `multi_min_pop` and `multi_max_pop` on `ALL` rows.

$$
M_{\min}=\sum_{i:\,e_i\ge2}p_i,\qquad
M_{\max}=\sum_{i:\,e_i+u_i\ge2}p_i.
$$

$$
0\le M_{\min}\le M_{\max}\le H,\qquad M_{\min}\le L.
$$

For example, if road exposure affects 600 residents and aircraft exposure affects 400, with 150 common to both and no other exposure, the confirmed total is 850. The confirmed multiple-source count is 150.

**Illustrative ward with 1,000 residents.** These synthetic allocations demonstrate the accounting for both scenarios and indicators. They do not describe real Hounslow residents.

| Scenario | Indicator | E | B | U | Total | Exposure interval | Coverage | Unknown share |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| WHO | Lden | 850 | 0 | 150 | 1,000 | 850–1,000 | 85% | 15% |
| WHO | Lnight | 700 | 0 | 300 | 1,000 | 700–1,000 | 70% | 30% |
| END | Lden | 600 | 360 | 40 | 1,000 | 600–640 | 96% | 4% |
| END | Lnight | 400 | 550 | 50 | 1,000 | 400–450 | 95% | 5% |

Neither END row exceeds 5% unknown, so neither carries a lower-confidence label. The score still depends on the other BR-24 conditions.

#### Intervention benefits

Compare the same spatial units, residents, indicator and screening scenario before and after the intervention. Change the target source only within the intervention area, then recompute the combined state using all three sources.

| Combined state before | Combined state after | Threshold-crossing outcome |
|---|---|---|
| E | B | Definite benefit |
| E | U | Possible benefit |
| U | B | Possible benefit |
| E | E | Still exposed. No crossing below every threshold. |
| B | B | Already below every threshold. |
| U | U | Unresolved. No confirmed or possible crossing assigned. |

For each part i, let Δ denote the non-negative reduction in the chosen source. The first two measures may overlap with the third. They cannot be summed to obtain a beneficiary count.

| Measure | Calculation and reporting |
|---|---|
| Residents receiving any reduction | Sum residents where the supported source reduction is positive. |
| Residents receiving at least 3 dB | Sum residents at or above the 3 dB comparison value, including equality. |
| Residents crossing below all screening thresholds | Sum E → B separately from the possible transitions E → U and U → B. |
| Population-weighted reduction | Multiply each part's residents by its reduction and sum the products in person-dB. |

$$
N_{+}=\sum_{i:\,\Delta_i>0}p_i,\qquad
N_{3}=\sum_{i:\,\Delta_i\ge3}p_i,\qquad
D=\sum_i p_i\Delta_i.
$$

For a supported positive count of definite beneficiaries, report

$$
\mathrm{cost\ per\ definite\ beneficiary}
=\frac{\mathrm{estimated\ cost}}{N_{E\to B}}.
$$

Otherwise the cost ratio is unavailable. A missing reduction magnitude cannot establish a 3 dB improvement or a person-dB total. The 3 dB value is a project comparison measure and carries no claim of a universal perceptual threshold.

**Scenario precision.** At the road WHO reference value of 53 dB Lden, a 4 dB reduction takes 56 dB to 52 dB and 59 dB to 55 dB. Both original levels fall in the same 55 to below 60 dB band. Consult the original values and the other sources before declaring a crossing. If evidence cannot resolve the comparison, preserve uncertainty.

**Illustrative intervention assumptions.** The EEA's [Transport noise](https://www.eea.europa.eu/en/analysis/publications/sustainability-of-europes-mobility-systems-2026/transport-noise) reports the following Swiss field experience.

| Road condition or measure | Assumed reduction for comparison |
|---|---:|
| New low-noise surface | 6–8 dB(A) |
| Low-noise surface near the end of its service life | About 3 dB(A) |
| Reducing the speed limit from 50 to 30 km/h on low-noise asphalt | About 2 dB(A) additional reduction |

The first two values describe different stages of the same surface's life. The speed effect depends on pavement, traffic conditions and vehicle mix. None guarantees an outcome in Hounslow.

### 6.5. Database validation plan

Generate at least **200 labelled synthetic rows in each of the 12 tables**, a minimum of **2,400 rows**. Use dependency order and add rows where necessary to complete valid source and indicator relationships. Require `is_synthetic = TRUE` on all test rows. A result inherits synthetic status from any synthetic input. Keep test records out of real-data reporting. Use distinct synthetic zones for volume tests. Integrate the 22 actual Hounslow wards in separate real-data runs without duplicating real observations. Check all three composite scenario foreign keys, including the END baseline pair, along with the population bounds and exclusive decision target before accepting the test dataset.

| Query to verify | Expected evidence |
|---|---|
| Compare exposure and coverage by ward and period. | Return both bounds, the unknown share and coverage for each scenario, source and indicator. Preserve unavailable ratios. |
| Identify multiple-source exposure. | Return both population bounds from combined result rows and count triple overlaps once. |
| Rank schools and hospitals by the relevant indicator. | Compare 15 m outdoor maxima, keeping experimental school screening separate from hospital night exposure. |
| Compare official and exploratory rankings for the same run. | A rejected configuration cannot change official results. |
| List complaints sharing a field investigation. | One set of findings, distinct tracking codes and individual outcomes. |
| Compare intervention alternatives and trace a revision. | Original baseline, earlier proposal and dated review actions remain accessible. |

These are the acceptance cases planned before Week 3. All six queries were implemented, see the [Week 3 report](GMT352_Week_3.md#queries-and-first-insights). The pixel checks in Section 1.2 and the logic tests in Verification and handover are independent of the Week 3 PostGIS queries and performance benchmarks.

## 7. Use Case Diagram

The [UML use case model](diagrams/GMT352_Use_Case_Diagrams.drawio) in draw.io holds the same 26 use cases with stick-figure actors and a one-page overview of 14 key use cases ([PNG](diagrams/UC_Overview_for_report.png)). The following three views share one system boundary and six actors. They group the use cases by purpose so that each relationship remains readable. The numbered rounded shapes represent use cases in this Mermaid rendering of the UML model. Solid links connect actors to activities. An `«include»` arrow points to required behaviour. An `«extend»` arrow points from conditional behaviour to the activity it extends.

### 7.1. Spatial analysis and reporting

```mermaid
flowchart LR
    GA["GIS Analyst"]
    EH["Environmental Health Officer"]
    MP["Municipal Planner"]
    DM["Municipal Decision-Maker"]
    subgraph GIS["Spatial analysis and reporting"]
        U01(["01 Manage spatial data"])
        U02(["02 Select WHO or END and run analysis"])
        U03(["03 Generate maps"])
        U04(["04 Evaluate exposure and uncertainty"])
        U05(["05 Assess sensitive facilities"])
        U26(["26 Export permitted results"])
    end
    GA --- U01
    GA --- U02
    GA --- U03
    GA --- U26
    EH --- U04
    EH --- U05
    EH --- U26
    MP --- U26
    DM --- U26
```

The GIS analyst selects WHO or END for a manual analysis. A validated update triggers the corresponding assessments automatically. Store the scenario in AnalysisRun. The officer reviews intervals, unknown shares and site results. Exports retain the access limits of the requesting role.

### 7.2. Public access and complaints

```mermaid
flowchart LR
    C["Citizen"]
    O["Environmental Health Officer"]
    subgraph Cases["Public information and case handling"]
        U19(["19 View maps and statistics"])
        U20(["20 Submit noise complaint"])
        U21(["21 Track complaint status"])
        U22(["22 View published decisions"])
        U23(["23 Verify citizen identity"])
        U06(["06 Review and group complaints"])
        U07(["07 Manage field investigations"])
        U08(["08 Recommend investigation"])
        U20 -. "«include»" .-> U23
        U08 -. "«extend»" .-> U06
    end
    IDP["External Identity Provider"]
    C --- U19
    C --- U20
    C --- U21
    C --- U22
    U23 --- IDP
    O --- U06
    O --- U07
```

The system recommends a field investigation when reports concentrate or evidence warrants attention. The officer confirms group membership and decides whether to commission a field investigation. A tracking code opens only the status and safe outcome of its own complaint.

### 7.3. Priorities and municipal decisions

```mermaid
flowchart LR
    MP["Municipal Planner"]
    DM["Municipal Decision-Maker"]
    subgraph Decisions["Planning and review"]
        U09(["09 Identify priority areas"])
        U10(["10 Propose weight changes"])
        U11(["11 Compare rankings"])
        U12(["12 Evaluate scenarios"])
        U13(["13 Submit or revise proposal"])
        U14(["14 Review proposals"])
        U15(["15 Decide on intervention"])
        U16(["16 Inspect decision history"])
        U17(["17 Decide on weight changes"])
        U18(["18 Record justification"])
        U24(["24 Calculate official END score"])
        U25(["25 Check uncertainty and prepare criteria"])
        U09 -. "«include»" .-> U24
        U24 -. "«include»" .-> U25
        U10 -. "«include»" .-> U18
        U17 -. "«include»" .-> U18
        U15 -. "«include»" .-> U18
    end
    MP --- U09
    MP --- U10
    MP --- U11
    MP --- U12
    MP --- U13
    DM --- U14
    DM --- U15
    DM --- U16
    DM --- U17
```

Use case 09 ranks END wards. Use case 25 calculates the unknown shares for both indicators, assigns any lower-confidence label and prepares the criterion values before use case 24 applies the approved fixed weights. Use case 11 reads saved results for comparison. Use case 15 permits approval, rejection or a request for revision. Use case 17 permits approval or rejection of a fixed-weight change. A planner may test alternatives without submitting them.

### 7.4. Requirements traceability

| Activity | Use cases | Functional requirements | Main records |
|---|---|---|---|
| Maintain layers and evaluate evidence | 01–05 | FR-01 to FR-17, FR-38 to FR-39 | AnalysisZone, NoisePolygon, PopulationGrid, SensitiveFacility, AnalysisRun, ExposureAssessment, ExposureResult |
| Review, group and investigate complaints | 06–08, 20–21, 23 | FR-18 to FR-23, FR-45 | CitizenComplaint |
| Rank areas and review weight changes | 09–11, 17–18, 24–25 | FR-24 to FR-31, FR-47 to FR-48 | AnalysisRun, ExposureAssessment, ExposureResult, ConfigVersion, PriorityAssessment, Decision |
| Compare, submit and review interventions | 12–16, 18 | FR-32 to FR-37, FR-40 to FR-42 | ExposureResult, PriorityAssessment, MitigationProposal, Decision |
| Publish and export authorised results | 19, 22, 26 | FR-38 to FR-39, FR-43 to FR-44, FR-46 | Disclosure-checked views of assessments, exposure results, complaints and released decisions |

## 8. Sequence Diagram

A validated import triggers exposure processing. Opening the priority map reads saved results. The planner evaluates alternative interventions on demand. The first panel includes health reporting and exclusions. The remaining panels follow a scored END ward with an approved configuration.

### 8.1. Update the data and open the map

```mermaid
sequenceDiagram
    actor A as GIS Analyst
    participant S as GIS System
    participant D as PostGIS
    actor P as Planner

    A->>S: Submit inputs and select scenario
    S->>D: Store validated inputs and create run
    S->>D: Classify sources and allocate population
    D-->>S: Return E, B, U and exposure bounds
    S->>S: Calculate unknown shares and confidence labels
    S->>D: Save exposure assessments and results
    alt WHO run
        S-->>A: Report health reference intervals
    else END ward with required inputs
        S->>D: Retrieve approved weights and frozen references
        D-->>S: Return scoring configuration
        S->>S: Score confirmed inputs
        S->>D: Save score and contributions
    else END ward missing a required input
        S->>D: Save null score and exclusion reason
    end
    P->>S: Open priority map
    S->>D: Retrieve current results
    D-->>S: Return rankings, intervals and exclusions
    S-->>P: Show rankings and uncertainty
```

### 8.2. Compare alternatives and submit a proposal

```mermaid
sequenceDiagram
    actor P as Planner
    participant S as GIS System
    participant D as PostGIS
    actor M as Decision-Maker
    P->>S: Define area, source and alternatives
    S->>D: Retrieve baseline and original source levels
    D-->>S: Return population and source states
    loop Each alternative
        S->>S: Apply target reduction in the selected area
        S->>D: Recalculate E, B and U for the same residents
        D-->>S: Return transitions and exposure bounds
        S->>S: Calculate benefits by type and certainty
    end
    S-->>P: Show benefits, bounds and cost per definite beneficiary
    P->>S: Submit selected proposal
    S->>D: Save first version and baseline
    S->>M: Request independent review
```

### 8.3. Review, revise and release the decision

```mermaid
sequenceDiagram
    actor P as Planner
    participant S as GIS System
    participant D as PostGIS
    actor M as Decision-Maker
    M->>S: Review latest submitted version
    S->>S: Check authority, independence and currency
    loop For each requested revision
        M->>S: Return with reason
        S->>D: Record revision request
        S-->>P: Relay requested changes
        P->>S: Resubmit revised proposal
        S->>D: Save linked version
        S->>M: Request fresh review
    end
    alt Approved
        M->>S: Approve with reason
    else Rejected
        M->>S: Reject with reason
    end
    S->>D: Record decision and status
    S-->>P: Notify planner
    opt Public release authorised
        M->>S: Authorise public explanation
        S->>D: Release reviewed summary
    end
```

**Conditions outside the main path**

- Failed import validation returns the errors and preserves the current baseline. An END ward that lacks a required input retains its exposure intervals, a null score and the reason. A ward above 5% U still receives a score with a lower-confidence label.
- A change to fixed weights follows use cases 10, 17 and 18. Approval triggers a new ranking from valid END assessments and frozen references. Rejection preserves the active ranking. Sensitivity calculations remain separate.
- The revision loop may execute zero times. Each revision requires an up-to-date baseline. If evidence has changed, the planner must refresh the scenario before resubmission.
- Each review checks the reviewer's authority and independence. Publishing a summary exposes only the reviewed public fields. The final decision does not imply that construction has started.

## 9. State Machine Diagram

### 9.1. Citizen complaint lifecycle

Each complaint retains its own status and private tracking code. The diagram follows one complaint, whether handled individually or in a group.

```mermaid
stateDiagram-v2
    direction TB
    state "Under Review" as Review
    state "Awaiting Field Investigation" as Waiting
    state "Under Investigation" as Investigating

    [*] --> Submitted : Verified and accepted
    Submitted --> Review : Officer starts review
    Review --> Rejected : Invalid or out of scope
    Review --> Closed : Desk review complete
    Review --> Waiting : Officer authorises fieldwork
    Waiting --> Investigating : Fieldwork starts
    Investigating --> Review : More evidence needed
    Investigating --> Closed : Findings recorded
    Rejected --> [*]
    Closed --> [*]
```

### 9.2. Transition conditions

| State | Entry condition and required action | Permitted next states |
|---|---|---|
| Submitted | Verification and duplicate checks pass. Store the case and issue the private tracking code. | Under Review |
| Under Review | The officer reviews evidence, evaluates any recommendation and confirms or splits related reports. | Awaiting Field Investigation, Closed, Rejected |
| Awaiting Field Investigation | The officer authorises fieldwork and links the case to an individual or shared investigation. | Under Investigation |
| Under Investigation | Fieldwork starts. Record the evidence and any need for further review. | Under Review, Closed |
| Closed | Store the outcome, safe summary, officer and closure time. | None |
| Rejected | Store the rejection reason, safe summary, officer and closure time. | None |

### 9.3. Outcomes and exceptions

- A failed identity check or an attempted duplicate never reaches *Submitted*. A separate verified person can report the same event.
- *Field Investigation Recommended* is a flag visible during review. Only officer authorisation moves a complaint to *Awaiting Field Investigation*.
- Closed cases may carry the outcomes *Confirmed*, *Unconfirmed*, *Referred*, *Existing Assessment* or *Data Update Required*. Inconclusive evidence alone does not make a report invalid.
- A shared result can close several cases while another member returns to review. An authorised visit shows *Field Investigation Required* on linked cases while they await fieldwork. Each citizen sees only their own outcome.
- A request for a data correction follows BR-33 and BR-34. A later event starts a new case. Closed and rejected records have no outgoing operational transitions.

## 10. Priority assessment method

### 10.1. Decision and evidence

The ward score helps planners decide where to investigate. The intervention comparison estimates how much noise would fall, who would cross below all screening thresholds and who would remain exposed. A high ward score alone cannot establish that a proposed intervention will work.

The official method uses an additive MCDA score and an independently approved vector of fixed weights. The studies below informed the choice of criteria. The percentages are project judgements. Equal, entropy-derived and hybrid weights are confined to sensitivity analysis.

| Evidence | Design choice and limitation |
|---|---|
| [Ruiz-Padillo et al. (2016)](https://doi.org/10.1016/j.envsoft.2016.03.009) | Retain exposed population, severity and sensitive sites. A ward can contain several transport sources, so the original road-section weights cannot be transferred directly. |
| [Schiavoni et al. (2015), LIFE+ NADIA](https://doi.org/10.1515/noise-2015-0002) | Consider sensitive sites separately. The Italian approach used occupancy or bed and staff counts. We have site locations and will count sites without applying those occupancy multipliers. |
| [Clark et al. (2023), London boroughs](https://www.icben.org/2023/presenting125.pdf) | Report population shares for Lden and Lnight. The study considered adult road traffic exposure. The pilot estimates residential exposure across transport modes. |
| [Marquis-Favre et al. (2021)](https://doi.org/10.1016/j.apacoust.2021.108127) | Identify combined exposure while keeping each source visible. Two overlapping sources do not imply a doubling of annoyance or health effects. |
| [D’Alessandro and Schiavoni (2015)](https://doi.org/10.1016/j.scitotenv.2015.02.102) | Different priority indices can reorder the same locations. Compare rankings and disclose instability before recommending action. |

### 10.2. Criteria and starting weights

Use the residential END assessment for one versioned comparison set. C1, C2, C3 and C6 use Lden. C4 and C5 use Lnight. Higher values indicate a stronger reason for investigation. No local expert survey has been conducted. Here *confirmed* means classified E, including levels estimated for zero-coded cells under Section 1.2.

| ID | Criterion | Raw input for official scoring | Fixed weight |
|---|---|---|---:|
| C1 | Severity | Population-weighted mean of the largest confirmed excess at each confirmed exposed location | 20% |
| C2 | Exposed population | Confirmed exposed residents, Lden | 25% |
| C3 | Exposed share | Confirmed exposed residents divided by total residents, Lden | 10% |
| C4 | Night exposure | Confirmed exposed residents divided by total residents, Lnight | 15% |
| C5 | Sensitive facilities | Distinct hospitals and nursing homes with confirmed Lnight exposure | 20% |
| C6 | Multiple sources | Residents confirmed exposed to at least two sources divided by residents confirmed exposed to at least one, Lden | 10% |

**C1.** For each spatial unit i with confirmed exposure, let V denote the sources with valid levels, L their levels and t their screening thresholds. Use the original values when a polygon band cannot resolve the excess. The END reporting threshold for Lden is 55 dB for every source.

$$
d_i=\max_{s\in V_i}\max(0,L_{is}-t_s),\qquad
C_1=\frac{\sum_{i\in E_{\mathrm{den}}} p_i d_i}{\sum_{i\in E_{\mathrm{den}}}p_i}.
$$

Equality contributes zero excess. Keep sources acoustically separate. An unresolved source can hide a greater excess. Report this limitation with C1 and never insert a zero level for that source.

**C2, C3 and C4.** Let E and U denote the combined population counts for the subscripted indicator and T the total resident population. Report both bounds for each criterion. Use only the left endpoint for official scoring.

$$
C_2\colon [E_{\mathrm{den}}, E_{\mathrm{den}}+U_{\mathrm{den}}]
$$

$$
C_3\colon \left[\frac{E_{\mathrm{den}}}{T},\frac{E_{\mathrm{den}}+U_{\mathrm{den}}}{T}\right],
\qquad C_4\colon \left[\frac{E_{\mathrm{night}}}{T},\frac{E_{\mathrm{night}}+U_{\mathrm{night}}}{T}\right].
$$

**C5.** Use the 15 m maximum for each source at each hospital and nursing home. One confirmed Lnight exceedance, including equality, is sufficient. Count each distinct site once, even if several sources qualify. Preserve unknown site coverage. A confirmed absence of eligible sites gives zero. Missing evidence cannot establish that absence.

**Experimental school comparison.** Apply 55 dB Lday to the 15 m outdoor maximum in a separate exploratory school comparison. The [WHO Guidelines for Community Noise (1999)](https://www.who.int/publications-detail-redirect/a68672) give 55 dB LAeq for external noise in outdoor school playgrounds **during play**. Lday averages a different period. Treat it as an experimental proxy. Schools never contribute to C5 or the official score. This comparison does not introduce a third run code.

**C6.** Report both multiple-source population bounds from Section 6.4. For scoring, use confirmed counts only.

$$
C_6=\frac{M_{\min,\mathrm{den}}}{E_{\mathrm{den}}}.
$$

This fraction describes the confirmed exposed group. It need not be the minimum possible fraction among all potentially exposed residents. Missing aircraft evidence can obscure a second source. Report the upper counts separately from the score.

**Uncertainty label.** Calculate both population-weighted unknown shares for every ward and show them beside its score. A ward carries a lower-confidence label when either share exceeds 5%, a project assumption fixed before inspecting ward-level population results.

$$
\frac{U_{\mathrm{den}}}{T}>0.05
\quad\text{or}\quad
\frac{U_{\mathrm{night}}}{T}>0.05.
$$

The label never removes a ward from the ranking. Use combined states and a positive known resident total. Do not average the two shares or substitute pixel percentages. If confirmed Lden exposure is zero, report that count and leave C1 and C6 unavailable. Record a null score and the reason if a criterion is unavailable or the approved configuration is missing. Keep supported exceptional exposure flags visible for every ward.

### 10.3. Calculation and approval

1. **Establish the baseline.** Use residential END wards with the evidence required by BR-24. Calculate provisional scaling references from these wards before the first configuration approval. Official scoring begins only after independent approval.
2. **Normalise the criteria.** C3, C4 and C6 are fractions. For C1, C2 and C5, sort each baseline column in ascending order. For n scored wards, take the observation at the nearest-rank 95th percentile as the reference. If this is zero, use the maximum positive observation. An entirely zero column stays zero. Without scored observations, no reference can be established.
3. **Freeze the references.** Store the END run in `ConfigVersion` using `baseline_run_id` and `baseline_scenario_code`. Freeze the reference values and scaling rule in the same version. Use them again for subsequent calculations under that version. A new baseline or changed scaling rule requires a new approved version. For positive reference R and raw value v, the calculation is

$$
k=\lceil0.95n\rceil,\qquad R_j=v_{(k)j},\qquad
x_{ij}=\min\left(1,\frac{v_{ij}}{R_j}\right).
$$

4. **Score confirmed inputs.** Use the approved fixed vector in C1–C6 order. All normalised values and all weights lie in the interval from zero to one. The weights sum to one. Store each contribution in score points.

$$
w=(0.20,0.25,0.10,0.15,0.20,0.10),\qquad
S_i=100\sum_{j=1}^{6}w_j x_{ij},\qquad 0\le S_i\le100.
$$

5. **Rank before rounding.** Sort by descending score. Equal scores share a rank. Use ward code only for display order. Divide the rank by the number of scored wards. A fraction up to 0.25 means *First review*, above 0.25 through 0.50 means *Second review*, and above 0.50 means *Routine review*. With fewer than four scored wards or identical scores, use *Unclassified*. These groups express relative review order and carry no medical or legal significance.
6. **Review and preserve.** The planner may test alternative fixed weights and submit a version with reasons. If stakeholders later provide formal input, they can value moving each criterion from its worst to its best feasible performance through [swing weighting](https://assets.publishing.service.gov.uk/media/663cf4f8bd01f5ed32793896/use-mcda-options-appraisal-supplementary-green-book-guidance.pdf). An independent municipal decision-maker approves or rejects each version. Preserve the supporting evidence, author, decision, earlier versions and individual score contributions. A weights-only change reuses valid exposures and frozen references. Changes in ward data cannot alter approved weights automatically.

### 10.4. Worked example and sensitivity tests

**Week 3:** the tests below were run on the Hounslow data. Results are in the [Week 3 report](GMT352_Week_3.md#method-review).

The three fictional wards below have complete evidence. The six inputs have already been normalised. The example illustrates the calculation without implying that any Hounslow ward qualifies.

| Ward | C1 | C2 | C3 | C4 | C5 | C6 |
|---|---:|---:|---:|---:|---:|---:|
| A | 0.50 | 1.00 | 0.40 | 0.25 | 0.50 | 0.20 |
| B | 1.00 | 0.25 | 0.60 | 0.50 | 0.00 | 0.40 |
| C | 0.25 | 0.50 | 0.25 | 0.20 | 1.00 | 0.10 |

| Ward | Fixed score | Fixed rank | Equal weights | Entropy | Hybrid at α = 0.50 |
|---|---:|---:|---:|---:|---:|
| A | 54.75 | 1 | 47.50 | 50.22 | 52.48 |
| B | 43.75 | 3 | 45.83 | 30.27 | 37.01 |
| C | 44.00 | 2 | 38.33 | 59.57 | 51.79 |

The fixed order is A, C, B. The score for A can be checked from its six contributions.

$$
S_A=10+25+4+3.75+10+2=54.75.
$$

The fixed score is the only column used for the official method. The other three columns illustrate sensitivity. The entropy calculation gives C5 about 44.77% in this small example, moving C into first place. The hybrid calculation at equal shares of the two vectors places A first.

#### Criterion distribution before approval

Before approving official weights, report the **minimum, median and maximum of every raw criterion** across the baseline wards. Flag criteria with little variation, especially C3, for review. Do not change an approved weight automatically.

In the conservative pixel inspection, at least one source reached the Lden screening threshold at about 90% of ward cell centres under WHO and 73% under END. These area-based results motivate the distribution check. The corresponding resident shares and variation across wards remain unverified.

#### Sensitivity calculations

[Roszkowska (2026)](https://doi.org/10.3390/e28010114) examines how normalisation affects entropy weights and ranking stability. To distinguish a change in weights from a change in scale, keep the comparison wards and saved normalisation references fixed during the weighting tests. Test alternative scaling rules separately. For each non-constant column of normalised values, compute its proportions, entropy and divergence.

$$
p_{ij}=\frac{x_{ij}}{\sum_{k=1}^{n} x_{kj}},\qquad
e_j=-\frac{\sum_{i=1}^{n} p_{ij}\ln p_{ij}}{\ln n},\qquad
d_j=1-e_j.
$$

$$
w_j^{E}=\frac{d_j}{\sum_{k=1}^{6}d_k},\qquad
w_j^{H}=\alpha w_j+(1-\alpha)w_j^{E}.
$$

Use zero for the limiting value of a zero proportion times its logarithm. A constant column has zero divergence. If fewer than two scored wards exist or every column is constant, withhold entropy and hybrid results. This does not invalidate a supported fixed-weight calculation. Entropy measures variation within the selected set and provides no direct evidence of medical importance.

| Exploratory test | Procedure | Evidence to report |
|---|---|---|
| Equal weights | Assign one sixth to each criterion. | Rank changes relative to fixed weights. |
| Entropy | Use the divergence weights above. | The vector and its effect on ordering. |
| Hybrid | Vary α from 0 to 1 in steps of 0.05, including both endpoints. | First place, changes among the first five and rank ranges over all 21 combinations. |
| Lower-confidence wards | Repeat the ranking without wards carrying the label, and with the label set at 1%, 10% and 20%. Keep official weights and scaling references fixed. | Rank changes. Shows whether uncertain wards drive the official order. The official label limit remains 5%. |
| Zero estimation | Compare the official estimates with the ring mean instead of the maximum, with 10 m and 30 m rings, and with a strict test that treats every estimated level as U. | Effects on exposure bounds, confidence labels and order. The strict test shows how much of the result rests on estimates. |
| Scaling | Compare the frozen 95th percentile with the 99th percentile and maximum in exploratory calculations only. | Capped wards and changes in rank. |
| Related criteria | Inspect absolute Spearman correlations of 0.80 or higher, especially among C2–C4 and C6. Repeat with each related criterion removed and the remaining weights rescaled. | Shared information, rank changes and reasons for retaining each criterion. |
| Exceptional exposure | Examine the population-weighted 99th percentile separately by source and indicator across the defined area, regardless of whether the ward has a score. | Flag wards with populated locations reaching the cutoff. Show the source, level and population. Inadequate evidence gives an unknown flag. |

All alternative calculations are exploratory. They cannot overwrite an official result, change frozen settings or approve a new configuration.

The exceptional flag draws on [Defra’s 2019 road action plan, Section 8.4](https://assets.publishing.service.gov.uk/media/5d1aec5540f0b609da30d3a4/noise-action-plan-2019-roads.pdf), which identifies areas associated with the most exposed 1% of a defined population. The pilot uses its own sources, metrics and comparison population. The flag is an additional review prompt. It does not designate an official Important Area.

### 10.5. Feedback from residents

Complaint volume is excluded from the priority score. For an initial synthetic test, suggest a group when at least ten distinct verified reports about the same source occur within seven days and within 250 m of a candidate centre. Use each candidate report as a centre, retain distinct complaint IDs and let the officer resolve overlapping groups. These settings can be changed after testing. A single credible conflict may also deserve review. Neither grouping nor a recommendation changes a score. Only a validated update to the underlying evidence can change the exposure baseline.

## Verification and handover

### Worked intervention check

In this synthetic example, 8,000 residents meet the road screening threshold and 6,000 meet the aircraft screening threshold for the same indicator. Both groups include 4,000 residents exposed to both sources. Coverage is complete, railway levels are below the threshold and the population is fixed. The intervention brings every affected road level below its screening threshold.

| Quantity | Baseline | After eliminating the road exceedance |
|---|---:|---:|
| Residents flagged for road noise | 8,000 | 0 |
| Residents flagged for aircraft noise | 6,000 | 6,000 |
| Residents flagged for both sources | 4,000 | 0 |
| Residents flagged for at least one source | 10,000 | 6,000 |

$$
N_{\mathrm{before}}=8{,}000+6{,}000-4{,}000=10{,}000,\qquad
N_{\mathrm{after}}=6{,}000.
$$

All 8,000 residents in the original road group experience a reduction. Of these, 4,000 remain exposed to aircraft noise and 4,000 move below every screening threshold. The remaining aircraft group also includes 2,000 residents who had no road exceedance. With no U in this example, the definite beneficiary count is 4,000 and the possible count is zero. The exposure bounds coincide at each stage. Neither the number receiving at least 3 dB nor person-dB reduction can be inferred without reduction magnitudes.

### E/B/U combination verification

The three states across three sources generate 27 ordered combinations. An independent check evaluated the SQL rule in Section 6.4 and substituted every possible E or B outcome for each U. If every completion has an exceedance, the combined state is E. If none has one, the state is B. Otherwise it is U. The minimum and maximum columns indicate whether the location qualifies for multiple-source exposure in every completion or in at least one completion, respectively.

| Road | Rail | Aircraft | Combined | Multiple minimum | Multiple maximum |
|---|---|---|---|---:|---:|
| E | E | E | E | 1 | 1 |
| E | E | B | E | 1 | 1 |
| E | E | U | E | 1 | 1 |
| E | B | E | E | 1 | 1 |
| E | B | B | E | 0 | 0 |
| E | B | U | E | 0 | 1 |
| E | U | E | E | 1 | 1 |
| E | U | B | E | 0 | 1 |
| E | U | U | E | 0 | 1 |
| B | E | E | E | 1 | 1 |
| B | E | B | E | 0 | 0 |
| B | E | U | E | 0 | 1 |
| B | B | E | E | 0 | 0 |
| B | B | B | B | 0 | 0 |
| B | B | U | U | 0 | 0 |
| B | U | E | E | 0 | 1 |
| B | U | B | U | 0 | 0 |
| B | U | U | U | 0 | 1 |
| U | E | E | E | 1 | 1 |
| U | E | B | E | 0 | 1 |
| U | E | U | E | 0 | 1 |
| U | B | E | E | 0 | 1 |
| U | B | B | U | 0 | 0 |
| U | B | U | U | 0 | 1 |
| U | U | E | E | 0 | 1 |
| U | U | B | U | 0 | 1 |
| U | U | U | U | 0 | 1 |

Across all 27 cases the rule returns **19 E, 1 B and 7 U**. The multiple-source minimum includes 7 cases and the maximum includes 20. A 1 includes the spatial unit once. For example, E/B/U establishes exposure but leaves a second source possible. B/U/U leaves both combined exposure and multiple-source exposure unresolved. The Week 3 [check script](../checks/planned_tests.py) repeats all 27 cases with no mismatch.

### Design checks for implementation

| Case | Expected response | Where specified |
|---|---|---|
| A population cell spans two wards. | Allocate each fraction using the original cell area. The totals cannot exceed the cell population. | BR-08–14, Section 6.4 |
| A valid level equals the screening threshold. | Classify E. A confirmed lower cutoff equal to the threshold makes a truncated value B. | BR-05 |
| A Heathrow gap is known to result from the observed reporting floor. | Treat the 49 and 44 dB floors as unresolved for WHO and below the END reporting thresholds for the corresponding indicators. | Section 1.2, BR-05 |
| A gap has an unknown cause or falls outside the model or extract. | Preserve U for that source in both scenarios. A different source can still establish combined E. | FR-13, BR-05, BR-08 |
| A road or railway zero outside buildings has its nearest valid level exactly at the screening threshold. | Take that level and classify E, flagged as estimated. | Section 1.2, FR-13 |
| A zero inside a building has only levels below the threshold within its 20 m ring, or none, and its nearest valid level is also below, such as a house far from any railway. | Classify B, flagged as estimated. | Section 1.2, BR-05 |
| A zero inside a building has a valid level at or above the threshold within its 20 m ring. | Take the ring maximum and classify E, flagged as estimated. | Section 1.2, BR-05 |
| Part of a building's ring lies beyond the raster and no valid ring level reaches the threshold. | Return U for that source. | Section 1.2, BR-05 |
| A zero far from any railway has a nearest valid rail level of about 40 dB. | Classify B, flagged as estimated. | Section 1.2, NFR-08 |
| A masked strip several cells wide runs along a loud road. | Each cell takes its nearest valid level, so the whole strip inherits the loud edge and is classified E. | Section 1.2, BR-05 |
| A zero lies closer to the raster boundary than to any valid level. | Return U because its nearest level may lie outside the extract. | Section 1.2, BR-05 |
| A masked facility point has a valid exceedance within 15 m. | Use the maximum for the corresponding source and indicator. Count a qualifying hospital or nursing home once. Exclude schools from C5. | FR-14–17, Section 10.2 |
| A ward has exactly 5% combined U for each indicator. | Score the ward without a lower-confidence label. | BR-24 |
| Either END unknown share exceeds 5%. | Score the ward and show a lower-confidence label with both unknown shares. | BR-24 |
| A ward lacks a required criterion or the approved configuration. | Retain the bounds and the reason with a null score. | BR-24 |
| WHO has complete evidence. | Return coincident bounds and no official rank. | BR-15 |
| A new run changes the distribution of a criterion. | Keep the approved fixed weights and frozen references. Report the exploratory comparison separately. | BR-64–66, Section 10.3 |
| A result uses a different scenario from its parent assessment, or the assessment differs from its run. | Reject the inconsistent composite FK. | Section 6.2 |
| A configuration supplies half a baseline key, a WHO pair or an END code with a WHO run ID. | Reject each invalid pair. Permit an existing END pair. Allow two nulls in a draft and block approval while either the baseline or scaling references are absent. | Sections 6.2–6.3, 10.3 |
| A decision identifies both targets, neither target or a previously decided target. | Reject the row using the exclusive check or the corresponding uniqueness constraint. | Section 6.2 |
| The Census comparison gives exactly 10%, more than 10% or no compatible reference. | Accept within tolerance, flag for investigation or record validation as unavailable, respectively. | Section 1.2 |
| A synthetic input contributes to a result. | Retain synthetic status and separate it from real-data outputs. | BR-40, Section 6.5 |
| A facility falls on a shared boundary. | Assign one ward deterministically and retain a trace of the tie. | Section 6.2 |
| Two citizens report the same event. One repeats their own report. | Accept the two distinct reports, reject the duplicate and keep both private outcomes separate. | BR-26–34, Section 9 |
| Only the number of complaints changes. | Review the investigation recommendation. Keep the official exposure score unchanged. | NFR-39, BR-25 |
| A planner tries to approve their own weights. | Reject the action. A separate authorised decision-maker must review it. | NFR-36, BR-61–63 |
| A proposal needs revision. | Preserve the previous version, create a linked submission and request an independent review. | BR-48–51, Section 8.3 |
| A source falls by 8 dB but the combined state stays E. | Include the reduction, the at-least-3 dB count and person-dB. Record no crossing. | FR-36, BR-46 |
| The combined state changes from E to B. | Count a definite beneficiary once. | BR-46 |
| The combined state changes from E to U or U to B. | Report possible benefits separately. Exclude them from the cost denominator. | BR-46–47 |
| There are no definite beneficiaries. | Display an unavailable cost per definite beneficiary. | FR-37, BR-47 |

### Scope of the next milestone (as planned for Week 3)

**Completed.** See the [Week 3 report](GMT352_Week_3.md) and the [final report](GMT352_Final_Report.pdf).

The course schedule places database realisation and queries on **22 December**. Implement the 12 tables and the six query objectives in Section 6.5. Generate at least 200 labelled synthetic records per table, totalling at least 2,400. Integrate the real Hounslow wards in separate runs. Report the zero estimation shares and the share of E residents resting on estimated levels, as specified in Section 1.2. Complete the Census comparison, population-weighted bounds, confidence labels and criterion distribution review before reporting priority results. Record the PostGIS query and test outcomes.

The separate report submitted to HADI by **27 December at 23:59** has a ten-page limit. This working specification documents the full Weeks 1–2 design.
