"""Where each input and table of a recipe can come from, for the form of the app: the Earth Engine sources of the
example recipes of ecoser (chosen and documented there, with their units), any variable of the catalog of MonitorEO,
or a file of the user; and for each table, a table shipped with ecoser whose columns fit, a table that ecoser builds
(as in the example recipes), or a table of the user. The form writes the recipe; the recipe stays the one source of
truth, and the checks are those of the command line."""

import copy
import os
import shutil
from pathlib import Path

import yaml

from .. import tables
from ..models import MODELS
from . import projects

TIME_KEYS = ('metric', 'temporal', 'interannual', 'period', 'season')  # how a variable is aggregated in time
METRICS = ('mean', 'sum', 'median', 'min', 'max')


def _examples():
	out = []
	for p in projects.templates().values():
		with open(p, encoding='utf-8') as f:
			out.append(yaml.safe_load(f) or {})
	return out


def label(spec):
	"""A short text for an Earth Engine source: collection or image, band, and the catalog variable."""
	if 'index' in spec:
		return f"MonitorEO catalog: {spec['index']} ({spec.get('sensor', '')})"
	what = spec.get('collection') or spec.get('image') or '?'
	band = f" {spec['band']}" if spec.get('band') else ''
	extra = ', '.join(f'{k} {spec[k]}' for k in ('metric', 'unit') if k in spec)
	return f'{what}{band}' + (f' ({extra})' if extra else '')


def example_sources(model, name):
	"""The Earth Engine sources of the input NAME in the example recipes of MODEL: [spec], without repeats."""
	out = []
	for r in _examples():
		if r.get('model') != model:
			continue
		spec = (r.get('inputs') or {}).get(name)
		if isinstance(spec, dict) and 'file' not in spec and spec not in out:
			out.append(spec)
	return out


def catalog_variables():
	"""The variables of the catalog of MonitorEO: [(label, {'index', 'sensor', 'ref'}, unit)], or [] without
	monitoreo."""
	try:
		from monitoreo import catalog
		entries = catalog.variables()
	except Exception:  # noqa: BLE001
		return []
	out = []
	for v in entries:
		if not v.get('index') or not v.get('sensor'):
			continue
		name = v.get('vname_en') or v.get('vname') or v['index']
		res = f", {v['m']} m" if v.get('m') else ''
		out.append((f"{v['index']}: {name} ({v['sensor']}{res})", {'index': v['index'], 'sensor': v['sensor'],
		                                                            'ref': v.get('ref')}, v.get('unit', '')))
	return sorted(out, key=lambda x: x[0].lower())


def catalog_spec(var, current=None, example=None, monthly=False, unit=None):
	"""The spec of an input from the catalog variable VAR: the other keys of CURRENT (the catalog spec in the
	recipe: quality, resample...) are kept, and its aggregation in time comes from CURRENT or EXAMPLE (that of an
	example recipe), or else is the mean over the period (the total of each month for a monthly input in mm)."""
	keep = {k: v for k, v in (current or {}).items() if 'index' in (current or {}) and k not in ('index', 'sensor',
	                                                                                              'ref', 'collection')}
	spec = {**{k: v for k, v in var.items() if v is not None}, **copy.deepcopy(keep)}
	base = current if current and 'file' not in current else example or {}
	for k in TIME_KEYS:
		if k in base and not (monthly and k == 'season'):
			spec[k] = copy.deepcopy(base[k])
	spec.setdefault('metric', 'sum' if monthly and unit == 'mm' else 'mean')
	spec.setdefault('temporal', 'annual')
	spec.setdefault('interannual', 'mean')
	return spec


def table_options(model, name):
	"""The tables of ecoser that fit the table NAME of MODEL: shipped CSVs with its columns (templates included) and
	the tables that ecoser builds in the example recipes. [(label, value)]."""
	spec = MODELS[model].TABLES[name]
	out = []
	for p in sorted(Path(tables.ROOT).glob('*.csv')):
		with open(p, encoding='utf-8') as f:
			header = f.readline().strip().split(',')
		if all(c in header for c in spec['columns']):
			kind = 'template: header only, fill it' if p.stem.endswith('_plantilla') else 'table of ecoser'
			out.append((f'{p.name} ({kind})', p.name))
	if model == 'crop_production':
		found = MODELS[model].crop_data_tables(projects.settings().get('crop_data'))
		if name in found:
			out.append((f'{found[name]} (InVEST crop data folder)', found[name]))
	for r in _examples():
		t = (r.get('tables') or {}).get(name)
		if r.get('model') == model and isinstance(t, dict) and (label_built(t), t) not in out:
			out.append((label_built(t), t))
	return out


def label_built(t):
	return 'built by ecoser: ' + ', '.join(f'{k} {v}' for k, v in t.items())


def project_files(folder, exts=None):
	"""The files of the project (files/...), relative to its recipe."""
	d = Path(folder) / 'files'
	if not d.exists():
		return []
	return [f'files/{p.name}' for p in sorted(d.iterdir())
	        if p.is_file() and (exts is None or p.suffix.lower() in exts)]


def file_exts(spec):
	"""The extensions of the files that fit an input of a model: a monthly input is a table month,path (CSV)."""
	if spec.get('kind') == 'vector':
		return ('.gpkg', '.geojson', '.json', '.shp')
	return ('.csv',) if spec.get('monthly') else ('.tif', '.tiff')


def upload_exts(spec):
	"""The extensions that the uploader of an input takes: those of file_exts and, for a shapefile, its other files;
	for a monthly input, the rasters that its table lists."""
	if spec.get('kind') == 'vector':
		return file_exts(spec) + ('.shx', '.dbf', '.prj', '.cpg')
	return ('.csv', '.tif', '.tiff') if spec.get('monthly') else file_exts(spec)


def pick_upload(saved, exts):
	"""The file to choose among the SAVED uploads (files/NAME): the first with one of EXTS (the .shp of a
	shapefile, the CSV of a monthly table), or None."""
	return next((p for p in saved if os.path.splitext(p)[1].lower() in exts), None)


FORM_HEADER = '# Recipe written by the form of the app of ecoser'


def write(folder, r):
	"""Save the recipe R (a dictionary) as the recipe of the project FOLDER, keeping the last text not written by the
	form (by hand, or the example recipe) as recipe.yaml.bak: its comments, which the form cannot keep."""
	path = Path(folder) / 'recipe.yaml'
	bak = path.with_suffix('.yaml.bak')
	# the text first: a value YAML cannot write raises here, before the recipe is touched
	text = (FORM_HEADER + ' (the comments of the previous text are in recipe.yaml.bak)\n'
	        + yaml.safe_dump(r, sort_keys=False, allow_unicode=True, width=110))
	tmp = path.with_suffix('.yaml.new')
	tmp.write_text(text, encoding='utf-8')
	if path.exists() and not (bak.exists() and path.read_text(encoding='utf-8').startswith(FORM_HEADER)):
		shutil.copyfile(path, bak)  # a text by hand (or the example recipe): keep its comments
	os.replace(tmp, path)


# What each parameter of the models is (the wiki page Parameters gives the sources and how to set them)
PARAMETER_HELP = {
	'seasonality_constant': 'Z of the Budyko curve of Fu (w = Z AWC / P + 1.25, at most 5): the seasonality and '
	                        'intensity of the rain; about 0.2 times the rain events per year (Donohue et al. 2012). '
	                        'The main calibration parameter of Annual Water Yield.',
	'threshold_flow_accumulation': 'Pixels that must drain into a pixel for it to be a stream. Set it so that the '
	                               'streams of the model match the mapped ones.',
	'alpha_m': 'Share of the annual recharge from upslope that is available in each month, for evapotranspiration '
	           'downslope: 1/12 (even) or precipitation (P of the previous month over P of the year; not where snow '
	           'delays the recharge).',
	'beta_i': 'Share of the water that arrives from upslope available for evapotranspiration downslope (0 to 1).',
	'gamma': 'Share of the recharge of a pixel available to the pixels downslope (0 to 1).',
	'flow_dir_algorithm': 'How water is routed on the DEM: D8 (to one neighbour) or MFD (to several, by slope).',
}
