"""The interface of the desktop app of ecoser (Streamlit): projects, their recipe and files, the runs, their results,
the parameter tables and what the app is. Run it with the launcher (python -m ecoser.app.launcher); the recipe, its
checks and the run are those of the command line (recipe.load, cli.problems, fetch.monitoreo_recipe, run.run)."""

import json
import math
import sys
import zlib
from pathlib import Path

import streamlit as st
import yaml

if __package__ in (None, ''):  # Streamlit runs this file as a script: import the package by its name
	sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ecoser import __version__, fetch, help as helps, tables  # noqa: E402
from ecoser.app import cropdata, mapdraw, projects, results, sources, study  # noqa: E402
from ecoser.models import MODELS  # noqa: E402

ASSETS = Path(__file__).resolve().parent / 'assets'
st.set_page_config(page_title='ecoser', page_icon=str(ASSETS / 'icon.png'), layout='wide')
PAGES = ('Projects', 'Study area and period', 'Recipe', 'Run', 'Results', 'Parameter tables', 'About')
DISCLAIMER = ('InVEST® is a registered trademark of Stanford University. ecoser is not affiliated with nor endorsed by '
              'the Natural Capital Alliance or Stanford University.')


def _version(package):
	try:
		from importlib.metadata import version
		return version(package)
	except Exception:  # noqa: BLE001
		return None


def summary_of(model):
	"""The first paragraph of the documentation of a model of ecoser, on one line."""
	return ' '.join(MODELS[model].__doc__.split('\n\n')[0].split())


def sidebar():
	st.sidebar.image(str(ASSETS / 'logo.png'), width='stretch')
	for key in ('page', 'project'):  # set by a button before the widgets of this run exist (see go)
		if f'go_{key}' in st.session_state:
			st.session_state[key] = st.session_state.pop(f'go_{key}')
	page = st.sidebar.radio('Go to', PAGES, key='page')
	names = list(projects.projects())
	if names:
		if st.session_state.get('project') not in names:
			st.session_state['project'] = names[0]
		st.sidebar.selectbox('Project', names, key='project')
	st.sidebar.divider()
	st.sidebar.markdown('**Earth Engine account**')
	s = projects.settings()
	account = st.sidebar.radio('Compute with', ('shared', 'own'), index=0 if s['account'] == 'shared' else 1,
	                           format_func=lambda a: {'shared': 'the shared account of MonitorEO',
	                                                  'own': 'my Earth Engine project'}[a], label_visibility='collapsed')
	project = s.get('project', '')
	if account == 'own':
		project = st.sidebar.text_input('Your Earth Engine project', value=project,
		                                help='The id of a Google Cloud project registered for Earth Engine. You must '
		                                     'have signed in once (earthengine authenticate).')
	if account != s['account'] or project != s.get('project', ''):
		projects.save_settings({**s, 'account': account, 'project': project})
	st.sidebar.caption(f'Your projects and runs: {projects.data_dir()}')
	st.sidebar.caption(f"ecoser {__version__} · monitoreo {_version('monitoreo')} · "
	                   f"natcap.invest {_version('natcap.invest')}")
	return page


def go(**values):
	"""Show another page or project: Streamlit does not let a widget change after it is drawn, so the values wait for
	the next run of the script (sidebar)."""
	for k, v in values.items():
		st.session_state[f'go_{k}'] = v
	st.rerun()


def current_project():
	name = st.session_state.get('project')
	return projects.projects().get(name) if name else None


def page_projects():
	st.title('Ecosystem services fed by MonitorEO')
	st.write('ecoser prepares the inputs of some InVEST® models with the data that MonitorEO downloads from Google '
	         'Earth Engine and with your own files, runs the models with natcap.invest, and keeps everything needed '
	         'to repeat the run. A **project** is a recipe (what to compute, where and with which data), the files it '
	         'uses and its runs.')
	st.subheader('New project')
	st.caption('Choose what to model: the project gets a name by itself (carbon_1, awy_1...), which you can change '
	           'below at any time. Next comes its study area and period; or create an example that runs as it is, '
	           'over a small watershed of Sierra Nevada, to see what the model gives before choosing your own area.')
	pilots = st.checkbox('Also the pilots of Andalucía', value=False, key='new_pilots',
	                     help='Sketches of the water models in gauged watersheds of Andalucía: they run only with '
	                          'local files of yours (the watersheds of the gauges, the soils and the tables).')
	with st.form('new'):
		tpl = st.selectbox('What to model', list(projects.templates(pilots=pilots)), format_func=projects.template_label,
		                   help='Anywhere: every input from Earth Engine and the tables built from maps, each value with '
		                        'its source (Annual water yield: the depth to bedrock of MonitorEO covers only Spain; '
		                        'elsewhere, give yours). The pilots of Andalucía need local files.')
		c1, c2 = st.columns(2)
		create = c1.form_submit_button('Create project', type='primary', help='Then choose its study area and period.')
		example = c2.form_submit_button('Create a ready-to-run example',
		                                help='The same recipe over a small watershed of Sierra Nevada (Granada, Spain; '
		                                     'HydroBASINS 2090704140, 127 km²), with its CRS, pixel and period: it '
		                                     'runs as it is. Not for the pilots of Andalucía (for Crop Production, '
		                                     'see its example below).')
		if create or example:
			try:
				if example:
					model = (yaml.safe_load(projects.templates()[tpl].read_text(encoding='utf-8')) or {}).get('model')
					if projects.is_pilot(tpl) or model not in projects.EXAMPLES:
						raise ValueError('the examples are those of the recipes that run anywhere (Carbon, Annual '
						                 'water yield, Seasonal water yield)')
					folder = projects.create_example(model)
					go(page='Run', project=folder.name)
				else:
					folder = projects.create(None, tpl)
					go(page='Study area and period', project=folder.name)
			except (ValueError, OSError) as e:
				st.error(str(e))
	with st.expander('Crop Production: the example of InVEST, without Earth Engine'):
		st.caption('The sample of Crop Production of InVEST (a land cover of 30 m in Oregon, USA, with barley, wheat and '
		           'soybean) with the crop data of InVEST: the observed yields of Monfreda et al. (2008, '
		           'https://doi.org/10.1029/2007GB002947) and the percentile yields by climate bin of Mueller et al. '
		           f'(2012, https://doi.org/10.1038/nature11420), which the app downloads once (about '
		           f'{cropdata.SIZE_MB} MB) from the releases of InVEST.')
		if st.button('Create the example of Crop Production', key='crop_example'):
			try:
				if cropdata.model_data() is None:
					_download_crop_data()
				folder = projects.create_example('crop_production')
				go(page='Run', project=folder.name)
			except (ValueError, OSError) as e:
				st.error(f'Could not make it: {e}')
	with st.form('import'):
		st.subheader('Or import the parameters of InVEST Workbench')
		st.caption('A parameter set saved by InVEST Workbench (File > Save as > Parameters only, .invest.json) of '
		           'Carbon, Annual Water Yield, Seasonal Water Yield or Crop Production (percentile): its files, '
		           'tables and parameters become the recipe of a new project, which you can then complete or change '
		           'to data of MonitorEO. Its paths must be absolute (the default of the Workbench) for ecoser to find '
		           'the files on this computer.')
		up = st.file_uploader('Parameter set', type=['json'], key='import_file')
		if st.form_submit_button('Import'):
			if up is None:
				st.error('choose the parameter set (.invest.json)')
			else:
				try:
					folder, notes = projects.create_from_invest(None, up.getvalue(), up.name)
					st.session_state['import_notes'] = notes
					go(page='Study area and period', project=folder.name)
				except ValueError as e:
					st.error(str(e))
	existing = projects.projects()
	if existing:
		st.subheader('Your projects')
		for name, folder in existing.items():
			_project_row(name, folder)
	st.subheader('Models')
	for model in MODELS:
		with st.expander(model.replace('_', ' ').capitalize()):
			st.write(summary_of(model))


def _project_row(name, folder):
	"""A project in the list of the page Projects: what it models, its runs, and open, rename or delete it."""
	runs = projects.runs(folder)
	last = projects.status(runs[0]).get('state') if runs else 'no runs yet'
	try:
		model = (yaml.safe_load(projects.recipe_text(folder)) or {}).get('model', '?')
	except (OSError, yaml.YAMLError, AttributeError):
		model = '?'
	with st.expander(f"{name} · {str(model).replace('_', ' ')} · {len(runs)} run{'' if len(runs) == 1 else 's'} "
	                 f'(last: {last})'):
		if st.button('Open', key=f'open_{name}'):
			go(page='Study area and period', project=name)
		new = st.text_input('Name', value=name, key=f'rename_{name}',
		                    help='Letters, digits, - and _ (other characters become _).')
		if st.button('Rename', key=f'dorename_{name}', disabled=new.strip() == name):
			try:
				folder = projects.rename(folder, new)
				go(project=folder.name)
			except (ValueError, RuntimeError, OSError) as e:
				st.error(str(e))
		sure = st.checkbox('Delete this project, its files and its runs: they cannot be recovered',
		                   key=f'sure_{name}')
		if st.button('Delete project', key=f'delete_{name}', disabled=not sure):
			try:
				projects.delete(folder)
				st.rerun()
			except (ValueError, RuntimeError, OSError) as e:
				st.error(str(e))


AREA_WAYS = ('Draw on the map', 'Watersheds (HydroBASINS)', 'Protected area (WDPA)',
             'Administrative unit or municipality', 'Upload a vector file')


def page_study(folder):
	st.title(f'Study area and period of {folder.name}')
	notes = st.session_state.pop('import_notes', None)
	if notes:
		st.info('Imported from the parameters of InVEST Workbench (these notes are also at the top of the recipe):\n'
		        + '\n'.join(f'- {n}' for n in notes))
	st.write('First say where and when: the study area (polygons drawn on the map, watersheds of HydroBASINS, a '
	         'protected area, an administrative unit or a file of yours) becomes a vector file of the project, files/study_area.gpkg, '
	         'which the inputs of Earth Engine are downloaded over and the water models take as their watersheds; '
	         'the period is that of the variables that change in time (precipitation, evapotranspiration...). The '
	         'regions of MonitorEO are computed in Google Earth Engine with the account chosen in the sidebar.')
	try:
		raw = yaml.safe_load(projects.recipe_text(folder)) or {}
		if not isinstance(raw, dict):
			raise ValueError('the recipe is not a mapping of keys')
	except (yaml.YAMLError, ValueError) as e:
		st.error(f'The recipe cannot be read ({e}): correct it in the tab Recipe (YAML) of the page Recipe.')
		return
	try:
		study.check_monitoreo()
	except study.MonitoreoTooOld as e:
		_monitoreo_too_old(e)
	path = study.area_path(folder)
	current = None
	if path.exists() and study.is_area_file(raw.get('area')):
		try:
			current = study.summary(path)
		except ValueError as e:
			st.warning(str(e))
	st.subheader('1. Study area')
	if current:
		st.success(f"Study area: {current['features']} polygon{'' if current['features'] == 1 else 's'} "
		           f"({', '.join(str(n) for n in current['names'][:5])}{', ...' if current['features'] > 5 else ''}), "
		           f"{current['area_km2']:,.1f} km²; {study.describe_source(raw.get('area_source'))}.")
		if current['area_km2'] > study.LARGE_AREA_KM2:
			st.warning(f"A large area ({current['area_km2']:,.0f} km²): its downloads take long; consider a coarser "
			           'pixel.')
	elif isinstance(raw.get('area'), dict):
		st.info(f"The recipe has the region of MonitorEO {raw['area']} as its area (in the YAML). Choose it below to "
		        'make it a file of the project, which the water models need as their watersheds.')
	elif study.is_area_file(raw.get('area')) and not path.exists():
		st.info('Choose the study area of the project below.')
	elif raw.get('area'):
		st.info(f"The recipe has the area {raw['area']} (chosen on the page Recipe or in the YAML). Choose a study "
		        'area below to replace it.')
	way = st.radio('How', AREA_WAYS, horizontal=True, key=f'way_{folder.name}')
	choice = None  # (source, function to make the file)
	try:
		if way == AREA_WAYS[0]:
			st.caption('Draw one or more polygons or rectangles with the tools of the map (left); edit, move or remove '
			           'them with the same tools. The imagery of the layers button (right) helps to follow the terrain.')
			drawn = mapdraw.study_map(f'draw_{folder.name}', area=current['geojson'] if current else None,
			                          draw=True)['drawn']
			if drawn:
				n = len(drawn.get('features', []))
				st.write(f"{n} drawn polygon{'' if n == 1 else 's'}.")
				choice = ({'file': study.DRAWN_FILE}, lambda fc=drawn: study.save_geojson(folder, fc))
		elif way == AREA_WAYS[1]:
			choice = _basin_picker(folder, current)
		elif way == AREA_WAYS[2]:
			text = st.text_input('Name of the protected area (contains)', key=f'wdpa_{folder.name}',
			                     placeholder='e.g. Sierra Nevada')
			if text:
				found = _cached_find('wdpa', text)
				if found:
					label = st.selectbox('Protected areas found', [f[0] for f in found], key=f'wdpas_{folder.name}')
					region = dict(found)[label]
					choice = (region, lambda r=region: study.save_region(folder, r))
				else:
					st.info('No protected area of WDPA has that name.')
		elif way == AREA_WAYS[3]:
			c1, c2, c3 = st.columns([3, 2, 1])
			text = c1.text_input('Name (contains)', key=f'adm_{folder.name}', placeholder='e.g. Granada, Monachil')
			level = c2.selectbox('Level', (1, 2, 3), index=1, key=f'admlev_{folder.name}',
			                     format_func=lambda v: {1: '1: region, state (FAO GAUL)',
			                                            2: '2: province, district (FAO GAUL)',
			                                            3: '3: municipality of Spain (IGN)'}[v])
			country = c3.text_input('Country (ISO3)', key=f'admc_{folder.name}', placeholder='ESP')
			if text:
				found = _cached_find('admin', text, level, country.strip().upper() or None)
				if found:
					label = st.selectbox('Units found', [f[0] for f in found], key=f'adms_{folder.name}')
					region = dict(found)[label]
					choice = (region, lambda r=region: study.save_region(folder, r))
				else:
					st.info('No administrative unit has that name at that level.')
		elif way == AREA_WAYS[4]:
			ups = st.file_uploader('A zipped shapefile (.zip with .shp, .shx, .dbf and .prj), a GeoPackage or a '
			                       'GeoJSON; or the parts of a shapefile together', accept_multiple_files=True,
			                       type=[e.lstrip('.') for e in study.UPLOAD_EXTS], key=f'aup_{folder.name}')
			if ups:
				files = [(u.name, u.getvalue()) for u in ups]
				choice = ({'file': ', '.join(n for n, _ in files)}, lambda f=files: study.save_upload(folder, f))
	except Exception as e:  # noqa: BLE001 (Earth Engine: no connection, no account; an old monitoreo, said above)
		st.error(f'Could not search: {e}')
	if way not in AREA_WAYS[:2]:
		mapdraw.study_map(f'map_{folder.name}', area=current['geojson'] if current else None)
	c1, c2 = st.columns([2, 3])
	as_input = False
	if raw.get('model') in study.AREA_INPUTS:
		default = study.area_as_input(raw['model'], choice[0] if choice else raw.get('area_source'))
		as_input = c2.checkbox(f"Use it also as the {study.AREA_INPUTS[raw['model']].replace('_', ' ')} of the model",
		                       value=default, key=f'asin_{folder.name}_{AREA_WAYS.index(way)}')
		if raw['model'] in study.WATER_MODELS and not default:
			c2.caption(study.WHOLE_CATCHMENTS[0].upper() + study.WHOLE_CATCHMENTS[1:] + '.')
	if c1.button('Use as the study area', type='primary', disabled=choice is None, key=f'useb_{folder.name}'):
		with st.spinner('Making the area file (the regions of MonitorEO are downloaded from Earth Engine)...'):
			try:
				if not ({'file', 'bbox', 'geojson'} & set(choice[0])):  # a region of MonitorEO: Earth Engine
					study.connect(_ee_project())
				made = choice[1]()
				crs, res = study.grid_for(made, raw)
				study.apply_area(folder, json.loads(json.dumps(choice[0])), crs, res, as_input)
				st.session_state[f'study_msg_{folder.name}'] = (
					f"Saved files/study_area.gpkg: {made['features']} polygon(s), {made['area_km2']:,.1f} km². "
					f"Grid: CRS {crs}, pixel {res} m (change them below)."
					+ (f" Its polygons overlap over {made['overlap_km2']:,.1f} km²: as watersheds, the models would "
					   'count that area twice; join them or remove the overlap.' if made.get('overlap_km2', 0) > 0.01
					   else ''))
				st.rerun()
			except Exception as e:  # noqa: BLE001 (MonitoreoTooOld included: the button is at the top of the page)
				st.error(str(e))
	msg = st.session_state.pop(f'study_msg_{folder.name}', None)
	if msg:
		st.success(msg)
	if current:
		c1, c2, c3 = st.columns([2, 1, 1])
		crs = c1.text_input('CRS (projected, in metres)', value=str(raw.get('crs') or study.suggest_crs(current['bounds'])),
		                    key=f'scrs_{folder.name}', help=f"Suggested: {study.suggest_crs(current['bounds'])} (the UTM "
		                                                     'zone of the centre of the area).')
		try:
			res0 = float(raw.get('resolution') or study.suggest_resolution(current['area_km2']))
		except (TypeError, ValueError):
			res0 = 100.0
		res = c2.number_input('Pixel size (m)', min_value=1.0, max_value=100000.0, value=res0, key=f'sres_{folder.name}',
		                      help=f"Suggested: {study.suggest_resolution(current['area_km2'])} m (at most "
		                           f'{study.MAX_PIXELS / 1e6:.0f} million pixels).')
		if c3.button('Save grid', key=f'sgrid_{folder.name}', disabled=(crs, res) == (str(raw.get('crs')), res0)):
			study.apply_area(folder, raw.get('area_source', {'file': study.AREA_FILE}), crs.strip(), res, False)
			st.rerun()
	st.subheader('2. Study period')
	st.caption(study.PERIOD_MEANING.get(raw.get('model'), ''))
	per = raw.get('period') if isinstance(raw.get('period'), (list, tuple)) and len(raw['period']) == 2 else None
	presets = study.presets()
	options = list(presets) + ['Other']
	now = next((k for k, v in presets.items() if per and list(v) == [str(p) for p in per]), 'Other' if per else options[0])
	pick = st.radio('Period', options, index=options.index(now), horizontal=True, key=f'per_{folder.name}')
	if pick == 'Other':
		c1, c2 = st.columns(2)
		start = c1.text_input('Start (YYYY-MM-DD)', value=str(per[0]) if per else '', key=f'ps_{folder.name}')
		end = c2.text_input('End (YYYY-MM-DD)', value=str(per[1]) if per else '', key=f'pe_{folder.name}')
	else:
		start, end = presets[pick]
	try:
		start, end = study.check_period(start, end)
		for w in study.period_warnings(raw, start, end):
			st.warning(w)
		if st.button('Save period', disabled=per is not None and [start, end] == [str(p) for p in per],
		             key=f'sper_{folder.name}'):
			study.apply_period(folder, start, end)
			st.rerun()
	except ValueError as e:
		st.error(str(e))
	if current and raw.get('period'):
		st.info('Next: choose the data of each input and the tables on the page Recipe.')
		if st.button('Go to the recipe', key=f'gorec_{folder.name}'):
			go(page='Recipe')


def _ee_project():
	return projects.ee_project()


@st.cache_data(show_spinner='Searching...', ttl=3600)
def _find(kind, text, level=None, country=None, project=None):
	if kind == 'wdpa' or level in (1, 2):  # the municipalities of Spain need no Earth Engine
		study.connect(project)
	if kind == 'wdpa':
		return study.find_protected_areas(text)
	return study.find_admin_units(text, level, country)


def _cached_find(kind, text, level=None, country=None):
	return _find(kind, text.strip(), level, country, _ee_project())


@st.cache_data(show_spinner='Downloading the watersheds of HydroBASINS from Earth Engine...', ttl=3600)
def _basins(bbox, level, project=None):
	study.connect(project)
	return study.basins(list(bbox), level)


def _basin_picker(folder, current):
	"""Show the watersheds of HydroBASINS of a level in the view of the map and let the user select some: returns
	(region, function that saves them) or None."""
	st.caption('HydroBASINS (Lehner & Grill 2013, https://doi.org/10.1002/hyp.9740) divides the land into nested '
	           'watersheds, from level 1 (continents) to 12 (a few km²). Move the map to your study, press *Show the '
	           'watersheds of this view*, click the ones of your study (click again to drop one) and, to model a '
	           'whole catchment, keep every basin upstream. Its borders come from a DEM of about 450 m (15 arc-seconds) '
	           'and differ from those of the finer DEM of the model; the outlet of a watershed is that of its basin, '
	           'so for the catchment of a gauge choose level 12 or upload the catchment delineated on your DEM.')
	level = st.select_slider('Level of HydroBASINS', options=list(range(4, 13)), value=8, key=f'blev_{folder.name}')
	shown = st.session_state.get(f'bshown_{folder.name}')
	fc = None
	if shown:
		try:
			fc = _basins(shown[0], shown[1], _ee_project())
		except Exception as e:  # noqa: BLE001 (too many basins, or Earth Engine: the map stays, for another view)
			st.warning(f'Could not show the watersheds: {e}')
			st.session_state.pop(f'bshown_{folder.name}', None)
	if fc:
		for f in fc.get('features', []):
			p = f.setdefault('properties', {})
			p['name'] = f"HydroBASINS {p.get('HYBAS_ID')}: {p.get('SUB_AREA') or 0:,.0f} km², upstream " \
			            f"{p.get('UP_AREA') or 0:,.0f} km²"
	state = mapdraw.study_map(f'bmap_{folder.name}', area=current['geojson'] if current else None, basins=fc,
	                          ask_view='Show the watersheds of this view', bounds=current['bounds'] if current else None)
	if state['view'] and (tuple(round(x, 4) for x in state['view']), level) != (shown or (None, None)):
		st.session_state[f'bshown_{folder.name}'] = (tuple(round(x, 4) for x in state['view']), level)
		st.rerun()
	if shown and shown[1] != level:
		st.info('Press *Show the watersheds of this view* again for the watersheds of this level.')
	known = {int(f['properties']['HYBAS_ID']) for f in (fc or {}).get('features', [])}
	ids = [i for i in state['selected'] if i in known]
	if len(ids) < len(state['selected']):
		st.caption('Only the selected watersheds of the view shown count: show a view with all of them.')
	upstream = st.checkbox('With every basin upstream of each one (the whole catchment that drains into it)', value=True,
	                       key=f'bup_{folder.name}')
	if not ids:
		if fc:
			st.info('Click the watersheds of your study on the map.')
		return None
	st.write(f"Selected: {', '.join(str(i) for i in ids)}")
	region = study.basin_region(ids, upstream)
	return region, lambda r=region: study.save_region(folder, r)


def _monitoreo_too_old(e):
	"""Say that the installed monitoreo cannot make the study areas, with a button that installs its latest release."""
	st.error(f'{e}.')
	if st.button('Update monitoreo now', key='update_monitoreo'):
		from ecoser import update
		with st.spinner('Installing the latest release of monitoreo...'):
			try:
				before = update.installed()
				after = update.ensure_latest(install=True, log=lambda *a: None)
				if after == before:
					st.warning(f'monitoreo {before} is its latest release, which cannot make them yet: wait for the next '
					           'one (or draw the area, upload it or give a rectangle, which need no monitoreo).')
				else:
					st.success(f'Installed monitoreo {after}: close the app and open it again to use it.')
			except Exception as err:  # noqa: BLE001
				st.error(f'Could not update it: {err}')

def page_recipe(folder):
	st.title(f'Recipe of {folder.name}')
	st.write('The recipe says which model runs, over which area, on which grid and with which data. Each input comes '
	         'from Earth Engine (a source of the example recipes of ecoser, or any variable of the catalog of '
	         'MonitorEO) or is a file of yours; each table is one of ecoser or yours. Choose them in the form, or '
	         'edit the YAML. The wiki explains every key and parameter: '
	         '[Recipes](https://github.com/monitoreo-obsnev/ecoser/wiki/Recipes), '
	         '[Parameters](https://github.com/monitoreo-obsnev/ecoser/wiki/Parameters).')
	left, right = st.columns([3, 2])
	with right:
		st.subheader('Your files')
		ups = st.file_uploader('Upload data and tables (vectors as GeoPackage, rasters as GeoTIFF, tables as CSV)',
		                       accept_multiple_files=True, key=f'up_{folder.name}')
		saved = st.session_state.setdefault('saved_uploads', set())
		for up in ups or []:
			if (folder.name, up.file_id) in saved:  # each upload once, not at every rerun
				continue
			try:
				rel = projects.save_upload(folder, up.name, up.getvalue())
				saved.add((folder.name, up.file_id))
				st.success(f'Saved as {rel}: choose it in the form.')
			except ValueError as e:
				st.error(str(e))
		files = sorted(p for p in (folder / 'files').glob('*') if p.is_file())
		st.write('\n'.join(f'- files/{p.name} ({p.stat().st_size / 1e6:.1f} MB)' for p in files) or 'No files yet.')
		if files:
			c1, c2 = st.columns([3, 1])
			gone = c1.selectbox('Remove a file', ['—'] + [p.name for p in files], key=f'rm_{folder.name}',
			                    label_visibility='collapsed')
			if c2.button('Remove', disabled=gone == '—', key=f'rmb_{folder.name}'):
				(folder / 'files' / gone).unlink()
				st.rerun()
		st.subheader('Check')
		r, problems = projects.check(folder)
		if problems:
			st.error('The recipe has problems:\n\n' + '\n'.join(f'- {p}' for p in problems))
		else:
			st.success('The recipe and its tables are ready to run.')
		if r is not None:
			from ecoser import cli
			said = cli.warnings(r)
			if said:
				st.warning('Where the values come from:\n\n' + '\n'.join(f'- {w}' for w in said)
				           + ('' if problems else '\n\nIt runs, but its results cannot be traced to these values.'))
			for w in fetch.coverage_warnings(r):
				st.warning(w)
			_inputs_table(r)
			with st.expander('What MonitorEO will download (its recipe)'):
				try:
					st.json(fetch.monitoreo_recipe(r))
				except ValueError as e:
					st.error(str(e))
	with left:
		form_tab, yaml_tab = st.tabs(['Inputs and tables', 'Recipe (YAML)'])
		with form_tab:
			_recipe_form(folder)
		with yaml_tab:
			text = projects.recipe_text(folder)
			new = st.text_area('recipe.yaml', value=text, height=560, key=f'yaml_{folder.name}_{hash(text)}')
			if st.button('Save', type='primary', disabled=new == text):
				try:
					projects.save_recipe(folder, new)
					st.rerun()
				except ValueError as e:
					st.error(str(e))


def _recipe_form(folder):
	"""The form of the inputs and tables of the recipe: for each input, a source of the example recipes, a variable
	of the catalog of MonitorEO or a file of the project; for each table, one of ecoser or a file of the project."""
	try:
		raw = yaml.safe_load(projects.recipe_text(folder)) or {}
	except yaml.YAMLError as e:
		st.error(f'The YAML has an error: correct it in the tab Recipe (YAML). {e}')
		return
	model = raw.get('model')
	if model not in MODELS:
		st.error('Give the model in the tab Recipe (YAML).')
		return
	m = MODELS[model]
	# the widgets start again from the recipe whenever it changes on disk (e.g. saved in the tab YAML)
	key = f'{folder.name}_{zlib.crc32(projects.recipe_text(folder).encode()):08x}_'
	r = {**raw, 'inputs': dict(raw.get('inputs') or {}), 'tables': dict(raw.get('tables') or {})}
	st.markdown(f'**Model**: {model.replace("_", " ")}. {summary_of(model)}')
	st.markdown('**Study area and grid**')
	c1, c2, c3 = st.columns(3)
	vectors = sources.project_files(folder, ('.gpkg', '.geojson', '.json', '.shp'))
	area = raw.get('area')
	if isinstance(area, str) or area is None:
		opts = sorted(set(vectors + ([area] if area else [])))
		if opts:
			r['area'] = c1.selectbox('Area (a vector file)', opts, index=opts.index(area) if area in opts else 0,
			                         key=key + 'area')
		else:
			c1.warning('Upload the vector of the study area.')
	else:
		c1.write(f'Area: region of MonitorEO {area} (edit it in the YAML)')
	r['crs'] = c2.text_input('CRS (projected, in metres)', value=str(raw.get('crs') or 'EPSG:25830'), key=key + 'crs')
	try:
		res = float(raw.get('resolution') or 100)
	except (TypeError, ValueError):
		res = 100.0
	res = c3.number_input('Pixel size (m)', min_value=1.0, max_value=100000.0, value=res, key=key + 'res')
	r['resolution'] = int(res) if float(res).is_integer() else res
	per = raw.get('period')
	if not (isinstance(per, (list, tuple)) and len(per) == 2):
		per = ['1991-01-01', '2020-12-31']
	c1, c2 = st.columns(2)
	start = c1.text_input('Period: start (YYYY-MM-DD)', value=str(per[0]), key=key + 'p0')
	end = c2.text_input('Period: end', value=str(per[1]), key=key + 'p1')
	period = [start, end]
	st.markdown('**Inputs**')
	catalog = sources.catalog_variables()
	for name, spec in m.INPUTS.items():
		current = raw['inputs'].get(name) if isinstance(raw.get('inputs'), dict) else None
		examples = sources.example_sources(model, name)
		categorical = spec.get('categorical')
		vector = spec.get('kind') == 'vector'  # monitoreo downloads rasters: vectors are files
		choices = ([] if vector else (['example'] if examples else []) + (['catalog'] if catalog and not categorical
		                                                                   else []) + ['ee']) + ['file']
		if spec.get('optional'):
			choices.append('none')
		if current is None:
			now = 'none' if spec.get('optional') else choices[0]
		elif 'file' in current:
			now = 'file'
		elif current in examples:
			now = 'example'
		elif 'index' in current:
			now = 'catalog'
		elif 'ee' in choices:
			now = 'ee'
		else:
			now = 'example' if examples else 'catalog'
			if current not in examples:
				examples = [current] + examples  # a source written in the YAML stays available
		unit = spec.get('unit')
		head = f"{name}{' (monthly)' if spec.get('monthly') else ''}{f' [{unit}]' if unit else ''}"
		names = {'example': 'Earth Engine: source of ecoser', 'catalog': 'Earth Engine: catalog of MonitorEO',
		         'ee': 'Earth Engine: any dataset', 'file': 'my file', 'none': 'not used'}
		_help_line(model, 'input', name)
		with st.expander(head + f': {names[now]}', expanded=False):
			how = st.radio('Source', choices, index=choices.index(now) if now in choices else 0,
			               format_func=names.get, horizontal=True, key=key + 'how_' + name)
			if how == 'example':
				pick = st.selectbox('Source', examples, format_func=sources.label, key=key + 'ex_' + name,
				                    index=examples.index(current) if current in examples else 0)
				r['inputs'][name] = pick
				st.caption('As chosen and documented in the example recipes of ecoser (see the wiki page Data).')
			elif how == 'catalog':
				labels = [c[0] for c in catalog]
				was = next((i for i, c in enumerate(catalog) if current and c[1]['index'] == current.get('index')
				            and c[1]['sensor'] == current.get('sensor')
				            and (current.get('ref') is None or c[1]['ref'] == current.get('ref'))), 0)
				i = labels.index(st.selectbox('Variable', labels, index=was, key=key + 'cat_' + name))
				cur = current if current and 'index' in current else None
				new = sources.catalog_spec(catalog[i][1], cur, examples[0] if examples else None,
				                           spec.get('monthly'), unit=unit)
				new['metric'] = st.selectbox('Metric over the period', sources.METRICS,
				                             index=sources.METRICS.index(new['metric'])
				                             if new['metric'] in sources.METRICS else 0, key=key + 'met_' + name)
				r['inputs'][name] = new
				st.warning(f"Unit of this variable: {catalog[i][2] or 'not given'}. The model needs "
				           f"{unit or 'the values its documentation gives'}: ecoser does not convert units, so "
				           'check that they agree.')
			elif how == 'ee':
				cur = current if current and ('image' in current or 'collection' in current) else {}
				c1, c2 = st.columns(2)
				kind = c1.radio('Kind', ('image', 'collection'), horizontal=True, key=key + 'eek_' + name,
				                index=1 if 'collection' in cur else 0,
				                help='image: a fixed layer (DEM, land cover); collection: a series of images, '
				                     'aggregated over the period with the metric')
				ident = c2.text_input('Earth Engine ID', value=cur.get(kind, ''), key=key + 'eei_' + name,
				                      placeholder='e.g. COPERNICUS/DEM/GLO30_2024_1')
				c1, c2, c3 = st.columns(3)
				band = c1.text_input('Band', value=str(cur.get('band', '')), key=key + 'eeb_' + name)
				# the keys of the YAML that the form does not show (offset, quality, resample...) are kept
				new = {k: v for k, v in cur.items() if k not in ('image', 'collection', 'band')}
				new = {kind: ident.strip(), 'band': band.strip(), **new}
				if categorical:
					new['categorical'] = True
					c2.caption('Class codes: never interpolated nor averaged (the majority class on bigger pixels).')
				else:
					sc = c2.text_input('Scale of the band', value=str(cur.get('scale', '')), key=key + 'ees_' + name,
					                   help='the factor that turns the stored values into physical values')
					un = c3.text_input('Unit (UDUNITS)', value=str(cur.get('unit', unit or '')),
					                   key=key + 'eeu_' + name)
					new.pop('scale', None)
					new.pop('unit', None)
					if sc.strip():
						try:
							new['scale'] = float(sc)
						except ValueError:
							st.error('The scale must be a number.')
					if un.strip():
						new['unit'] = un.strip()
					if kind == 'collection':
						new.setdefault('metric', 'sum' if spec.get('monthly') and unit == 'mm' else 'mean')
						new.setdefault('temporal', 'annual')
						new.setdefault('interannual', 'mean')
						new['metric'] = st.selectbox('Metric over the period', sources.METRICS,
						                             index=sources.METRICS.index(new['metric'])
						                             if new['metric'] in sources.METRICS else 0,
						                             key=key + 'eem_' + name)
				if ident.strip() and band.strip():
					r['inputs'][name] = new
				else:
					st.warning('Give the ID and the band.')
				st.caption('Any dataset of the Earth Engine catalog, of the community catalog or of a project the '
				           'account can read; MonitorEO downloads it on the grid of the recipe. Cite it with the '
				           'results, and check that its unit is the one the model needs.')
			elif how == 'file':
				chosen = _upload_here(folder, name, sources.upload_exts(spec), sources.file_exts(spec))
				files = sources.project_files(folder, sources.file_exts(spec))
				if current and 'file' in current and current['file'] not in files:
					files = [current['file']] + files
				if chosen:  # the selectbox below shows it: first, and its value set before it is drawn
					files = [chosen] + [p for p in files if p != chosen]
					st.session_state[key + 'file_' + name] = chosen
				if files:
					f = st.selectbox('File', files, key=key + 'file_' + name,
					                 index=0 if chosen else files.index(current['file'])
					                 if current and current.get('file') in files else 0)
					r['inputs'][name] = {'file': f}
				else:
					st.warning('Upload the file just above.')
					r['inputs'].pop(name, None)
			else:
				r['inputs'].pop(name, None)
	if raw.get('period') or any(isinstance(v, dict) and ('collection' in v or 'index' in v)
	                            for v in r['inputs'].values()):
		r['period'] = period  # only for the variables that change in time
	st.markdown('**Parameter tables**')
	if model == 'crop_production':
		_crop_data_setting(m)
	for name, spec in m.TABLES.items():
		current = raw['tables'].get(name) if isinstance(raw.get('tables'), dict) else None
		opts = sources.table_options(model, name)
		mine = sources.project_files(folder, ('.csv',))
		values = [v for _, v in opts] + mine
		labels = [lab for lab, _ in opts] + [f'{p} (my table)' for p in mine]
		if current is not None and current not in values:
			values.insert(0, current)
			labels.insert(0, sources.label_built(current) if isinstance(current, dict) else f'{current} (in the YAML)')
		up_key = key + 'tab_' + name
		_help_line(model, 'table', name)
		new = _upload_here(folder, name, ('.csv',), ('.csv',))
		if new:  # the selectbox below shows it: first, and its value set before it is drawn
			lab = labels[values.index(new)] if new in values else f'{new} (my table)'
			pairs = [(v, la) for v, la in zip(values, labels) if v != new]
			values, labels = [new] + [v for v, _ in pairs], [lab] + [la for _, la in pairs]
			st.session_state[up_key] = lab
		if not values:
			st.warning(f'{name}: upload a table with the columns {", ".join(spec["columns"])}.')
			continue
		i = labels.index(st.selectbox(f'{name} (columns {", ".join(spec["columns"])})', labels,
		                              index=0 if new else values.index(current) if current in values else 0,
		                              key=up_key))
		r['tables'][name] = values[i]
	if m.PARAMETERS:
		st.markdown('**Parameters**')
		r['parameters'] = dict(raw.get('parameters') or {})
		for name, spec in m.PARAMETERS.items():
			now = r['parameters'].get(name)
			help_ = helps.text(model, 'parameter', name) + (f" Unit: {spec['unit']}." if spec.get('unit') else '')
			_help_line(model, 'parameter', name)
			if 'options' in spec:
				r['parameters'][name] = st.selectbox(name, spec['options'], help=help_, key=key + 'par_' + name,
				                                     index=spec['options'].index(now) if now in spec['options'] else 0)
				continue
			text = st.text_input(name, value='' if now is None else str(now), help=help_, key=key + 'par_' + name)
			if text.strip():
				try:
					r['parameters'][name] = yaml.safe_load(text)
				except yaml.YAMLError:
					r['parameters'][name] = text.strip()
			else:
				r['parameters'].pop(name, None)
		if not r['parameters'] and 'parameters' not in raw:
			r.pop('parameters')
	if r != raw:
		st.info('Changes not saved yet.')
	if st.button('Save the recipe', type='primary', disabled=r == raw, key=key + 'save'):
		sources.write(folder, r)
		st.rerun()


def _help_line(model, kind, name):
	"""The explanation of the input, table or parameter NAME of MODEL, with the link to its section of the wiki."""
	t = helps.text(model, kind, name)
	if t:
		st.caption(f'**{name}**: {t} [More in the wiki]({helps.url(model, name)})')


def _upload_here(folder, name, exts, pick_exts):
	"""An uploader for the input or table NAME: saves its files in files/ (each upload once) and returns the one to
	choose (files/NAME) when it has just been saved, else None. EXTS: the extensions it takes; PICK_EXTS: those of
	the file to choose (the .shp of a shapefile and its .shx, .dbf, .prj)."""
	several = len(exts) > len(pick_exts)
	ups = st.file_uploader(f"Upload {'the files' if several else 'a file'} of {name} ({', '.join(exts)})",
	                       type=[e.lstrip('.') for e in exts], accept_multiple_files=several,
	                       key=f'upl_{folder.name}_{name}')
	ups = [u for u in (ups if several else [ups]) if u is not None]
	done = st.session_state.setdefault('saved_uploads', set())
	new = []
	for up in ups:
		if (folder.name, up.file_id) in done:
			continue
		done.add((folder.name, up.file_id))  # once, also when it cannot be saved (its error is said once)
		try:
			target = projects.upload_name(up.name)
			if (Path(folder) / target).exists():
				st.warning(f'{target} was there: replaced by {up.name} (the inputs that use it get the new file).')
			new.append(projects.save_upload(folder, up.name, up.getvalue()))
			if Path(new[-1]).name != up.name:
				st.caption(f'{up.name} saved as {new[-1]}' + (' (a table month,path must list it by this name)'
				                                              if several and '.csv' in exts else ''))
		except ValueError as e:
			st.error(str(e))
	chosen = sources.pick_upload(new, pick_exts)
	if new and chosen is None:  # a shapefile completed later: its .shp is in files/ already
		chosen = sources.pick_upload([f'files/{Path(p).stem}{e}' for p in new for e in pick_exts
		                              if (Path(folder) / 'files' / f'{Path(p).stem}{e}').exists()], pick_exts)
	if new and chosen is None:
		st.warning(f"Saved {', '.join(new)}; upload also the file with {' or '.join(pick_exts)}.")
	elif chosen:
		st.success(f'Saved as {chosen}' + (f" (with {', '.join(p for p in new if p != chosen)})"
		                                   if len(new) > 1 else '') + ': chosen below; save the recipe.')
	return chosen


def _crop_data_setting(m):
	"""The InVEST crop data folder (a setting of the app, for every project): the yields and nutrients of the crops
	that the Natural Capital Alliance distributes with the sample data of InVEST (CropProduction/model_data), which
	ecoser does not ship (their licence has to be checked before they are redistributed)."""
	s = projects.settings()
	folder = st.text_input('InVEST crop data folder', value=s.get('crop_data', ''),
	                       placeholder='e.g. /Users/me/invest-sample-data/CropProduction/model_data',
	                       help='The folder model_data of the sample data CropProduction of InVEST (Workbench: '
	                            'Download sample data), or the folder that holds it. Its tables become the options '
	                            'of the tables below.')
	if folder.strip() != s.get('crop_data', ''):
		projects.save_settings({**s, 'crop_data': folder.strip()})
	if folder.strip():
		found = m.crop_data_tables(folder.strip())
		if found:
			st.caption(f"Found in it: {', '.join(Path(p).name for p in found.values())}.")
		else:
			st.warning(f"No table of the crop data of InVEST in it ({', '.join(m.CROP_DATA.values())}).")
	if not (folder.strip() and m.crop_data_tables(folder.strip())):
		if st.button(f'Download the crop data of InVEST (about {cropdata.SIZE_MB} MB)', key='crop_download'):
			try:
				_download_crop_data()
				st.rerun()
			except (ValueError, OSError) as e:
				st.error(f'Could not download them: {e}')


def _download_crop_data():
	"""Download the crop data of InVEST (cropdata.download) with a progress bar; they become the setting crop_data."""
	bar = st.progress(0.0, text='Downloading the crop data of InVEST...')
	cropdata.download(progress=lambda done, total: bar.progress(min(done / total, 1.0) if total else 0.0,
	                                                            text=f'Downloading the crop data of InVEST: '
	                                                                 f'{done / 1e6:.0f} MB'))
	bar.empty()


def _inputs_table(r):
	m = MODELS[r['model']]
	rows = []
	for name, spec in m.INPUTS.items():
		src = r['inputs'].get(name)
		if src is None:
			source = 'not given' + (' (optional)' if spec.get('optional') else '')
		elif 'file' in src:
			source = f"file {Path(src['file']).name}"
		else:
			source = 'Earth Engine: ' + str(src.get('collection') or src.get('image') or src.get('index') or src)
		rows.append({'input': name, 'source': source, 'unit': spec.get('unit', ''),
		             'monthly': 'yes' if spec.get('monthly') else ''})
	st.dataframe(rows, hide_index=True, width='stretch')


def page_run(folder):
	st.title(f'Run {folder.name}')
	r, problems = projects.check(folder)
	if problems:
		st.error('Correct the recipe first (page Recipe):\n\n' + '\n'.join(f'- {p}' for p in problems))
		return
	project = projects.ee_project()
	ee = fetch.ee_inputs(r)
	if ee and r.get('project') and r.get('project') != project:
		st.warning(f"The recipe names the Earth Engine project {r['project']}, but the app computes with the account "
		           'chosen in the sidebar. To use that project, choose "my Earth Engine project" and write it there.')
	if ee:
		where = (f'your Earth Engine project **{project}**' if project else
		         f'the **shared account of MonitorEO** (project {projects.SHARED_PROJECT}), whose quota belongs to '
		         'everyone')
		st.info(f'This run computes in Google Earth Engine, with {where}: it downloads {len(ee)} inputs '
		        f"({', '.join(ee)}) with MonitorEO. Then natcap.invest runs on this computer.")
	else:
		st.info('Every input is a local file: this run does not use Earth Engine.')
	update = st.checkbox('Install the latest release of MonitorEO before downloading (recommended)', value=True,
	                     disabled=not ee)
	active = projects.active()
	if st.button('Run', type='primary', disabled=active is not None):
		try:
			projects.start(folder, project, update=update)
			st.rerun()
		except (RuntimeError, ValueError, OSError) as e:
			st.error(str(e))
	if active is not None and active.parent.parent != folder:
		st.warning(f'A run of the project {active.parent.parent.name} is in progress: one run at a time.')
	runs = projects.runs(folder)
	if runs:
		_live(runs[0])


@st.fragment(run_every=2)
def _live(run):
	s = projects.status(run)
	state = s.get('state')
	st.subheader(f'Run {run.name}: {state}')
	if state == 'running':
		if st.button('Cancel the run'):
			projects.cancel(run)
			st.rerun()
	elif state == 'done':
		st.success('Done: see its results on the page Results.')
	elif state in ('failed', 'interrupted', 'cancelled'):
		st.error(s.get('error') or f'The run was {state}.')
	st.code(projects.log_tail(run) or '(no messages yet)', language=None)


def _with_units(rows, spec):
	"""The rows (dictionaries) of a vector or a table with the unit of each column that InVEST describes in its name,
	e.g. precip_mn (mm)."""
	fields = (spec or {}).get('fields') or {}
	low = {k.lower(): u for k, u in fields.items()}
	return [{(f'{k} ({low[k.lower()]})' if k.lower() in low else k): v for k, v in r.items()} for r in rows]


def page_results(folder):
	st.title(f'Results of {folder.name}')
	runs = projects.runs(folder)
	if not runs:
		st.write('No runs yet.')
		return
	run = st.selectbox('Run', runs, format_func=lambda p: f'{p.name} ({projects.status(p).get("state")})')
	s = projects.status(run)
	try:  # the model and the results suffix of InVEST (the name of the recipe) of the run, for the units of its outputs
		ran = yaml.safe_load((run / 'recipe.yaml').read_text(encoding='utf-8')) or {}
	except (OSError, yaml.YAMLError):
		ran = {}
	model, suffix = ran.get('model'), str(ran.get('name') or '')
	info = run / 'workspace' / 'ecoser_run.json'
	if info.exists():
		v = json.loads(info.read_text(encoding='utf-8'))
		st.caption(f"Model {v.get('model')} · ecoser {v.get('ecoser')} · monitoreo {v.get('monitoreo')} · "
		           f"natcap.invest {v.get('natcap.invest')} · "
		           + (f"Earth Engine project {s['project']}" if s.get('project') else 'no Earth Engine'))
	if s.get('state') != 'done':
		st.warning(f"This run is {s.get('state')}: its outputs may be missing or incomplete.")
	out = results.outputs(run / 'workspace')
	tab_r, tab_v, tab_t, tab_f = st.tabs(['Rasters', 'Vectors (by watershed or polygon)', 'Tables', 'Files'])
	with tab_r:
		if not out['rasters']:
			st.write('No rasters.')
		else:
			p = st.selectbox('Raster', out['rasters'], format_func=lambda x: x.relative_to(run / 'workspace').as_posix())
			try:
				spec = results.output_spec(model, run / 'workspace', p, suffix) or {}
				units = spec.get('units')
				unit = f' {units}' if units and units != '1' else ''
				img, (lo, hi) = results.preview(p)
				c1, c2 = st.columns([3, 1])
				if spec.get('about'):
					c1.caption(f"{spec['about']} Unit: {units or 'none (classes or codes)'}.")
				c1.image(img, width='stretch')
				c1.image(results.colourbar(), caption=f'{lo:.4g}{unit} (2nd percentile) to {hi:.4g}{unit} (98th '
				                                      'percentile)', width=300)
				sm = results.summary(p)
				rows = [{'statistic': 'unit', 'value': units or ('none' if spec else 'unknown')}]
				rows += [{'statistic': k, 'value': f'{v:.6g}' if isinstance(v, float) else str(v)}
				         for k, v in sm.items()]
				tot = results.total(sm, units)
				if tot:
					rows.append({'statistic': f'total ({tot[1]})', 'value': f'{tot[0]:.6g}'})
				c2.dataframe(rows, hide_index=True)
				c2.caption('Values as InVEST wrote them, with the unit of its description of the output; sum: of the '
				           'pixel values; total: over the area of the pixels. Pixel-level values of these models are not '
				           'validated: interpret aggregates by watershed or polygon.')
			except Exception as e:  # noqa: BLE001
				st.error(f'{type(e).__name__}: {e}')
	with tab_v:
		if not out['vectors']:
			st.write('No vectors.')
		for p in out['vectors']:
			st.markdown(f"**{p.relative_to(run / 'workspace').as_posix()}**")
			try:
				cols, rows = results.vector_table(p)
				st.dataframe(_with_units(rows, results.output_spec(model, run / 'workspace', p, suffix)),
				             hide_index=True, width='stretch')
			except Exception as e:  # noqa: BLE001
				st.error(f'{type(e).__name__}: {e}')
	with tab_t:
		if not out['tables']:
			st.write('No tables.')
		for p in out['tables']:
			st.markdown(f"**{p.relative_to(run / 'workspace').as_posix()}**")
			try:
				st.dataframe(_with_units(tables.read(p), results.output_spec(model, run / 'workspace', p, suffix)),
				             hide_index=True, width='stretch')
			except Exception as e:  # noqa: BLE001
				st.error(f'{type(e).__name__}: {e}')
	with tab_f:
		size = results.size(run)
		st.write(f'The folder of this run ({size / 1e6:.1f} MB) holds the recipe as it ran (recipe.yaml), its log '
		         '(run.log), the inputs as InVEST read them (workspace/inputs) and every output of InVEST, with '
		         'ecoser_run.json (the versions and arguments, to repeat it).')
		c1, c2, c3 = st.columns(3)
		if c1.button('Open the folder'):
			results.open_folder(run)
		zkey = f'zip_{run}'
		if size >= 500e6:
			c2.caption('Too big to download from here: open the folder.')
		elif zkey in st.session_state:
			c2.download_button('Download the zip', st.session_state[zkey], file_name=f'{folder.name}_{run.name}.zip',
			                   mime='application/zip')
		elif c2.button('Prepare a zip'):
			st.session_state[zkey] = results.zip_run(run)
			st.rerun()
		if c3.button('Delete this run', disabled=s.get('state') == 'running'):
			try:
				projects.delete_run(run)
				st.session_state.pop(zkey, None)
				st.rerun()
			except RuntimeError as e:
				st.error(str(e))


def page_tables():
	st.title('Parameter tables')
	st.write('The parameter tables are the scientific product of ecoser: every row carries its source (DOI when there '
	         'is one) and its scope, and there are no default values without a source. Templates (*_plantilla.csv) '
	         'have only the header: fill them with values for your area and their sources. See the wiki page '
	         '[Parameter tables](https://github.com/monitoreo-obsnev/ecoser/wiki/Parameter-tables).')
	files = sorted(Path(tables.ROOT).glob('*.csv'))
	p = st.selectbox('Table', files, format_func=lambda x: x.name)
	rows = tables.read(p)
	st.caption(f'{len(rows)} rows')
	st.dataframe(rows, hide_index=True, width='stretch')
	st.download_button('Download', p.read_bytes(), file_name=p.name, mime='text/csv')


def page_about():
	st.title('About ecoser')
	st.write('ecoser runs the Annual Water Yield, Seasonal Water Yield, Carbon and Crop Production models of '
	         'natcap.invest (Apache-2.0) with inputs that MonitorEO downloads from Google Earth Engine. It is free '
	         'software (GPL-3.0-or-later) of the OBSNEV, University of Granada.')
	st.warning(DISCLAIMER)
	st.write('- Code and issues: https://github.com/monitoreo-obsnev/ecoser\n'
	         '- Documentation: https://github.com/monitoreo-obsnev/ecoser/wiki\n'
	         '- MonitorEO: https://github.com/monitoreo-obsnev/monitoreo\n'
	         '- InVEST: https://naturalcapitalalliance.stanford.edu/software/invest')
	st.write('The data that a run downloads keep their licences; the README and metadata that MonitorEO writes with '
	         'each input (in workspace/inputs/monitoreo) cite them. Cite natcap.invest and the sources of the '
	         'parameter tables with the results.')


page = sidebar()
folder = current_project()
if page == 'Projects' or (folder is None and page not in ('Parameter tables', 'About')):
	if page not in ('Projects',):
		st.info('Create a project first.')
	page_projects()
elif page == 'Study area and period':
	page_study(folder)
elif page == 'Recipe':
	page_recipe(folder)
elif page == 'Run':
	page_run(folder)
elif page == 'Results':
	page_results(folder)
elif page == 'Parameter tables':
	page_tables()
else:
	page_about()
