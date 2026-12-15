# GIS-Based Urban Transportation Noise Exposure Assessment and Mitigation Prioritization System

**Hacettepe University · GMT 352 Geographical Information Systems · Week 1 proposal**

## Problem and scope

**Where should a city investigate noise reduction first when several transport sources affect the same neighbourhood?**

A busy road may expose thousands of residents to moderate noise. A smaller community under a flight path may experience much higher levels at night. Ranking neighbourhoods by the loudest location alone overlooks how many people live there. Ranking them by population alone can overlook severe exposure in smaller communities.

Municipal planners will use QGIS and PostGIS to compare outdoor noise around homes and estimate how many residents each source affects. The [European Environment Agency](https://www.eea.europa.eu/en/analysis/publications/environmental-noise-in-europe-2025) estimates that road traffic exposes 92 million people in Europe to levels above 55 dB Lden. The corresponding estimates are 18 million for rail and 2.6 million for aircraft. These groups can overlap.

The pilot will focus on **Hounslow, London**, where the M4 motorway and Heathrow flight paths affect residential areas. [Hounslow’s 2024 study, Figure 1.8](https://www.hounslow.gov.uk/downloads/file/13759/hounslow-characterisation-and-growth-study-2024-#page=8) illustrates this overlap. Other cities can use the same approach with local noise maps, population data and applicable rules.

## Sustainable Development Goals

The primary goal is [SDG 11, Sustainable Cities and Communities](https://sdgs.un.org/goals/goal11). Target 11.6 calls for reducing the environmental impact of cities per person. [SDG 3, Good Health and Well-Being](https://sdgs.un.org/goals/goal3) also motivates a separate analysis of night-time exposure because [environmental noise can disturb sleep](https://www.who.int/europe/health-topics/noise/protecting-people-from-harmful-exposure-to-environmental-noise).

The project will track the **percentage of residents living in areas where at least one transport source reaches or exceeds its recommended noise level**. For each period, divide the estimated population in the union of flagged areas by the population assessed. Report residents with incomplete coverage separately.

This local measure complements [Eurostat’s noise indicator, sdg_11_20](https://ec.europa.eu/eurostat/databrowser/product/page/sdg_11_20), which records what households report about noise from neighbours or the street. The maps cannot establish how residents feel. The UN indicators for target 11.6 cover waste management and particulate air pollution, so we will report noise separately.

## Exposure assessment

The [WHO environmental noise recommendations](https://cdn.who.int/media/docs/default-source/who-compendium-on-health-and-environment/who_compendium_noise_01042022.pdf) provide screening values for each source. Lden is the annual day–evening–night level with extra weight for evening and night noise. Lnight is the annual average over night-time hours.

| Source | Recommended Lden | Recommended Lnight |
| --- | ---: | ---: |
| Road traffic | Below 53 dB | Below 45 dB |
| Railway traffic | Below 54 dB | Below 44 dB |
| Aircraft | Below 45 dB | Below 40 dB |

For example, suppose 600 residents live in areas flagged for road noise and 400 in areas flagged for aircraft noise during the same period. If 150 residents fall into both groups, the total is **850 residents**. This illustrative calculation counts each resident once and keeps both sources visible.

## Initial system requirements

| ID | User | What the system must do |
| --- | --- | --- |
| R1 | GIS analyst | Record the source, reference year, licence, spatial resolution and coverage of each layer. Flag missing data and separate modelled values from synthetic test records. |
| R2 | GIS analyst | Map road, rail and aircraft noise for Lden and Lnight separately. Intersect each exposure zone with the population grid and count overlapping residents once. |
| R3 | Environmental health officer | Rank schools by daytime noise (Lday) and hospitals by night-time noise (Lnight) for each source. Show the outdoor level at each site. |
| R4 | Municipal planner | Rank areas by the number of residents at or above a night-time screening value. Show how the order changes when ranked by exposed share, and flag areas affected by several sources. |
| R5 | Municipal planner | Select a source and a hypothetical reduction in decibels. Recalculate how many residents would fall below all relevant screening values and show which other sources still affect the area. |
| R6 | Decision-maker | Review each recommendation, inspect the underlying data and record a reason for accepting or changing the priority. |
| R7 | Resident | View neighbourhood summaries with data dates, coverage gaps and an explanation of the noise indicators. |

## Expected outputs

A planner will be able to select a neighbourhood on the map, compare the source-specific exposure counts and inspect a ranked list of proposed interventions. For example, a hypothetical 5 dB reduction in road noise may leave some residents above the aircraft noise guideline. The system will show both the change and the remaining exposure.

## Data for the pilot

| Input | Intended use |
| --- | --- |
| Defra Round 4 [road](https://environment.data.gov.uk/dataset/562c9d56-7c2d-4d42-83bb-578d6e97a517), [rail](https://environment.data.gov.uk/dataset/3fb3c2d7-292c-4e0a-bd5b-d8e4e1fe2947) and [airport](https://environment.data.gov.uk/dataset/dac9cba4-abe7-43bd-b8e9-8a83da52edd8) maps | Check coverage and reporting limits for each 10 m grid. Treat unknown levels as missing. |
| [WorldPop UK, 2021](https://hub.worldpop.org/geodata/summary?id=75899) | Estimate resident counts using the population grid. Weight counts by the area of overlap, assuming an even distribution within each cell. |
| [OpenStreetMap via Geofabrik, Greater London](https://download.geofabrik.de/europe/united-kingdom/england/greater-london/index.html) | Locate schools, hospitals and transport corridors in the January 2022 archive. |

## Legal and ethical considerations

- **Privacy.** Use aggregated population estimates. Do not collect names, personal movement histories or health records. Combine small areas before publication if a household could be identified. Follow [ICO guidance on anonymisation](https://ico.org.uk/for-organisations/uk-gdpr-guidance-and-resources/data-sharing/anonymisation/how-do-we-ensure-anonymisation-is-effective/).
- **Licensing.** Credit Defra under the Open Government Licence, retain the licence and attribution for the selected WorldPop release, and credit [© OpenStreetMap contributors](https://www.openstreetmap.org/copyright). Apply ODbL sharing terms when distributing a derived OSM database.
- **Interpretation.** The [Environmental Noise (England) Regulations 2006, as amended](https://www.gov.uk/government/publications/strategic-noise-mapping-2022/explaining-the-2022-noise-maps), provide the mapping and action planning framework for the pilot. Keep WHO guidance separate from local legal limits. A flagged area warrants investigation. It does not establish a violation or an individual health condition.
- **Building insulation.** The main analysis covers outdoor noise around homes. A separate sensitivity analysis may explore how [insulation and window position](https://pubmed.ncbi.nlm.nih.gov/29346318/) affect indoor sound. Actual indoor levels remain unknown.
- **Fairness.** Planners will review both population counts and percentages alongside schools, hospitals and data gaps. Document why a smaller community with severe exposure was selected or passed over.

## Research informing the design

[Ko, Chang and Lee (2011), *Applied Acoustics*, 72(8), 544–550](https://doi.org/10.1016/j.apacoust.2010.09.002) used GIS to map areas above noise standards and estimate population exposure using building façades. Their approach informs our separate maps of threshold exceedance and resident counts. Our population grid supports neighbourhood estimates and cannot resolve differences between individual façades. [Scopus record](https://www.scopus.com/pages/publications/79954629043).
