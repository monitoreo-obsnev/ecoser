# Parameters

What every parameter of a recipe is, its unit, how to set it and where its value should come from. The rule of
ecoser: **no value without a source**. A parameter that cannot be measured is calibrated against observations, and
then reported as calibrated, with how.

In the app, each parameter of a model has a short explanation in its help (the ⓘ next to it). The options of the
tables that ecoser builds (`practice`, `formula`, `beta`, `ndvi_soil`, `u2`…) are set in the tab *Recipe (YAML)*.

## Parameters of the models

### Annual Water Yield

| Parameter | Unit | What it is | How to set it |
|---|---|---|---|
| `seasonality_constant` (Z) | 1 | The shape of the Budyko curve: ω = Z · AWC / P + 1.25, capped at 5. Higher Z, more evapotranspiration and less water yield for the same climate and soil. | Calibrate it against the mean annual flow of gauged watersheds (leave one watershed out). A first guess: Z ≈ 0.2 N, N the number of rain events per year (Donohue et al. 2012). The user guide of InVEST quotes values of 1 to 30. |

### Seasonal Water Yield

All are required: ecoser has no default.

| Parameter | Unit | What it is | How to set it |
|---|---|---|---|
| `threshold_flow_accumulation` | 1 (pixels) | How many pixels must drain into a pixel for it to be a stream. Streams take no recharge and end the flow paths of the baseflow. | The value that reproduces the mapped streams (e.g. the network of the hydrographic confederation) at the pixel of the recipe: 1000 pixels of 100 m is 10 km². |
| `alpha_m` | 1 | The share of the annual recharge from upslope that is available in month m, for evapotranspiration downslope: AET = min(PET, P − QF + α_m β_i L_upslope). It does not split the baseflow into months. `1/12` spreads it evenly; `precipitation` uses P(m−1) / P(year) (see [Methods](Methods#33-monthly-alpha)). | `1/12` is the starting value of the user guide; `precipitation` for strongly seasonal rain without snow. |
| `beta_i` | 1 (0–1) | The share of the water that arrives from upslope (the upslope subsidy) that is available for evapotranspiration downslope. | Starting value 1 (user guide); calibrate it against the baseflow index of gauges. |
| `gamma` | 1 (0–1) | The share of the recharge of a pixel available to the pixels downslope. | Starting value 1 (user guide); calibrate it. |
| `flow_dir_algorithm` | – | `D8` routes all the water of a pixel to one neighbour; `MFD` (multiple flow direction) shares it among the lower neighbours by slope. | `MFD` on hillslopes; `D8` for comparison with older runs. |

With four parameters and a few gauges, calibrating all of them overfits: fix `beta_i` and `gamma` at 1 unless the
gauges are many, and validate on watersheds left out of the calibration.

### Carbon and Crop Production

No scalar parameters: everything is in their tables.

## Options of the tables that ecoser builds

For Seasonal Water Yield, `tables: biophysical: {...}` builds the biophysical table (see [Methods](Methods)).

| Option | Values | What it does |
|---|---|---|
| `cn` | `52ic`, `raster` | Curve numbers from Table 2.3 of the Spanish norm 5.2-IC by CORINE class, slope and soil group; or from a raster of CN (input `cn`) or of P0 (input `p0`). |
| `kc` | `fao56`, or a CSV | Monthly Kc from FAO-56 (crops by class, natural vegetation by pixel), or your table of Kc by CORINE class (`lucode`, `kc_1`…`kc_12`, `source`, `doi`, `scope`). |
| `practice` | `R`, `N`, `mean` | Tillage of arable land at ≥ 3 % in Table 2.3: along the slope (R), along the contour (N), or the mean of both when it is not known. |
| `formula` | `exact`, `temez` | P0 (mm) to CN: 5080 / (50.8 + P0), the SCS relation with Ia = 0.2 S, or 5000 / (50 + P0) (Témez 1987). They differ by at most 0.4 CN. |
| `beta` | number > 0 | The regional factor βm of the 5.2-IC (Table 2.5): P0 = P0i · β. Without it β = 1, which **overestimates quickflow and underestimates recharge** (β of the norm is mostly above 1). Cite its region. |
| `crosswalk` | a CSV | Your crosswalk of CORINE level 3 to the land uses of Table 2.3, instead of `clc_52ic.csv`. |
| `ndvi_soil`, `ndvi_veg` | number, or `pNN` | NDVI of bare soil and of full cover for fc. `p2` and `p98` are the 2nd and 98th percentiles of the positive NDVI of natural vegetation in the area. A number needs its source. |
| `kc_min` | 0–0.3 | Kc of bare soil (FAO-56: 0.15–0.20; default 0.15). |
| `ke` | 0–0.2 | Evaporation of the soil added to Kcb (FAO-56: 0.05–0.10; default 0.05). |
| `u2`, `rhmin` | m s⁻¹ (1–6); % (20–80) | Wind speed at 2 m and minimum relative humidity of the mid-season, to adjust Kc to the climate (FAO-56 Eq. 62, 100). Give both, with their source (e.g. the stations of AEMET or of the RIA of Andalucía). Without them, Kc are those of a subhumid climate: biased low in dry summers. |
| `rl`, `tmean` | s m⁻¹ (50–2000); °C | Mean leaf resistance and mean temperature, for Fr (FAO-56 Eq. 102), the reduction of Kc of vegetation with strong stomatal control (≈ 420 s m⁻¹ for olive trees). Without them Fr = 1: Kc of Mediterranean woody vegetation too high. |

## Columns of the parameter tables

Every table has, on every row, `source` (required), `doi` and `scope` (required), and optionally `<column>_min` and
`<column>_max` for the uncertainty analysis (see [Parameter tables](Parameter-tables)).

| Model | Table | Column | Unit | What it is |
|---|---|---|---|---|
| Annual Water Yield | `biophysical` | `lucode` | – | Code of the class in the land cover map. |
| | | `lulc_veg` | – | 1 if the class is vegetated (AET from the Budyko curve), 0 if not (AET = min(Kc · ET0, P)). |
| | | `root_depth` | mm | Depth where 95 % of the roots are (e.g. Schenk & Jackson 2002). |
| | | `kc` | 1 | Mean annual crop coefficient. |
| Seasonal Water Yield | `biophysical` | `lucode` | – | Code of the class. |
| | | `cn_a` … `cn_d` | 1 | Curve number for hydrologic soil groups A to D (0–100). |
| | | `kc_1` … `kc_12` | 1 | Crop coefficient of each month, without water stress. |
| | `rain_events` | `month`, `events` | –, 1 | Number of days with rain (≥ 0.1 mm) in each month, e.g. from the climatology of AEMET. |
| Carbon | `carbon_pools` | `c_above`, `c_below`, `c_soil`, `c_dead` | t ha⁻¹ (Mg ha⁻¹) of carbon | Carbon in each pool of each class: above-ground biomass, roots, soil organic carbon (usually to 30 cm), dead wood and litter. |
| Crop Production | `landcover_to_crop` | `crop_name`, `lucode` | – | The crop of InVEST (its name in the crop data of the Natural Capital Alliance) of each land cover code. |

Every value of a table of carbon of biomass is carbon, not dry matter: multiply dry biomass by its carbon fraction
(0.47 for wood, IPCC 2006 Guidelines, Volume 4, Table 4.3) and cite it.

## References

- Allen, R. G., Pereira, L. S., Raes, D., & Smith, M. (1998). *Crop evapotranspiration* (FAO Irrigation and Drainage
  Paper 56). FAO. https://www.fao.org/4/x0490e/x0490e00.htm
- Donohue, R. J., Roderick, M. L., & McVicar, T. R. (2012). Roots, storms and soil pores: Incorporating key
  ecohydrological processes into Budyko's hydrological model. *Journal of Hydrology*, 436–437, 35–50.
  https://doi.org/10.1016/j.jhydrol.2012.02.033
- Ministerio de Fomento (2016). Orden FOM/298/2016, norma 5.2-IC drenaje superficial. *BOE*, 60, 18882–19023.
  https://www.boe.es/eli/es/o/2016/02/15/fom298
- Schenk, H. J., & Jackson, R. B. (2002). The global biogeography of roots. *Ecological Monographs*, 72(3), 311–328.
  https://doi.org/10.1890/0012-9615(2002)072[0311:TGBOR]2.0.CO;2
- Témez, J. R. (1987). *Cálculo hidrometeorológico de caudales máximos en pequeñas cuencas naturales*. MOPU.
- Natural Capital Alliance. *InVEST user's guide*. https://naturalcapitalalliance.stanford.edu/software/invest
