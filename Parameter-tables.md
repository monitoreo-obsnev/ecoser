# Parameter tables

Each table is a CSV with the columns that InVEST reads and, on every row:

| Column | What it is |
|---|---|
| `source` | Where the values come from (a citation). Required. |
| `doi` | The DOI of the source, when there is one. |
| `scope` | Where the values hold (region, biome, period). Required. |
| `<column>_min`, `<column>_max` | Optional: the range of a value, for the uncertainty analysis (Monte Carlo). |

`lucode` is an integer and unique. Values are numbers within their range. The templates `*_plantilla.csv` have only
the header: **there are no default values without a source**. ecoser passes to InVEST only the columns it reads.

| Template | Model | Planned sources |
|---|---|---|
| `awy_biophysical_plantilla.csv` | Annual Water Yield | Mean annual Kc (FAO-56, Allen et al. 1998); root depth by biome (Schenk & Jackson 2002) |
| `carbon_pools_plantilla.csv` | Carbon | ESA CCI Biomass by stratum (Santoro et al. 2021); IPCC 2019 root:shoot ratios; SoilGrids 2.0 `ocs` (Poggio et al. 2021) |
| `crop_landcover_plantilla.csv` | Crop Production | Legend of EUCROPMAP (d'Andrimont et al. 2021) or SIGPAC → crop names of InVEST |

Published tables are listed in `tablas.json` with their SHA-256; `ecoser tables` checks them, so that a result can
name the exact table it used.

## References

- Allen, R. G., Pereira, L. S., Raes, D., & Smith, M. (1998). *Crop evapotranspiration* (FAO Irrigation and Drainage
  Paper 56). FAO.
- Schenk, H. J., & Jackson, R. B. (2002). The global biogeography of roots. *Ecological Monographs*, 72(3), 311–328.
  https://doi.org/10.1890/0012-9615(2002)072[0311:TGBOR]2.0.CO;2
- Santoro, M., et al. (2021). The global forest above-ground biomass pool for 2010 estimated from high-resolution
  satellite observations. *Earth System Science Data*, 13, 3927–3950. https://doi.org/10.5194/essd-13-3927-2021
- Poggio, L., et al. (2021). SoilGrids 2.0: producing soil information for the globe with quantified spatial
  uncertainty. *SOIL*, 7, 217–240. https://doi.org/10.5194/soil-7-217-2021
- d'Andrimont, R., et al. (2021). From parcel to continental scale – A first European crop type map based on Sentinel-1
  and LUCAS Copernicus in-situ observations. *Remote Sensing of Environment*, 266, 112708.
  https://doi.org/10.1016/j.rse.2021.112708
