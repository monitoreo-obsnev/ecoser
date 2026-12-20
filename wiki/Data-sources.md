# Data sources

The data of the example recipes of ecoser, and what to know about each one. In the app, an input can come from these
sources ("source of ecoser"), from any variable of the catalog of MonitorEO, from any dataset of Earth Engine, or from
a file of the user. Whatever its origin, **check that the unit is the one the model needs**: ecoser does not convert
units. Each dataset keeps its licence; MonitorEO writes a README with the citation of each input it downloads
(`workspace/inputs/monitoreo/`).

## From Earth Engine (through MonitorEO)

| Data | Earth Engine ID (band) | Pixel | Period | Used for | Licence | Citation |
|---|---|---|---|---|---|---|
| TerraClimate precipitation | `IDAHO_EPSCOR/TERRACLIMATE` (`pr`) | ~4.6 km | monthly, 1958– | `precipitation` (mm) | CC0 | Abatzoglou et al. 2018 |
| TerraClimate reference ET | `IDAHO_EPSCOR/TERRACLIMATE` (`pet`, scale 0.1) | ~4.6 km | monthly, 1958– | `eto` (mm; Penman-Monteith) | CC0 | Abatzoglou et al. 2018 |
| CORINE Land Cover 2018 | `COPERNICUS/CORINE/V20/100m/2018` (`landcover`) | 100 m | 2017–2018 | `lulc` (44 classes, the land uses of the 5.2-IC and of the Kc of FAO-56) | Copernicus: free, full and open, with attribution | Copernicus Land Monitoring Service, EEA |
| ESA WorldCover v200 | `ESA/WorldCover/v200` (`Map`) | 10 m | 2021 | `lulc` (11 classes) | CC BY 4.0 | Zanaga et al. 2022 |
| Copernicus DEM GLO-30 | `COPERNICUS/DEM/GLO30_2024_1` (`DEM`) | 30 m | 2011–2015 | `dem`, slope classes | Copernicus DEM licence, with attribution | ESA 2022 |
| MODIS NDVI | `MODIS/061/MOD13Q1` (`NDVI`, scale 0.0001) | 250 m | 16 days, 2000– | `ndvi` (monthly, its own period 2001–2020) | NASA: no restrictions | Didan 2021 |
| Global canopy height 2020 | `users/nlang/ETH_GlobalCanopyHeight_2020_10m_v1` (`b1`) | 10 m | 2020 | `canopy_height` (m) | CC BY 4.0 | Lang et al. 2023 |

Precipitation and ET0 of TerraClimate are coarse (about 4.6 km): at 100 m, every pixel of the same cell gets the same
value. In mountains, where precipitation changes with elevation within a cell, prefer a local product (e.g. the
interpolated climate of the REDIAM in Andalucía) given as files.

Other variables of the catalog of MonitorEO can replace them, for example precipitation of CHIRPS (daily, ~5.5 km, 1981–,
Funk et al. 2015) or ERA5-Land (hourly or monthly, ~11 km, 1950–, Muñoz-Sabater et al. 2021).

## Local files (not in Earth Engine)

| Data | Used for | Where | Citation |
|---|---|---|---|
| Hydrologic soil groups of the 5.2-IC | `soil_group` (1–4, groups A–D) | The map of the Instrucción 5.2-IC (Fig. 2.7), digitised, or derived from soil maps | Ministerio de Fomento 2016 |
| HYSOGs250m | `soil_group` (USDA groups; dual groups A/D… need a mapping) | ORNL DAAC | Ross et al. 2018 |
| SoilGrids 2.0 | `pawc` (from water content at field capacity and wilting point, over the root zone) | ISRIC | Poggio et al. 2021 |
| Depth to bedrock | `depth_to_root_rest_layer` (cm × 10 = mm) | Shangguan et al. 2017 | Shangguan et al. 2017 |
| Watersheds of gauges in natural regime | `watersheds`, `aoi` (field `ws_id`) | Gauges of the ROEA (CEDEX), delineated on the DEM | CEDEX, Anuario de aforos |
| Days with rain per month | `rain_events` table | AEMET OpenData climatologies (number of days with ≥ 0.1 mm) | AEMET |
| Crop data of InVEST | `percentile_yield`, `climate_bin`, `observed_yield`, `crop_nutrient` | The sample data of InVEST (downloaded apart; check their licence before sharing them) | Monfreda et al. 2008 |

## Tables shipped with ecoser

See [Parameter tables](Parameter-tables): Table 2.3 of the 5.2-IC (P0i), the crosswalk of CORINE to its land uses, the
Kc of FAO-56 (Tables 11 and 12) and the method of Kc by CORINE class.

## References

- Abatzoglou, J. T., Dobrowski, S. Z., Parks, S. A., & Hegewisch, K. C. (2018). TerraClimate, a high-resolution global
  dataset of monthly climate and climatic water balance from 1958–2015. *Scientific Data*, 5, 170191.
  https://doi.org/10.1038/sdata.2017.191
- Didan, K. (2021). *MODIS/Terra Vegetation Indices 16-Day L3 Global 250m SIN Grid V061*. NASA EOSDIS Land Processes
  DAAC. https://doi.org/10.5067/MODIS/MOD13Q1.061
- European Space Agency (2022). *Copernicus DEM*. https://doi.org/10.5270/ESA-c5d3d65
- Funk, C., et al. (2015). The climate hazards infrared precipitation with stations—a new environmental record for
  monitoring extremes. *Scientific Data*, 2, 150066. https://doi.org/10.1038/sdata.2015.66
- Lang, N., Jetz, W., Schindler, K., & Wegner, J. D. (2023). A high-resolution canopy height model of the Earth.
  *Nature Ecology & Evolution*, 7, 1778–1789. https://doi.org/10.1038/s41559-023-02206-6
- Monfreda, C., Ramankutty, N., & Foley, J. A. (2008). Farming the planet: 2. Geographic distribution of crop areas,
  yields, physiological types, and net primary production in the year 2000. *Global Biogeochemical Cycles*, 22,
  GB1022. https://doi.org/10.1029/2007GB002947
- Muñoz-Sabater, J., et al. (2021). ERA5-Land: a state-of-the-art global reanalysis dataset for land applications.
  *Earth System Science Data*, 13, 4349–4383. https://doi.org/10.5194/essd-13-4349-2021
- Poggio, L., et al. (2021). SoilGrids 2.0: producing soil information for the globe with quantified spatial
  uncertainty. *SOIL*, 7, 217–240. https://doi.org/10.5194/soil-7-217-2021
- Ross, C. W., et al. (2018). HYSOGs250m, global gridded hydrologic soil groups for curve-number-based runoff modeling.
  *Scientific Data*, 5, 180091. https://doi.org/10.1038/sdata.2018.91 (data: https://doi.org/10.3334/ORNLDAAC/1566)
- Shangguan, W., Hengl, T., Mendes de Jesus, J., Yuan, H., & Dai, Y. (2017). Mapping the global depth to bedrock for
  land surface modeling. *Journal of Advances in Modeling Earth Systems*, 9, 65–88. https://doi.org/10.1002/2016MS000686
- Zanaga, D., et al. (2022). *ESA WorldCover 10 m 2021 v200*. Zenodo. https://doi.org/10.5281/zenodo.7254221
- Copernicus Land Monitoring Service. *CORINE Land Cover 2018*. European Environment Agency.
  https://land.copernicus.eu/en/products/corine-land-cover
- Ministerio de Fomento (2016). Orden FOM/298/2016, norma 5.2-IC drenaje superficial. *BOE*, 60, 18882–19023.
  https://www.boe.es/eli/es/o/2016/02/15/fom298
