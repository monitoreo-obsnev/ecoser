"""Parameters of InVEST Workbench as a recipe of ecoser: a parameter set (.invest.json, or the older .invs.json) that
the Workbench saves (File > Save as > Parameters only) gives the model, the files of its inputs and tables and its
scalar parameters. The study area is the vector of the model where it has one (the watersheds of Annual Water Yield,
the AOI of Seasonal Water Yield, the polygons of Crop Production), and the CRS and the pixel size those of the land
cover; what ecoser does not run (valuation, demand, local recharge or climate zones of your own) is left out, and
the notes say so.

The format is that of natcap.invest.datastack (build_parameter_set, extract_parameter_set): {"model_id": ...,
"args": {...}}, or {"model_name": "natcap.invest.<model>", "args": {...}, "invest_version": ...} before InVEST 3.14;
paths are absolute or relative to the folder of the file.
"""

import json
import ntpath
import os
import posixpath
import re

from .models import MODELS

# the args that ecoser sets itself, or that only change how InVEST runs
OWN_ARGS = {'workspace_dir', 'results_suffix', 'n_workers'}
# the args that ecoser reads apart (the switches that the files imply) or leaves out, with why
SWITCHES = {
	'carbon': {'calc_sequestration': None, 'lulc_bas_year': 'valuation', 'lulc_alt_year': 'valuation',
	           'do_valuation': 'valuation', 'price_per_metric_ton_of_c': 'valuation', 'discount_rate': 'valuation',
	           'rate_change': 'valuation'},
	'annual_water_yield': {'demand_table_path': 'the water demand and its scarcity',
	                       'valuation_table_path': 'valuation of hydropower'},
	'seasonal_water_yield': {'user_defined_local_recharge': None, 'l_path': None,
	                         'user_defined_climate_zones': None, 'climate_zone_table_path': None,
	                         'climate_zone_raster_path': None, 'monthly_alpha': None, 'monthly_alpha_path': None},
}
# the models and args of older parameter sets (natcap.invest before 3.10 or so), as they are now
OLD_MODELS = {'hydropower_water_yield': 'annual_water_yield'}
OLD_ARGS = {'carbon': {'lulc_cur_path': 'lulc_bas_path', 'lulc_fut_path': 'lulc_alt_path',
                       'lulc_cur_year': 'lulc_bas_year', 'lulc_fut_year': 'lulc_alt_year'}}
# older args that ecoser cannot take as they are, and what to do
OLD_NOTES = {'precip_dir': 'precip_dir (a folder of monthly rasters): give the monthly precipitation as a table '
                           'month,path (CSV) in the step Recipe',
             'et0_dir': 'et0_dir (a folder of monthly rasters): give the monthly ET0 as a table month,path (CSV) in '
                        'the step Recipe',
             'model_data_path': 'model_data_path (the crop data of InVEST): choose its tables in the step Recipe',
             'do_redd': 'do_redd (the REDD scenario of old versions of InVEST)'}
AREA_INPUTS = {'annual_water_yield': 'watersheds', 'seasonal_water_yield': 'aoi', 'crop_production': 'aggregate_polygons'}
LULC = {'carbon': 'lulc_bas', 'annual_water_yield': 'lulc', 'seasonal_water_yield': 'lulc', 'crop_production': 'lulc'}


def read(path=None, text=None):
	"""(model of ecoser, args with the paths made absolute) of the parameter set PATH (or its TEXT, whose relative
	paths are then left as they are). Raises ValueError if it is not one, or is of a model that ecoser does not run."""
	try:
		data = json.loads(text if text is not None else open(path, encoding='utf-8-sig').read())
	except (OSError, ValueError) as e:
		raise ValueError(f'not a parameter set of InVEST (.invest.json): {e}')
	if not isinstance(data, dict) or not isinstance(data.get('args'), dict):
		raise ValueError('not a parameter set of InVEST (.invest.json): it has no args')
	model_id = data.get('model_id') or str(data.get('model_name', '')).rsplit('.', 1)[-1]
	model_id = OLD_MODELS.get(model_id, model_id)
	model = next((n for n, m in MODELS.items() if m.MODULE.rsplit('.', 1)[-1] == model_id), None)
	if model is None:
		raise ValueError(f"ecoser does not run the model {model_id!r} of these parameters (it runs "
		                 f"{', '.join(m.MODULE.rsplit('.', 1)[-1] for m in MODELS.values())})")
	m = MODELS[model]
	renames = OLD_ARGS.get(model, {})
	args = {renames.get(k, k): v for k, v in data['args'].items()}
	files = {s['arg'] for s in m.INPUTS.values() if s.get('arg')} | {s['arg'] for s in m.TABLES.values()}
	for k in files:
		if args.get(k) not in (None, '') and not isinstance(args[k], str):
			raise ValueError(f'{k}: {args[k]!r} is not a path')
	base = os.path.dirname(os.path.abspath(path)) if path else None
	return model, {k: _path(v, base, k in files) for k, v in args.items()}


def _path(v, base, is_file=False):
	"""V with a path relative to BASE made absolute, as natcap.invest.datastack does (when it exists there, or always
	if IS_FILE: the arg of a file). A path of another system (C:\\data\\lulc.tif on macOS or Linux, /Users/... on
	Windows) that does not exist here is looked for by its name in BASE, else kept as its name alone (to upload)."""
	if not isinstance(v, str) or not v:
		return v
	if is_file and _foreign(v):
		name = ntpath.basename(v) if ntpath.isabs(v) and not v.startswith('/') else posixpath.basename(v)
		if base is not None and os.path.exists(os.path.join(base, name)):
			return os.path.join(base, name)
		return name
	if base is None:
		return v
	p = os.path.expandvars(os.path.expanduser(os.path.normpath(v)))
	if os.path.isabs(p):
		return p
	q = os.path.abspath(os.path.join(base, p))
	return q if is_file or os.path.exists(q) else v


def _foreign(v):
	"""Whether V is an absolute path of another operating system than this one."""
	windows = bool(re.match(r'^[A-Za-z]:[\\/]', v)) or v.startswith('\\\\')
	return windows != (os.name == 'nt') and (windows or v.startswith('/'))


def _true(v):
	return v is True or str(v).strip().lower() == 'true'


def to_recipe(model, args, name=None):
	"""(recipe, notes) from the MODEL and the ARGS of a parameter set (read). The recipe has every input, table and
	parameter that the args give, its local files with their paths as they are; NOTES: what was left out and what to
	do next (texts)."""
	m = MODELS[model]
	r = {'model': model, 'name': name or model, 'inputs': {}, 'tables': {}, 'parameters': {}}
	notes = []
	used = set(OWN_ARGS) | set(SWITCHES.get(model, {}))
	for k, spec in m.INPUTS.items():
		arg = spec.get('arg')
		if arg:
			used.add(arg)
			if args.get(arg) not in (None, ''):
				r['inputs'][k] = {'file': args[arg]}
	for k, spec in m.TABLES.items():
		used.add(spec['arg'])
		if args.get(spec['arg']) not in (None, ''):
			r['tables'][k] = args[spec['arg']]
	for k, spec in m.PARAMETERS.items():
		used.add(spec['arg'])
		if args.get(spec['arg']) not in (None, ''):
			v = args[spec['arg']]
			if isinstance(v, str) and 'options' not in spec:
				t = v.strip()
				if re.fullmatch(r'-?\d+,\d+', t):  # a decimal comma (the Workbench in Spanish)
					t = t.replace(',', '.')
				try:
					v = float(t) if any(c in t for c in '.eE') else int(t)
				except ValueError:
					pass  # e.g. alpha_m: 1/12
			r['parameters'][k] = v
	if model == 'carbon' and 'lulc_alt' in r['inputs'] and not _true(args.get('calc_sequestration', True)):
		del r['inputs']['lulc_alt']
		notes.append('the future land cover was left out: calc_sequestration is off in these parameters')
	if model == 'seasonal_water_yield':
		for switch, what in (('user_defined_local_recharge', 'a local recharge of your own (l_path)'),
		                     ('user_defined_climate_zones', 'climate zones of your own'),
		                     ('monthly_alpha', 'a table of monthly alpha of your own')):
			if _true(args.get(switch)):
				notes.append(f'ecoser does not run Seasonal Water Yield with {what}: it was left out')
		if _true(args.get('monthly_alpha')):
			notes.append('alpha_m: give a number, or precipitation for the alpha of each month from the monthly '
			             'precipitation (ecoser builds that table)')
	left = sorted({SWITCHES.get(model, {}).get(k) for k, v in args.items()
	               if SWITCHES.get(model, {}).get(k) and v not in (None, '', False, 'false', 'False')
	               and (model != 'carbon' or _true(args.get('do_valuation')))})
	notes += [f'left out: {w} (ecoser does not compute it)' for w in left]
	notes += [f'left out: {w}' for k, w in OLD_NOTES.items() if args.get(k) not in (None, '', False)]
	unknown = sorted(k for k, v in args.items() if k not in used and k not in OLD_NOTES and v not in (None, ''))
	if unknown:
		notes.append(f"args that ecoser does not know, left out: {', '.join(unknown)}")
	vector = AREA_INPUTS.get(model)
	if vector and vector in r['inputs']:
		r['area'] = r['inputs'][vector]['file']
		notes.append(f'study area: the {vector.replace("_", " ")} of these parameters; change it in the step Study '
		             'area and period if you like')
	else:
		notes.append('no study area in these parameters: set it in the step Study area and period')
	lulc = r['inputs'].get(LULC[model], {}).get('file')
	grid = _grid(lulc) if lulc else None
	if grid:
		r['crs'], r['resolution'] = grid
	else:
		notes.append('the CRS and the pixel size could not be taken from the land cover (it needs a projected CRS in '
		             'metres with an EPSG code): set them in the step Study area '
		             'and period')
	missing = sorted({f for f in _files(r) if not (os.path.isabs(f) and os.path.exists(f))})
	if missing:
		notes.append(f"files not found on this computer (upload them in the step Recipe): {', '.join(missing)}")
	for k in ('tables', 'parameters'):
		if not r[k]:
			del r[k]
	return r, notes


ORDER = ('model', 'name', 'area', 'crs', 'resolution', 'inputs', 'tables', 'parameters')


def recipe_text(r, notes, source):
	"""The YAML text of the recipe R imported from the parameter set SOURCE, with the NOTES as comments."""
	import yaml
	head = [f'# Recipe imported from the parameters of InVEST Workbench {source}'] + [f'# - {n}' for n in notes]
	body = yaml.safe_dump({k: r[k] for k in ORDER if k in r}, sort_keys=False, allow_unicode=True, width=110)
	return '\n'.join(head) + '\n' + body


def _files(r):
	yield from (s['file'] for s in r['inputs'].values())
	yield from (t for t in (r.get('tables') or {}).values() if isinstance(t, str))


def _grid(path):
	"""(CRS as EPSG:<code>, pixel size) of the raster PATH, or None if it cannot be read or has no EPSG code."""
	try:
		from osgeo import gdal, osr
		ds = gdal.Open(path)
		srs = osr.SpatialReference(wkt=ds.GetProjection())
		srs.AutoIdentifyEPSG()
		code = srs.GetAuthorityCode(None)
		size = abs(ds.GetGeoTransform()[1])
	except Exception:
		return None
	if not code or srs.GetAuthorityName(None) != 'EPSG' or not srs.IsProjected():
		return None
	if abs(srs.GetLinearUnits() - 1.0) > 1e-9:  # the pixel size of a recipe is in metres
		return None
	return f'EPSG:{code}', int(size) if float(size).is_integer() else round(size, 6)
