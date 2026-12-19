# Models

ecoser runs the models of `natcap.invest` 3.21 through its Python API: Annual Water Yield, Seasonal Water Yield,
Carbon and Crop Production. Each model module of ecoser
(`src/ecoser/models/`) lists the inputs of the model with their unit, its parameter tables and its parameters.

## Annual Water Yield

The mean annual water yield, precipitation minus actual evapotranspiration, with the actual evapotranspiration from
the Budyko curve of Fu as in Zhang et al. (2004): ω = Z · AWC / P + 1.25 (at most 5), with AWC = min(root depth, depth
to the root restricting layer) · PAWC.

| Input | Unit | Source in the pilot |
|---|---|---|
| `precipitation` | mm (mean annual total) | TerraClimate `pr` |
| `eto` | mm (mean annual total) | TerraClimate `pet` |
| `lulc` | class codes | ESA WorldCover (`categorical: true`) |
| `pawc` | 1 (fraction) | SoilGrids 2.0, over the root zone |
| `depth_to_root_rest_layer` | mm | Depth to bedrock (Shangguan et al. 2017) |
| `watersheds` | vector, field `ws_id` | Watersheds of gauges in natural regime |

How to read it: the model has no change of storage, so it only holds for **multi-year means** and is meant to be
read **aggregated by watershed**, not pixel by pixel. Z (the seasonality constant) is calibrated against gauges with a
leave-one-watershed-out cross-validation; with few gauges it may not be identifiable, and the results should be read
as relative.

## Seasonal Water Yield

The monthly water balance of each pixel: quickflow from the curve number method (SCS, USDA NRCS) with the rain events
of each month, actual evapotranspiration limited by Kc · ET0 and by the water available, local recharge as the rest,
and baseflow as the recharge that reaches the streams along the flow paths of the DEM (Guswa et al. 2014; Hamel et al.
2020).

| Input | Unit | Source in the pilot |
|---|---|---|
| `precipitation` | mm per month (twelve rasters) | TerraClimate `pr`: the mean of each calendar month over the period |
| `eto` | mm per month (twelve rasters) | TerraClimate `pet` |
| `lulc` | class codes | ESA WorldCover (`categorical: true`) |
| `dem` | m | Copernicus DEM GLO-30 |
| `soil_group` | class codes 1–4 (groups A–D) | HYSOGs250m (Ross et al. 2018) or the soils of the Instrucción 5.2-IC |
| `aoi` | vector | Whole watersheds of gauges in natural regime |

Tables: `biophysical` (`cn_a` … `cn_d` and `kc_1` … `kc_12` for each class; CN can come from the runoff threshold P0
of Témez with `prep.cn_from_p0`) and `rain_events` (days with rain per month). Parameters, all required, with no
default: `threshold_flow_accumulation` (pixels), `alpha_m`, `beta_i`, `gamma` and `flow_dir_algorithm` (`D8` or
`MFD`). The user guide of InVEST starts from `alpha_m: 1/12`, `beta_i: 1` and `gamma: 1`.

A monthly input from Earth Engine becomes twelve variables of monitoreo, one per calendar month (season `MM-01` to the
last day of the month, `temporal: annual`, `metric: sum`, `interannual: mean`), and ecoser writes the table month →
raster that InVEST reads. A local monthly input is a CSV with the columns `month` and `path`, given as `{file: ...}`.

How to read it: like Annual Water Yield, a model of catchments. Its monthly baseflow is the annual baseflow divided
evenly among the months, so only the quickflow has a monthly pattern. The area must hold whole watersheds, because the
routing needs every pixel upstream. Calibrate the parameters against gauged baseflow (e.g. the baseflow index of the
ROEA gauges) with a leave-one-watershed-out cross-validation: with few gauges and four parameters, overfitting is
likely.

## Carbon

The carbon stored as the sum of four pools per land cover class (t ha⁻¹: above ground, below ground, soil, dead
matter) and, with a second land cover map, its change. The map of carbon holds one value per class, so it is coarser
than the biomass and soil maps the table comes from: the model is meant for scenarios of change, not as a carbon map. ecoser builds the pools per stratum (class × ecoregion) from
biomass and soil maps, with their sources in the table. InVEST applies the change of the soil and dead pools at once,
which the results must say.

## Crop Production

The production of each crop from its area and observed yields (the percentile model). Each crop of the land cover map
takes one code, linked to the crop names of InVEST in its table.

## Other models

Every other model of InVEST can be added when its data allow it: a model needs its inputs (from MonitorEO or local
files) and its parameter tables with sources. See the proposal of the project for what each one needs.

## References

- Zhang, L., Hickel, K., Dawes, W. R., Chiew, F. H. S., Western, A. W., & Briggs, P. R. (2004). A rational function
  approach for estimating mean annual evapotranspiration. *Water Resources Research*, 40, W02502.
  https://doi.org/10.1029/2003WR002710
- Donohue, R. J., Roderick, M. L., & McVicar, T. R. (2012). Roots, storms and soil pores: Incorporating key
  ecohydrological processes into Budyko's hydrological model. *Journal of Hydrology*, 436–437, 35–50.
  https://doi.org/10.1016/j.jhydrol.2012.02.033
- Guswa, A. J., Brauman, K. A., Brown, C., Hamel, P., Keeler, B. L., & Sayre, S. S. (2014). Ecosystem services:
  Challenges and opportunities for hydrologic modeling to support decision making. *Water Resources Research*, 50,
  4535–4544. https://doi.org/10.1002/2014WR015497
- Hamel, P., Valencia, J., Schmitt, R., Shrestha, M., Piman, T., Sharp, R. P., Francesconi, W., & Guswa, A. J. (2020).
  Modeling seasonal water yield for landscape management: Applications in Peru and Myanmar. *Journal of Environmental
  Management*, 270, 110792. https://doi.org/10.1016/j.jenvman.2020.110792
- Ross, C. W., Prihodko, L., Anchang, J., Kumar, S., Ji, W., & Hanan, N. P. (2018). HYSOGs250m, global gridded
  hydrologic soil groups for curve-number-based runoff modeling. *Scientific Data*, 5, 180091.
  https://doi.org/10.1038/sdata.2018.91
- Natural Capital Alliance. InVEST: its user guide and software. https://naturalcapitalalliance.stanford.edu/software/invest
