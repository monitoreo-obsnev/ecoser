"""The help of each input, table and parameter of the models of ecoser: a short explanation (the app shows it next to
the field) and the address of its section in the wiki page Inputs-and-parameters, which wiki_page() writes from these
same texts. Every input, table and parameter of MODELS has its text (tests/test_help.py checks it)."""

import re

WIKI = 'https://github.com/monitoreo-obsnev/ecoser/wiki'
PAGE = 'Inputs-and-parameters'
TITLES = {'annual_water_yield': 'Annual Water Yield', 'seasonal_water_yield': 'Seasonal Water Yield',
          'carbon': 'Carbon', 'crop_production': 'Crop Production'}

# (model, kind, name) -> text; kind: input, table or parameter
TEXTS = {
	# Annual Water Yield
	('annual_water_yield', 'input', 'lulc'): 'Land cover: a code per pixel, each with its row of the table '
		'biophysical (root depth, Kc, vegetated or not).',
	('annual_water_yield', 'input', 'precipitation'): 'Mean annual precipitation of the period, in mm per year.',
	('annual_water_yield', 'input', 'eto'): 'Mean annual reference evapotranspiration (ET0) of the period, in mm per '
		'year; the model multiplies it by the Kc of each class.',
	('annual_water_yield', 'input', 'depth_to_root_rest_layer'): 'Depth of the soil that roots can reach (to bedrock '
		'or a restricting layer), in mm; with the root depth of each class it limits the water that plants can store.',
	('annual_water_yield', 'input', 'pawc'): 'Plant available water content: the fraction (0-1) of the soil volume '
		'that holds water plants can use. If not given, ecoser computes it from wv0033, wv1500 and cfvo of '
		'SoilGrids 2.0 down to the depth to the root restricting layer.',
	('annual_water_yield', 'input', 'watersheds'): 'The watersheds over which the water yield is summed (field '
		'ws_id). Results are only meaningful over whole catchments.',
	('annual_water_yield', 'input', 'sub_watersheds'): 'Optional subwatersheds (field subws_id) for results at a '
		'finer level.',
	('annual_water_yield', 'input', 'wv0033'): 'For the PAWC that ecoser computes: the volumetric water content at '
		'field capacity (33 kPa) of each layer of SoilGrids 2.0, as a fraction.',
	('annual_water_yield', 'input', 'wv1500'): 'For the PAWC that ecoser computes: the volumetric water content at '
		'the wilting point (1500 kPa) of each layer of SoilGrids 2.0, as a fraction.',
	('annual_water_yield', 'input', 'cfvo'): 'For the PAWC that ecoser computes: the volume of coarse fragments of '
		'each layer of SoilGrids 2.0, as a fraction (it holds no water).',
	('annual_water_yield', 'input', 'biome'): 'For the table biophysical built from maps: the biome of RESOLVE of each '
		'pixel, which sets the root depth of each class (Schenk & Jackson 2002).',
	('annual_water_yield', 'input', 'ndvi'): 'For the table biophysical built from maps: the NDVI of each month, for '
		'the ground cover and the Kc of FAO-56 of each pixel.',
	('annual_water_yield', 'input', 'eto_monthly'): 'For the table biophysical built from maps: the ET0 of each month, '
		'to weight the monthly Kc into an annual Kc.',
	('annual_water_yield', 'input', 'canopy_height'): 'For the table biophysical built from maps: the height of the '
		'vegetation, in m, for the Kc of FAO-56 of natural vegetation.',
	('annual_water_yield', 'table', 'biophysical'): 'One row per land cover code: lulc_veg (1 vegetated, 0 not), '
		'root_depth (mm) and Kc, each value with its source. ecoser can build it from maps.',
	('annual_water_yield', 'parameter', 'seasonality_constant'): 'Z of the Budyko curve of Fu: the seasonality and '
		'intensity of the rain (about 0.2 times the rain events per year, Donohue et al. 2012). The main '
		'calibration parameter of the model: fit it with gauged flows.',
	# Seasonal Water Yield
	('seasonal_water_yield', 'input', 'lulc'): 'Land cover: a code per pixel, each with its row of the table '
		'biophysical (curve numbers by soil group and monthly Kc).',
	('seasonal_water_yield', 'input', 'dem'): 'Elevation in m, for the flow directions and the streams. It must '
		'cover the whole watersheds.',
	('seasonal_water_yield', 'input', 'soil_group'): 'Hydrologic soil group of each pixel (1-4: A-D; the dual groups '
		'A/D, B/D and C/D are taken as D), which chooses the curve number of each class.',
	('seasonal_water_yield', 'input', 'precipitation'): 'Precipitation of each month (12 maps, the means of the '
		'period), in mm per month.',
	('seasonal_water_yield', 'input', 'eto'): 'Reference evapotranspiration of each month (12 maps, the means of the '
		'period), in mm per month.',
	('seasonal_water_yield', 'input', 'aoi'): 'The watersheds over which the results are summed. The routing needs '
		'whole basins.',
	('seasonal_water_yield', 'input', 'cn'): 'Optional, instead of the curve numbers of the table: a map of curve '
		'numbers (AMC II).',
	('seasonal_water_yield', 'input', 'p0'): 'Optional, instead of the curve numbers of the table: a map of the runoff '
		'threshold P0 in mm (Spanish norm 5.2-IC), converted to curve numbers.',
	('seasonal_water_yield', 'input', 'ndvi'): 'For kc: fao56: the NDVI of each month, for the ground cover and the '
		'Kc of natural vegetation of each pixel.',
	('seasonal_water_yield', 'input', 'canopy_height'): 'For kc: fao56: the height of the vegetation, in m.',
	('seasonal_water_yield', 'input', 'rain_days'): 'For the table rain_events built from maps: the days of each month '
		'with rain (e.g. 1 mm or more), averaged over the area.',
	('seasonal_water_yield', 'table', 'biophysical'): 'One row per land cover code: the curve numbers of soil groups '
		'A-D (cn_a..cn_d) and the Kc of each month (kc_1..kc_12), each value with its source. ecoser can build it '
		'(TR-55, the norm 5.2-IC, FAO-56).',
	('seasonal_water_yield', 'table', 'rain_events'): 'The number of rain events of each month (month, events). '
		'ecoser can build it from maps of rain days.',
	('seasonal_water_yield', 'parameter', 'threshold_flow_accumulation'): 'Pixels that must drain into a pixel for it '
		'to be a stream. Set it so that the streams of the model match the mapped ones.',
	('seasonal_water_yield', 'parameter', 'alpha_m'): 'Share of the annual recharge from upslope available in each '
		'month: 1/12 (even) or precipitation (P of the previous month over P of the year; not where snow delays the '
		'recharge).',
	('seasonal_water_yield', 'parameter', 'beta_i'): 'Share (0-1) of the water that arrives from upslope available '
		'for evapotranspiration downslope. Calibrate it with gauged baseflow.',
	('seasonal_water_yield', 'parameter', 'gamma'): 'Share (0-1) of the recharge of a pixel available to the pixels '
		'downslope. Calibrate it with gauged baseflow.',
	('seasonal_water_yield', 'parameter', 'flow_dir_algorithm'): 'How water is routed on the DEM: D8 (to one '
		'neighbour) or MFD (to several, by slope).',
	# Carbon
	('carbon', 'input', 'lulc_bas'): 'Land cover of the baseline: a code per pixel, each with its row of the table '
		'carbon_pools.',
	('carbon', 'input', 'lulc_alt'): 'Optional land cover of an alternative scenario or a later date, for the change '
		'of carbon storage.',
	('carbon', 'input', 'agb_carbon'): 'For carbon_pools built from maps: above-ground biomass carbon, in Mg C per '
		'ha; its mean over each class is c_above.',
	('carbon', 'input', 'bgb_carbon'): 'For carbon_pools built from maps: below-ground biomass carbon, in Mg C per '
		'ha; its mean over each class is c_below.',
	('carbon', 'input', 'soil_carbon'): 'For carbon_pools built from maps: soil organic carbon stock (e.g. 0-30 cm), '
		'in Mg C per ha; its mean over each class is c_soil.',
	('carbon', 'input', 'mean_temperature'): 'For the litter of IPCC 2006 (dead: ipcc2006): the mean annual '
		'temperature, in degC, for the climate zone of each pixel.',
	('carbon', 'input', 'annual_precipitation'): 'For the litter of IPCC 2006: the mean annual precipitation, in mm, '
		'for the climate zone of each pixel.',
	('carbon', 'input', 'annual_pet'): 'For the litter of IPCC 2006: the mean annual potential evapotranspiration, '
		'in mm, for the climate zone of each pixel.',
	('carbon', 'table', 'carbon_pools'): 'One row per land cover code: the carbon of the four pools (c_above, '
		'c_below, c_soil, c_dead) in Mg C per ha, each with its source. ecoser can build it from maps.',
	# Crop Production
	('crop_production', 'input', 'lulc'): 'Land cover: the codes that the table landcover_to_crop names are crops; '
		'the others grow no crop.',
	('crop_production', 'input', 'aggregate_polygons'): 'Optional polygons over which the production of each crop is '
		'summed.',
	('crop_production', 'table', 'landcover_to_crop'): 'Which crop each land cover code grows (crop_name, lucode), '
		'with the names of the crop data of InVEST.',
	('crop_production', 'table', 'percentile_yield'): 'From the crop data of InVEST: the table of the yields of each '
		'crop by climate bin and percentile (Mueller et al. 2012).',
	('crop_production', 'table', 'climate_bin'): 'From the crop data of InVEST: the maps of the climate bins of each '
		'crop.',
	('crop_production', 'table', 'observed_yield'): 'From the crop data of InVEST: the maps of the observed yields of '
		'each crop around 2000 (Monfreda et al. 2008).',
	('crop_production', 'table', 'crop_nutrient'): 'From the crop data of InVEST: the nutrients of each crop, for the '
		'nutrition that its production gives.',
}


def anchor(model, name):
	"""The anchor of GitHub of the heading '### Title of MODEL: NAME' of the wiki page."""
	text = f'{TITLES[model]}: {name}'.lower()
	return re.sub(r'[^a-z0-9_ -]', '', text).replace(' ', '-')


def text(model, kind, name):
	"""The explanation of the input, table or parameter NAME of MODEL (kind: input, table, parameter), or ''."""
	return TEXTS.get((model, kind, name), '')


def url(model, name):
	"""The address of the section of NAME of MODEL in the wiki."""
	return f'{WIKI}/{PAGE}#{anchor(model, name)}'


def wiki_page():
	"""The wiki page Inputs-and-parameters, from TEXTS and the specs of the models (units, args of InVEST)."""
	from .models import MODELS
	kinds = (('input', 'Inputs', 'INPUTS'), ('table', 'Parameter tables', 'TABLES'),
	         ('parameter', 'Parameters', 'PARAMETERS'))
	out = ['# Inputs and parameters', '',
	       'What each input, table and parameter of the recipes is. The app shows these texts next to each field of '
	       'the page Recipe, with a link here. Where each one comes from by default: [Data sources](Data-sources) and '
	       '[Recipes](Recipes); the columns of the tables: [Parameter tables](Parameter-tables); the parameters and '
	       'their calibration: [Parameters](Parameters).', '']
	for model, m in MODELS.items():
		out += [f'## {TITLES[model]}', '']
		for kind, title, attr in kinds:
			specs = getattr(m, attr)
			if not specs:
				continue
			for name, spec in specs.items():
				out.append(f'### {TITLES[model]}: {name}')
				out.append('')
				facts = [title[:-1].lower() if kind != 'table' else 'parameter table']
				if spec.get('unit'):
					facts.append(f"unit `{spec['unit']}`")
				if spec.get('monthly'):
					facts.append('monthly')
				if spec.get('optional'):
					facts.append('optional')
				if spec.get('arg'):
					facts.append(f"InVEST: `{spec['arg']}`")
				else:
					facts.append('used by ecoser to build another input or table')
				if spec.get('columns'):
					facts.append('columns ' + ', '.join(f'`{c}`' for c in spec['columns']))
				out += [f"{text(model, kind, name)} ({'; '.join(facts)}.)", '']
	return '\n'.join(out)
