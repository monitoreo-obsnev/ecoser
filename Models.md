# Models

ecoser runs the models of `natcap.invest` 3.21 through its Python API: Annual Water Yield, Seasonal Water Yield,
Carbon and Crop Production. Each model module of ecoser
(`src/ecoser/models/`) lists the inputs of the model with their unit, its parameter tables and its parameters. How
ecoser prepares the inputs is in [Methods](Methods), every parameter in [Parameters](Parameters), the data in
[Data sources](Data-sources), and what the models cannot say in [Limitations](Limitations).

## Annual Water Yield

The mean annual water yield, precipitation minus actual evapotranspiration, with the actual evapotranspiration from
the Budyko curve of Fu as in Zhang et al. (2004): ω = Z · AWC / P + 1.25 (at most 5), with AWC = min(root depth, depth
to the root restricting layer) · PAWC.

| Input | Unit | Source in the pilot |
|---|---|---|
| `precipitation` | mm (mean annual total) | TerraClimate `pr` |
| `eto` | mm (mean annual total) | TerraClimate `pet` |
| `lulc` | class codes | ESA WorldCover or CORINE Land Cover 2018 (`categorical: true`) |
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
| `lulc` | class codes | ESA WorldCover or CORINE Land Cover 2018 (`categorical: true`) |
| `dem` | m | Copernicus DEM GLO-30 |
| `soil_group` | class codes 1–4 (groups A–D) | HYSOGs250m (Ross et al. 2018) or the soils of the Instrucción 5.2-IC |
| `cn`, `p0` (optional) | 1; mm | a raster of curve numbers or of the runoff threshold P0 |
| `aoi` | vector | Whole watersheds of gauges in natural regime |
| `ndvi` (optional) | 1, monthly | MODIS MOD13Q1, for the Kc of natural vegetation with `kc: fao56` |
| `canopy_height` (optional) | m | Global canopy height 2020 (Lang et al. 2023), for `kc: fao56` |

Tables: `biophysical` (`cn_a` … `cn_d` and `kc_1` … `kc_12` for each class) and `rain_events` (days with rain per
month). Parameters, all required, with no
default: `threshold_flow_accumulation` (pixels), `alpha_m`, `beta_i`, `gamma` and `flow_dir_algorithm` (`D8` or
`MFD`). The user guide of InVEST starts from `alpha_m: 1/12`, `beta_i: 1` and `gamma: 1`.

A monthly input from Earth Engine becomes twelve variables of monitoreo, one per calendar month (season `MM-01` to the
last day of the month, `temporal: annual`, `metric: sum`, `interannual: mean`), and ecoser writes the table month →
raster that InVEST reads. A local monthly input is a CSV with the columns `month` and `path`, given as `{file: ...}`.

### Curve numbers of the Spanish norm 5.2-IC

Instead of a file, the table `biophysical` can be built by ecoser:

```yaml
inputs:
  lulc: {image: COPERNICUS/CORINE/V20/100m/2018, band: landcover, categorical: true}
tables:
  biophysical: {cn: 52ic, kc: my_kc_by_corine_class.csv, practice: mean, formula: exact}
parameters:
  alpha_m: precipitation
```

- **CN from Table 2.3 of the Instrucción 5.2-IC** (Orden FOM/298/2016, BOE-A-2016-2405): the initial runoff threshold
  P0i (mm) by land use of CORINE Land Cover, slope (≥ 3 % or < 3 %) and soil group A–D, transcribed in
  `tablas/norma_52ic_tabla23.csv` (176 rows). The table uses the level-5 codes of CLC2000 for Spain, and Earth Engine
  has the 44 classes of level 3: `tablas/clc_52ic.csv` picks one land use for each class, with a note where the choice
  loses detail (irrigated or dryland, cereals or vegetables, coastal beaches or inland ramblas). Give
  `crosswalk: my_file.csv` (same columns) to change it.
- **Slope.** ecoser splits each class by the slope of the DEM of the recipe: lucode = CLC code × 10 + 1 for ≥ 3 %, + 0
  for < 3 %. At a pixel of 100 m the slope is lower than on the ground, so some land falls into < 3 % (less runoff).
- **Practice** (`practice`) of tilled land at ≥ 3 %: `R` (along the slope), `N` (along the contour) or `mean` of both
  when it is not known.
- **P0 → CN** (`formula`): `exact`, CN = 5080 / (50.8 + P0), the SCS relation with Ia = 0.2 S in mm, or `temez`,
  CN = 5000 / (50 + P0) (Témez 1987). They differ by at most 0.4 CN.
- **β.** The norm multiplies P0i by a regional factor β (P0 = P0i · β; Table 2.5 and Fig. 2.9), calibrated on flood
  peaks and most often above 1. By default ecoser keeps P0i (β = 1). That is not neutral: P0 is lower and CN higher,
  so quickflow is overestimated and recharge and baseflow underestimated. `beta:` applies the βm of the region (without
  the factor of the return period F_T); cite its source with the results.
- **Soil groups** are those of the norm (Table 2.4, Fig. 2.7). The USDA groups of HYSOGs250m are close but not the
  same, and their dual groups (A/D …) need a mapping.
- **Kc**: `kc: fao56` takes the Kc of FAO-56, the crop curves for agricultural classes and the Kc of each pixel from
  its cover (NDVI of each month) and height for natural vegetation (see [Methods](Methods#32-crop-coefficients-of-fao-56-kc-fao56));
  or give your table by class of CORINE (`lucode` = level-3 code, `kc_1` … `kc_12`, `source`, `doi`, `scope`;
  template `swy_kc_clc_plantilla.csv`). Both are Kc without water stress, as SWY limits AET itself.

Every row of the table that ecoser writes (`inputs/biophysical_52ic.csv` in the workspace) says where its CN and Kc
come from.

**A raster of CN or P0** (e.g. the P0 map of MITECO or a CN map of REDIAM) replaces Table 2.3: add the input `cn` or
`p0` and give `biophysical: {cn: raster, kc: ..., formula: exact}` (`formula` only for P0). ecoser codes each pixel as
class × 1000 + CN (rounded) and writes a row for each pair, with the Kc of its class. The raster already holds the
soil, so the four CN columns are the same.

**Monthly alpha.** With `alpha_m: precipitation`, ecoser writes the table of InVEST with alpha_m = P(m−1) / P(year),
from the mean of each monthly precipitation raster over the area, as the user guide suggests for strongly seasonal
climates. It assumes that recharge follows rain with a lag of a month. Where snow stores the winter water (e.g. Sierra
Nevada) it gives summer almost no recharge, the opposite of a baseflow fed by the thaw. SWY has no snow, so leave such
watersheds out of the calibration.

With `kc: fao56` (monthly NDVI of MODIS and the canopy height of ETH), the same test gave monthly mean Kc of 0.70–0.86,
baseflow 86 mm/year and AET 524 mm/year. A test in Sierra Nevada (CORINE 2018, soil group B everywhere, Kc for tests
only) gave, against the WorldCover test
with CN of TR-55: mean CN 64.5 vs 67.4, quickflow 30 vs 35 mm/year, baseflow 70 vs 48 mm/year (monthly alpha moves
recharge to the rainy months). These are checks of the pipeline, not results.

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
