# Methods

How ecoser turns a recipe into the inputs of a model of InVEST. Every step is in the code of ecoser
(`src/ecoser/`), and every run keeps what it used: the recipe as it ran, the inputs as InVEST read them
(`workspace/inputs/`) and the versions and arguments (`ecoser_run.json`).

## 1. Download on one grid

Each input that is not a local file becomes a variable of a recipe of MonitorEO (`monitoreo.recipe`), downloaded as a
GeoTIFF on **one grid**: the CRS and pixel size of the recipe, over the rectangle of the study area. InVEST needs every
raster in the same projection; ecoser asks for a projected CRS in metres (e.g. EPSG:25830) and refuses `auto`.

- **Continuous variables** (precipitation, ET0, NDVI, DEM) are resampled by Earth Engine to the grid; a variable that
  changes in time is aggregated with `metric` (mean, sum…) by `temporal` step (e.g. each year) and then across years
  with `interannual` (e.g. the mean of the annual totals over `period`).
- **Maps of classes** (`categorical: true`: land cover, soil groups) are never interpolated nor averaged: on pixels
  bigger than those of the layer, each pixel takes its majority class (mode).
- **Monthly inputs** of Seasonal Water Yield become twelve variables, one per calendar month (season `MM-01` to the
  last day of the month): with `metric: sum, temporal: annual, interannual: mean`, the mean total of each month over the
  period.

On the command line, Earth Engine computes with the project of the recipe (or `EE_PROJECT`) or, without one, with the
shared account of MonitorEO. In the app, with the account chosen in its sidebar. A recipe of local files alone does not use Earth Engine.

## 2. Local preparation

- Rasters of classes are written as integer codes (`prep.raster_codes`), with a NoData that is not a class.
- Vectors are reprojected to the CRS of the recipe (GeoPackage).
- **Mask of the study area.** When the area is a vector file, every raster gets NoData outside its outline (the grid
  of MonitorEO covers its rectangle), so totals and means of InVEST count only the study area. When the area is a region
  of MonitorEO (e.g. a protected area by its WDPA id), the inputs cover its rectangle and the log says so.
- Local rasters keep their own grid. They must be in the CRS of the recipe; InVEST then aligns every raster to one
  grid itself (resampling them), so give local rasters on the grid of the recipe to know what is done to them. Where
  ecoser combines rasters itself (the CN, P0, NDVI and canopy height rasters of the tables it builds for Seasonal Water
  Yield), it checks that they are on the grid of the land cover and stops if they are not.

## 3. Tables that ecoser builds (Seasonal Water Yield)

The `biophysical` table of Seasonal Water Yield (curve numbers and monthly Kc for each class) can be built by ecoser:
`biophysical: {cn: 52ic | raster, kc: fao56 | <file>, ...}`. The workspace keeps the table it wrote
(`inputs/biophysical_*.csv`), each row with its source.

### 3.1 Curve number from the Spanish norm 5.2-IC

See [Models](Models#curve-numbers-of-the-spanish-norm-52-ic): P0i of Table 2.3 by CORINE class, slope (≥ 3 % or < 3 %
from the DEM of the recipe) and soil group; CN = 5080 / (50.8 + P0) (`formula: exact`) or 5000 / (50 + P0) (`temez`);
optional regional factor β. With `cn: raster`, a map of CN or P0 replaces Table 2.3.

### 3.2 Crop coefficients of FAO-56 (`kc: fao56`)

Seasonal Water Yield limits actual evapotranspiration by Kc · ET0 and by the water available, so it needs **Kc without
water stress**. ecoser takes them from FAO-56 (Allen et al. 1998), by one of two methods for each CORINE class
(`tablas/clc_kc.csv`):

**Crops** (arable land, rice, vineyards, fruit trees, olive groves, heterogeneous agriculture, wetlands, water). The
segmented curve of FAO-56 (Fig. 25): Kc ini during the initial stage, a straight line to Kc mid during development,
Kc mid, and a line to Kc end during the late season, with the stage lengths and planting dates of Table 11 for
Mediterranean climates and the Kc of Table 12 (`tablas/fao56_kc.csv`). The monthly Kc is the mean of the daily curve
over each month. A class with several crops (e.g. 212, maize and cotton) takes their mean, month by month.

- Outside the growing period: Kc 0.20 (bare dry soil or dead cover) from May to September, and 0.50 (actively growing
  ground cover, weeds, wet soil) in the other months (FAO-56 Table 12, footnote 18). The split by months is ecoser's,
  for the climate of Andalucía.
- **Olive groves** (223) take the monthly Kc measured in Spain by Pastor and Orgaz (1994), given by FAO-56 (Table 12,
  footnote 24): 0.50, 0.50, 0.65, 0.60, 0.55, 0.50, 0.45, 0.45, 0.55, 0.60, 0.65, 0.50 (January to December).
- Open water: 1.05.
- **Climate.** Table 12 holds for a subhumid climate (RHmin ≈ 45 %, u2 ≈ 2 m s⁻¹). With `u2` and `rhmin`, Kc mid and
  Kc end above 0.45 are adjusted with FAO-56 Eq. 62 and 65: Kc + [0.04 (u2 − 2) − 0.004 (RHmin − 45)] (h/3)^0.3,
  with u2 and RHmin within the ranges of validity of the equation (1–6 m s⁻¹, 20–80 %).

**Cover** (urban and other artificial land with vegetation, forests, shrubs, grasslands, sparse vegetation, burnt
areas, agroforestry). The Kc of each **pixel** from its fraction of ground cover fc and its height h (FAO-56 chapter 9):

    Kcb full = min(1.0 + 0.1 h, 1.20) + [0.04 (u2 − 2) − 0.004 (RHmin − 45)] (h / 3)^0.3        Eq. 100–101
    Kcb      = Kc min + (Fr · Kcb full − Kc min) · min(1, 2 fc, fc^(1 / (1 + h)))               Eq. 98, 102
    Kc       = Kcb + Ke

- **fc from NDVI** of each month (input `ndvi`, monthly): fc = ((NDVI − NDVI soil) / (NDVI veg − NDVI soil))², clipped
  to 0–1 (Carlson & Ripley 1997). NDVI soil and NDVI veg are numbers with a source, or percentiles `pNN` of the
  positive NDVI of the pixels of this method in the area (all months), analogous to the NDVI of bare soil and of
  dense vegetation of Gutman and Ignatov (1998), who took fixed global values and a linear relation; the example
  recipe uses p2 and p98. So Kc changes from month to month: green grasslands in spring, dry in
  summer, deciduous trees without leaves in winter.
- **h** from the input `canopy_height` (m), the same every month.
- Kc min = 0.15 (bare soil; FAO-56 gives 0.15–0.20), Ke = 0.05 (soil evaporation; FAO-56: Kc mid = Kcb mid + 0.05 to
  0.10), and fc_eff = fc (the sun overhead, as FAO-56 Table 12, footnote 21).
- **Fr** (Eq. 102), the reduction for vegetation with strong stomatal control (conifers, sclerophyllous shrubs), from
  the mean leaf resistance `rl` (s m⁻¹) and the mean temperature `tmean` (°C); Fr = 1 without them.
- A pixel whose NDVI or height is missing in a month takes the median Kc of that month among the pixels of its class
  (the log says how many).
- InVEST reads one row of twelve Kc per land cover code, so the Kc of the pixels of each class are grouped into at most
  98 sets of twelve values (rounded to 0.05; k-means where there are more): code = CORINE class × 100 + set, and
  × 100 + 99 for the pixels of a class whose Kc comes from the crop table. The log gives the root-mean-square error of
  the grouping (0.033 in the test of Sierra Nevada).

### 3.3 Monthly alpha

With `alpha_m: precipitation`, alpha_m = P(m − 1) / P(year), from the mean of each monthly precipitation raster over
the area (the user guide of InVEST suggests it for strongly seasonal climates). It assumes recharge follows rain with
a lag of one month: not where snow stores the winter water.

## 4. Checks and run

Before InVEST, ecoser checks the recipe (keys, required inputs and tables, units of monthly inputs, ranges), the
tables (columns, a source and a scope on every row, unique `lucode`, values in range) and the grid, and then runs the
validation of natcap.invest (`validate`). A run stops at the first problem with a message that says what to correct.
Then `execute` of the model runs on the computer of the user.

## References

- Allen, R. G., Pereira, L. S., Raes, D., & Smith, M. (1998). *Crop evapotranspiration: Guidelines for computing crop
  water requirements* (FAO Irrigation and Drainage Paper 56). FAO. https://www.fao.org/4/x0490e/x0490e00.htm
- Carlson, T. N., & Ripley, D. A. (1997). On the relation between NDVI, fractional vegetation cover, and leaf area
  index. *Remote Sensing of Environment*, 62(3), 241–252. https://doi.org/10.1016/S0034-4257(97)00104-1
- Gutman, G., & Ignatov, A. (1998). The derivation of the green vegetation fraction from NOAA/AVHRR data for use in
  numerical weather prediction models. *International Journal of Remote Sensing*, 19(8), 1533–1543.
  https://doi.org/10.1080/014311698215333
- Pastor, M., & Orgaz, F. (1994), measured monthly Kc of olive groves in Spain, as cited in FAO-56 (Table 12,
  footnote 24).
- Ministerio de Fomento (2016). Orden FOM/298/2016, norma 5.2-IC drenaje superficial. *BOE*, 60, 18882–19023.
  https://www.boe.es/eli/es/o/2016/02/15/fom298
