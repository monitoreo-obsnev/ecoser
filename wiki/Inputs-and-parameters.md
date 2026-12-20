# Inputs and parameters

What each input, table and parameter of the recipes is. The app shows these texts next to each field of the page Recipe, with a link here. Where each one comes from by default: [Data sources](Data-sources) and [Recipes](Recipes); the columns of the tables: [Parameter tables](Parameter-tables); the parameters and their calibration: [Parameters](Parameters).

## Annual Water Yield

### Annual Water Yield: lulc

Land cover: a code per pixel, each with its row of the table biophysical (root depth, Kc, vegetated or not). (input; InVEST: `lulc_path`.)

### Annual Water Yield: precipitation

Mean annual precipitation of the period, in mm per year. (input; unit `mm`; InVEST: `precipitation_path`.)

### Annual Water Yield: eto

Mean annual reference evapotranspiration (ET0) of the period, in mm per year; the model multiplies it by the Kc of each class. (input; unit `mm`; InVEST: `eto_path`.)

### Annual Water Yield: depth_to_root_rest_layer

Depth of the soil that roots can reach (to bedrock or a restricting layer), in mm; with the root depth of each class it limits the water that plants can store. (input; unit `mm`; InVEST: `depth_to_root_rest_layer_path`.)

### Annual Water Yield: pawc

Plant available water content: the fraction (0-1) of the soil volume that holds water plants can use. If not given, ecoser computes it from wv0033, wv1500 and cfvo of SoilGrids 2.0 down to the depth to the root restricting layer. (input; unit `1`; optional; InVEST: `pawc_path`.)

### Annual Water Yield: watersheds

The watersheds over which the water yield is summed (field ws_id). Results are only meaningful over whole catchments. (input; InVEST: `watersheds_path`.)

### Annual Water Yield: sub_watersheds

Optional subwatersheds (field subws_id) for results at a finer level. (input; optional; InVEST: `sub_watersheds_path`.)

### Annual Water Yield: wv0033

For the PAWC that ecoser computes: the volumetric water content at field capacity (33 kPa) of each layer of SoilGrids 2.0, as a fraction. (input; unit `1`; optional; used by ecoser to build another input or table.)

### Annual Water Yield: wv1500

For the PAWC that ecoser computes: the volumetric water content at the wilting point (1500 kPa) of each layer of SoilGrids 2.0, as a fraction. (input; unit `1`; optional; used by ecoser to build another input or table.)

### Annual Water Yield: cfvo

For the PAWC that ecoser computes: the volume of coarse fragments of each layer of SoilGrids 2.0, as a fraction (it holds no water). (input; unit `1`; optional; used by ecoser to build another input or table.)

### Annual Water Yield: biome

For the table biophysical built from maps: the biome of RESOLVE of each pixel, which sets the root depth of each class (Schenk & Jackson 2002). (input; optional; used by ecoser to build another input or table.)

### Annual Water Yield: ndvi

For the table biophysical built from maps: the NDVI of each month, for the ground cover and the Kc of FAO-56 of each pixel. (input; unit `1`; monthly; optional; used by ecoser to build another input or table.)

### Annual Water Yield: eto_monthly

For the table biophysical built from maps: the ET0 of each month, to weight the monthly Kc into an annual Kc. (input; unit `mm`; monthly; optional; used by ecoser to build another input or table.)

### Annual Water Yield: canopy_height

For the table biophysical built from maps: the height of the vegetation, in m, for the Kc of FAO-56 of natural vegetation. (input; unit `m`; optional; used by ecoser to build another input or table.)

### Annual Water Yield: biophysical

One row per land cover code: lulc_veg (1 vegetated, 0 not), root_depth (mm) and Kc, each value with its source. ecoser can build it from maps. (parameter table; InVEST: `biophysical_table_path`; columns `lucode`, `lulc_veg`, `root_depth`, `kc`.)

### Annual Water Yield: seasonality_constant

Z of the Budyko curve of Fu: the seasonality and intensity of the rain (about 0.2 times the rain events per year, Donohue et al. 2012). The main calibration parameter of the model: fit it with gauged flows. (parameter; unit `1`; InVEST: `seasonality_constant`.)

## Carbon

### Carbon: lulc_bas

Land cover of the baseline: a code per pixel, each with its row of the table carbon_pools. (input; InVEST: `lulc_bas_path`.)

### Carbon: lulc_alt

Optional land cover of an alternative scenario or a later date, for the change of carbon storage. (input; optional; InVEST: `lulc_alt_path`.)

### Carbon: agb_carbon

For carbon_pools built from maps: above-ground biomass carbon, in Mg C per ha; its mean over each class is c_above. (input; unit `Mg ha-1`; optional; used by ecoser to build another input or table.)

### Carbon: bgb_carbon

For carbon_pools built from maps: below-ground biomass carbon, in Mg C per ha; its mean over each class is c_below. (input; unit `Mg ha-1`; optional; used by ecoser to build another input or table.)

### Carbon: soil_carbon

For carbon_pools built from maps: soil organic carbon stock (e.g. 0-30 cm), in Mg C per ha; its mean over each class is c_soil. (input; unit `Mg ha-1`; optional; used by ecoser to build another input or table.)

### Carbon: mean_temperature

For the litter of IPCC 2006 (dead: ipcc2006): the mean annual temperature, in degC, for the climate zone of each pixel. (input; unit `degC`; optional; used by ecoser to build another input or table.)

### Carbon: annual_precipitation

For the litter of IPCC 2006: the mean annual precipitation, in mm, for the climate zone of each pixel. (input; unit `mm`; optional; used by ecoser to build another input or table.)

### Carbon: annual_pet

For the litter of IPCC 2006: the mean annual potential evapotranspiration, in mm, for the climate zone of each pixel. (input; unit `mm`; optional; used by ecoser to build another input or table.)

### Carbon: carbon_pools

One row per land cover code: the carbon of the four pools (c_above, c_below, c_soil, c_dead) in Mg C per ha, each with its source. ecoser can build it from maps. (parameter table; InVEST: `carbon_pools_path`; columns `lucode`, `c_above`, `c_below`, `c_soil`, `c_dead`.)

## Crop Production

### Crop Production: lulc

Land cover: the codes that the table landcover_to_crop names are crops; the others grow no crop. (input; InVEST: `landcover_raster_path`.)

### Crop Production: aggregate_polygons

Optional polygons over which the production of each crop is summed. (input; optional; InVEST: `aggregate_polygon_path`.)

### Crop Production: landcover_to_crop

Which crop each land cover code grows (crop_name, lucode), with the names of the crop data of InVEST. (parameter table; InVEST: `landcover_to_crop_table_path`; columns `crop_name`, `lucode`.)

### Crop Production: percentile_yield

From the crop data of InVEST: the table of the yields of each crop by climate bin and percentile (Mueller et al. 2012). (parameter table; InVEST: `percentile_yield_csv_table`; columns `crop_name`, `path`.)

### Crop Production: climate_bin

From the crop data of InVEST: the maps of the climate bins of each crop. (parameter table; InVEST: `climate_bin_raster_table`; columns `crop_name`, `path`.)

### Crop Production: observed_yield

From the crop data of InVEST: the maps of the observed yields of each crop around 2000 (Monfreda et al. 2008). (parameter table; InVEST: `observed_yield_raster_table`; columns `crop_name`, `path`.)

### Crop Production: crop_nutrient

From the crop data of InVEST: the nutrients of each crop, for the nutrition that its production gives. (parameter table; InVEST: `crop_nutrient_table`; columns `crop_name`, `percentrefuse`.)

## Seasonal Water Yield

### Seasonal Water Yield: lulc

Land cover: a code per pixel, each with its row of the table biophysical (curve numbers by soil group and monthly Kc). (input; InVEST: `lulc_raster_path`.)

### Seasonal Water Yield: dem

Elevation in m, for the flow directions and the streams. It must cover the whole watersheds. (input; unit `m`; InVEST: `dem_raster_path`.)

### Seasonal Water Yield: soil_group

Hydrologic soil group of each pixel (1-4: A-D; the dual groups A/D, B/D and C/D are taken as D), which chooses the curve number of each class. (input; InVEST: `soil_group_path`.)

### Seasonal Water Yield: precipitation

Precipitation of each month (12 maps, the means of the period), in mm per month. (input; unit `mm`; monthly; InVEST: `precip_raster_table`.)

### Seasonal Water Yield: eto

Reference evapotranspiration of each month (12 maps, the means of the period), in mm per month. (input; unit `mm`; monthly; InVEST: `et0_raster_table`.)

### Seasonal Water Yield: aoi

The watersheds over which the results are summed. The routing needs whole basins. (input; InVEST: `aoi_path`.)

### Seasonal Water Yield: cn

Optional, instead of the curve numbers of the table: a map of curve numbers (AMC II). (input; unit `1`; optional; used by ecoser to build another input or table.)

### Seasonal Water Yield: p0

Optional, instead of the curve numbers of the table: a map of the runoff threshold P0 in mm (Spanish norm 5.2-IC), converted to curve numbers. (input; unit `mm`; optional; used by ecoser to build another input or table.)

### Seasonal Water Yield: ndvi

For kc: fao56: the NDVI of each month, for the ground cover and the Kc of natural vegetation of each pixel. (input; unit `1`; monthly; optional; used by ecoser to build another input or table.)

### Seasonal Water Yield: canopy_height

For kc: fao56: the height of the vegetation, in m. (input; unit `m`; optional; used by ecoser to build another input or table.)

### Seasonal Water Yield: rain_days

For the table rain_events built from maps: the days of each month with rain (e.g. 1 mm or more), averaged over the area. (input; unit `1`; monthly; optional; used by ecoser to build another input or table.)

### Seasonal Water Yield: biophysical

One row per land cover code: the curve numbers of soil groups A-D (cn_a..cn_d) and the Kc of each month (kc_1..kc_12), each value with its source. ecoser can build it (TR-55, the norm 5.2-IC, FAO-56). (parameter table; InVEST: `biophysical_table_path`; columns `lucode`, `cn_a`, `cn_b`, `cn_c`, `cn_d`, `kc_1`, `kc_2`, `kc_3`, `kc_4`, `kc_5`, `kc_6`, `kc_7`, `kc_8`, `kc_9`, `kc_10`, `kc_11`, `kc_12`.)

### Seasonal Water Yield: rain_events

The number of rain events of each month (month, events). ecoser can build it from maps of rain days. (parameter table; InVEST: `rain_events_table_path`; columns `month`, `events`.)

### Seasonal Water Yield: threshold_flow_accumulation

Pixels that must drain into a pixel for it to be a stream. Set it so that the streams of the model match the mapped ones. (parameter; unit `1`; InVEST: `threshold_flow_accumulation`.)

### Seasonal Water Yield: alpha_m

Share of the annual recharge from upslope available in each month: 1/12 (even) or precipitation (P of the previous month over P of the year; not where snow delays the recharge). (parameter; unit `1`; InVEST: `alpha_m`.)

### Seasonal Water Yield: beta_i

Share (0-1) of the water that arrives from upslope available for evapotranspiration downslope. Calibrate it with gauged baseflow. (parameter; unit `1`; InVEST: `beta_i`.)

### Seasonal Water Yield: gamma

Share (0-1) of the recharge of a pixel available to the pixels downslope. Calibrate it with gauged baseflow. (parameter; unit `1`; InVEST: `gamma`.)

### Seasonal Water Yield: flow_dir_algorithm

How water is routed on the DEM: D8 (to one neighbour) or MFD (to several, by slope). (parameter; InVEST: `flow_dir_algorithm`.)
