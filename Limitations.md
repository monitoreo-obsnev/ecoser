# Limitations

What ecoser and the models it runs can and cannot say. Read this before using a result for a decision, a report or a
class.

## Status of ecoser

- **No model of ecoser is validated yet.** The runs so far (Sierra Nevada, December 2026) are checks that the pipeline
  works, not results: none has been compared with gauges, inventory plots or yields. Until a model is validated in an
  area, read its outputs as **relative** (scenario against scenario, place against place), never as absolute values.
- The parameter tables of ecoser are few. The templates have only their header: whoever fills them is responsible for
  the sources of their values.
- Pilot area: Andalucía. The choices of the example recipes (Spanish norm 5.2-IC, CORINE classes, Kc split by the dry
  months of Andalucía) do not hold elsewhere without review.

## Limitations of the models

These come from the models of InVEST themselves (see their user guide) and from how ecoser feeds them.

**Annual Water Yield**
- No change of storage: it holds only for means over many years, never for one year.
- A model of watersheds: read it aggregated by watershed. Pixel values are not water yield at that pixel.
- No groundwater exchange between watersheds, no snow, no reservoirs or withdrawals: compare it only with gauges in
  natural regime, or with restored natural flows.
- Z is a calibration parameter. With few gauges it may not be identifiable, and with one parameter per region it
  absorbs every other error.

**Seasonal Water Yield**
- Baseflow is only annual (B): quickflow and evapotranspiration have a monthly pattern, baseflow has none. A monthly
  baseflow derived from it (e.g. B/12) says nothing about the months.
- No snow: where snow stores the winter water (Sierra Nevada above ~2000 m), recharge and baseflow are in the wrong
  months. Leave such watersheds out of the calibration.
- The routing needs **whole watersheds**: an area that cuts a basin misses the water from upstream.
- Curve numbers are an empirical method for storm runoff, applied here to monthly means with the number of rain
  events. Without the regional β of the 5.2-IC, quickflow is overestimated and recharge underestimated.
- The Kc of FAO-56 are without water stress, as SWY needs, but: without `u2` and `rhmin` they are those of a subhumid
  climate (low in dry summers); without `rl` and `tmean` the Kc of Mediterranean woody vegetation is too high (no
  stomatal control); fc from NDVI depends on NDVI soil and NDVI veg, and the square of Carlson and Ripley (1997) is one
  of several relations (others are linear); the canopy height map has its own errors, larger in sparse woodland.
- Four parameters against few gauges: **overfitting is likely**. Fix `beta_i` and `gamma` unless gauges are many, and
  validate on watersheds left out of the calibration.

**Carbon**
- One value per class: the map of carbon is coarser than the biomass and soil maps the table comes from. It is meant
  for scenarios of land cover change, not as a map of carbon stocks.
- The change of the soil and dead pools happens at once in InVEST (the IPCC assumes 20 years).
- No growth of forests without a change of class, no disturbance (fire, drought) within a class.

**Crop Production**
- Area times tabulated yield, not a biophysical model: yields of about the year 2000 at 5 arc-minutes (Monfreda et al.
  2008), not the yields of a farm or of a year.

## Limitations of the data

- **Scale.** The coarsest input sets what the result can resolve: TerraClimate is ~4.6 km; at 100 m, every pixel of a
  cell has the same precipitation and ET0. In mountains, use a local climate.
- **Units.** ecoser does not convert units. A variable of the catalog of MonitorEO or another Earth Engine dataset
  must already be in the unit of the input (e.g. mm per month for monthly precipitation). The form of the app warns,
  but cannot check.
- **Categories.** Land cover codes must be those of the tables (e.g. CORINE level 3 for `cn: 52ic` and `kc: fao56`). A
  map with other codes needs its own tables.
- **Area of a region of MonitorEO.** When the area is a region and not a vector file, inputs cover its rectangle and the
  totals of InVEST include the pixels around it.
- **Licences.** Each dataset keeps its own; the crop data of InVEST have to be checked before they are redistributed.

## Limitations of the app

- One run at a time (the quota of the shared account of Earth Engine belongs to everyone).
- The form writes the recipe again and drops its comments (the text before is kept in `recipe.yaml.bak`); the YAML
  tab keeps them.
- The form does not convert units, and cannot know the unit of any Earth Engine dataset: it warns, the user checks.
- A `project:` written in the recipe is not used by the app: it computes with the account chosen in the sidebar (and
  says so before the run).
- The preview of a raster is a picture of its values stretched between percentiles, for a first look; open the
  GeoTIFF in a GIS to analyse it.

## What "valid" will mean

A model will be called validated in an area only after: calibration and validation on different watersheds or plots
(spatial cross-validation, e.g. leave one watershed out); metrics with their uncertainty (e.g. KGE or bias of annual
and monthly flows, with intervals); and the area of applicability stated (the range of climate, land cover and soils
where it was tested).

## References

- Carlson, T. N., & Ripley, D. A. (1997). On the relation between NDVI, fractional vegetation cover, and leaf area
  index. *Remote Sensing of Environment*, 62(3), 241–252. https://doi.org/10.1016/S0034-4257(97)00104-1
- Monfreda, C., Ramankutty, N., & Foley, J. A. (2008). Farming the planet: 2. *Global Biogeochemical Cycles*, 22,
  GB1022. https://doi.org/10.1029/2007GB002947
- Natural Capital Alliance. *InVEST user's guide*. https://naturalcapitalalliance.stanford.edu/software/invest
