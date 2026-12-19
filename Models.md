# Models

ecoser runs the models of `natcap.invest` 3.21 through its Python API. Each model module of ecoser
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

## Carbon

The carbon stored as the sum of four pools per land cover class (t ha⁻¹: above ground, below ground, soil, dead
matter) and, with a second land cover map, its change. ecoser builds the pools per stratum (class × ecoregion) from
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
- Natural Capital Alliance. InVEST: its user guide and software. https://naturalcapitalalliance.stanford.edu/software/invest
