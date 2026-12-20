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

**Tables of InVEST.** A table of yours as InVEST reads it (e.g. from a project of the InVEST Workbench or its sample
data) is accepted as it is: its column names in any case (`LULC_veg`, `Kc`), separated by commas, semicolons or tabs, with
or without the BOM that Excel writes, and other columns (a description) and empty rows ignored. A Kc table of yours behind a curve-number table built by ecoser is accepted the same way. Without `source` and `scope`, or with
rows without a source, it **runs with a warning** (in the panel *Check* of the app, in `ecoser check` and in the log
and `ecoser_run.json` of the run): its results cannot be traced to their values until you add where they come from.
The tables of ecoser itself must have them on every row.

| Template | Model | Planned sources |
|---|---|---|
| `awy_biophysical_plantilla.csv` | Annual Water Yield | Mean annual Kc (FAO-56, Allen et al. 1998); root depth by biome (Schenk & Jackson 2002) |
| `carbon_pools_plantilla.csv` | Carbon | ESA CCI Biomass by stratum (Santoro et al. 2021); IPCC 2019 root:shoot ratios; SoilGrids 2.0 `ocs` (Poggio et al. 2021) |
| `crop_landcover_plantilla.csv` | Crop Production | Legend of EUCROPMAP (d'Andrimont et al. 2021) or SIGPAC → crop names of InVEST |
| `swy_kc_clc_plantilla.csv` | Seasonal Water Yield | Monthly Kc by class of CORINE (FAO-56, without water stress), for the table that ecoser builds with `cn: 52ic` or `cn: raster` |

Tables from official sources, shipped with ecoser:

| Table | What it is |
|---|---|
| `norma_52ic_tabla23.csv` | Table 2.3 of the Instrucción 5.2-IC (Orden FOM/298/2016, BOE-A-2016-2405, pp. 18906–18910): initial runoff threshold P0i (mm) by land use (CLC2000 for Spain, level 5), practice, slope and soil group A–D. 176 rows checked against the BOE; a test keeps their hash. |
| `tr55_tabla22.csv` | The curve numbers by hydrologic soil group A–D (average runoff condition, Ia = 0.2 S) of the covers of TR-55 Table 2-2a–d that ecoser uses (USDA SCS 1986, 210-VI-TR-55, pp. 2-5 to 2-8). |
| `sj2002_tabla4.csv` | The rooting depths D50 and D95 (cm) of the vegetation types of Schenk & Jackson (2002), *Ecological Monographs* 72: 311–328, Table 4. |
| `ipcc2006_tabla22.csv` | The Tier 1 litter carbon of mature forests (t C ha⁻¹) by climate, broadleaf deciduous and needleleaf evergreen, of IPCC (2006), Vol. 4, Ch. 2, Table 2.2; dead wood not available. |
| `worldcover_tr55.csv`, `resolve_sj2002.csv`, `worldcover_kc.csv` | Crosswalks of ecoser: each class of ESA WorldCover to a cover of TR-55 (with a note of what it assumes); the vegetation type of Schenk & Jackson of the woody and herbaceous classes in each biome of RESOLVE; the method of Kc of each class of WorldCover. |
| `clc_52ic.csv` | Crosswalk of the 44 classes of CORINE level 3 to one land use of Table 2.3, with notes (see [Models](Models#curve-numbers-of-the-spanish-norm-52-ic)). |

Published tables are listed in `tablas.json` with their SHA-256; `ecoser tables` checks them, so that a result can
name the exact table it used.

## References

- Ministerio de Fomento (2016). Orden FOM/298/2016, de 15 de febrero, por la que se aprueba la norma 5.2-IC drenaje
  superficial de la Instrucción de Carreteras. *Boletín Oficial del Estado*, 60, 18882–19023.
  https://www.boe.es/eli/es/o/2016/02/15/fom298
- Témez, J. R. (1987). *Cálculo hidrometeorológico de caudales máximos en pequeñas cuencas naturales*. MOPU, Dirección
  General de Carreteras.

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
