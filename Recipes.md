# Recipes

A recipe is a YAML file with the model, the study area, the grid and the source of each input. Local files are
relative to the folder of the recipe.

```yaml
model: annual_water_yield          # annual_water_yield, seasonal_water_yield, carbon or crop_production
name: andalucia
area: watersheds.gpkg              # a vector file, or a region of MonitorEO, e.g. {wdpa_id: 389011}
project: my-project                # Earth Engine project (optional: EE_PROJECT, or the shared account)
crs: EPSG:25830                    # one CRS for every input: InVEST does not mix projections
resolution: 100                    # pixel size in metres
period: ['1991-01-01', '2020-12-31']
inputs:
  precipitation: {collection: IDAHO_EPSCOR/TERRACLIMATE, band: pr, metric: sum, temporal: annual,
                  interannual: mean, unit: mm}
  eto: {collection: IDAHO_EPSCOR/TERRACLIMATE, band: pet, scale: 0.1, metric: sum, temporal: annual,
        interannual: mean, unit: mm}
  lulc: {image: ESA/WorldCover/v200, band: Map, categorical: true}
  pawc: {file: pawc.tif}
  depth_to_root_rest_layer: {file: dtb_mm.tif}
  watersheds: {file: watersheds.gpkg}
tables:
  biophysical: awy_biophysical_worldcover.csv
parameters:
  seasonality_constant: 5
```

| Key | What it is |
|---|---|
| `model` | The model to run (see [Models](Models)). |
| `area` | The study area: a vector file or a region of MonitorEO. The grid covers its rectangle; with a vector file, ecoser sets NoData outside its outline, so the totals of InVEST count only the area. |
| `project` | The Earth Engine project. Without it, `EE_PROJECT`, and without both, the shared account of MonitorEO. |
| `crs`, `resolution` | The grid of every input (metres). All rasters are downloaded or resampled to it. |
| `period`, `season` | The default period of the Earth Engine inputs with dates. |
| `inputs` | Each input of the model: `{file: ...}` for a local file, or a variable of a recipe of MonitorEO (a variable of its catalog, or any collection or image by its ID, with `band`, `metric`, `temporal`, `interannual`, `scale`, `unit`...). |
| `tables` | The parameter tables of the model: a file of `src/ecoser/tablas/` or a path. |
| `parameters` | The scalar parameters of the model, each with its unit. |
| `validation` | The observations to check the results against (in progress). |

## Land cover and other maps of classes

An input that holds class codes (land cover, crops, soil groups) needs `categorical: true`. MonitorEO then never
interpolates nor averages its codes: nearest neighbour, and on pixels more than twice as big as those of the map the
majority class (mode). Without it, `ecoser check` reports the input. ecoser writes these inputs as integer GeoTIFFs,
which InVEST requires.

## Units

Every input has its unit in [UDUNITS](https://docs.unidata.ucar.edu/udunits/current/) (`mm`, `1`...), the one the
model expects: for instance, the precipitation and the reference evapotranspiration of Annual Water Yield are mean
annual totals in mm (`metric: sum, temporal: annual, interannual: mean`).

## Monthly inputs

Seasonal Water Yield reads twelve rasters of precipitation and twelve of ET0. Give each as one input, with
`metric: sum, temporal: annual, interannual: mean` and no `season`: ecoser asks monitoreo for the mean total of each
calendar month over the `period` (see [Models](Models#seasonal-water-yield) and `src/ecoser/recipes/andalucia_swy.yaml`).

