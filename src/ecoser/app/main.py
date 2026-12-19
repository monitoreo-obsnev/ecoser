"""The interface of the desktop app of ecoser (Streamlit): projects, their recipe and files, the runs, their results,
the parameter tables and what the app is. Run it with the launcher (python -m ecoser.app.launcher); the recipe, its
checks and the run are those of the command line (recipe.load, cli.problems, fetch.monitoreo_recipe, run.run)."""

import json
import sys
import zlib
from pathlib import Path

import streamlit as st
import yaml

if __package__ in (None, ''):  # Streamlit runs this file as a script: import the package by its name
	sys.path.insert(0, str(Path(__file__).resolve().parents[2]))
from ecoser import __version__, fetch, tables  # noqa: E402
from ecoser.app import projects, results, sources  # noqa: E402
from ecoser.models import MODELS  # noqa: E402

ASSETS = Path(__file__).resolve().parent / 'assets'
st.set_page_config(page_title='ecoser', page_icon=str(ASSETS / 'icon.png'), layout='wide')
PAGES = ('Projects', 'Recipe', 'Run', 'Results', 'Parameter tables', 'About')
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
	with st.form('new'):
		st.subheader('New project')
		c1, c2 = st.columns(2)
		name = c1.text_input('Name', placeholder='e.g. sierra_nevada_carbon')
		tpl = c2.selectbox('Start from the example recipe', list(projects.templates()))
		if st.form_submit_button('Create project', type='primary'):
			try:
				folder = projects.create(name, tpl)
				go(page='Recipe', project=folder.name)
			except ValueError as e:
				st.error(str(e))
	st.subheader('Models')
	for model in MODELS:
		with st.expander(model.replace('_', ' ').capitalize()):
			st.write(summary_of(model))
	existing = projects.projects()
	if existing:
		st.subheader('Your projects')
		for name, folder in existing.items():
			runs = projects.runs(folder)
			last = projects.status(runs[0]).get('state') if runs else 'no runs yet'
			st.write(f"**{name}**: {len(runs)} run{'' if len(runs) == 1 else 's'} (last: {last})")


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
				files = sources.project_files(folder, sources.file_exts(spec))
				if current and 'file' in current and current['file'] not in files:
					files = [current['file']] + files
				if files:
					f = st.selectbox('File', files, key=key + 'file_' + name,
					                 index=files.index(current['file']) if current and current.get('file') in files
					                 else 0)
					r['inputs'][name] = {'file': f}
				else:
					st.warning('Upload the file first (on the right).')
					r['inputs'].pop(name, None)
			else:
				r['inputs'].pop(name, None)
	if raw.get('period') or any(isinstance(v, dict) and ('collection' in v or 'index' in v)
	                            for v in r['inputs'].values()):
		r['period'] = period  # only for the variables that change in time
	st.markdown('**Parameter tables**')
	for name, spec in m.TABLES.items():
		current = raw['tables'].get(name) if isinstance(raw.get('tables'), dict) else None
		opts = sources.table_options(model, name)
		mine = sources.project_files(folder, ('.csv',))
		values = [v for _, v in opts] + mine
		labels = [lab for lab, _ in opts] + [f'{p} (my table)' for p in mine]
		if current is not None and current not in values:
			values.insert(0, current)
			labels.insert(0, sources.label_built(current) if isinstance(current, dict) else f'{current} (in the YAML)')
		if not values:
			st.warning(f'{name}: upload a table with the columns {", ".join(spec["columns"])}.')
			continue
		i = labels.index(st.selectbox(f'{name} (columns {", ".join(spec["columns"])})', labels,
		                              index=values.index(current) if current in values else 0,
		                              key=key + 'tab_' + name))
		r['tables'][name] = values[i]
	if m.PARAMETERS:
		st.markdown('**Parameters**')
		r['parameters'] = dict(raw.get('parameters') or {})
		for name, spec in m.PARAMETERS.items():
			now = r['parameters'].get(name)
			help_ = sources.PARAMETER_HELP.get(name, '') + (f" Unit: {spec['unit']}." if spec.get('unit') else '')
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


def page_results(folder):
	st.title(f'Results of {folder.name}')
	runs = projects.runs(folder)
	if not runs:
		st.write('No runs yet.')
		return
	run = st.selectbox('Run', runs, format_func=lambda p: f'{p.name} ({projects.status(p).get("state")})')
	s = projects.status(run)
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
				img, (lo, hi) = results.preview(p)
				c1, c2 = st.columns([3, 1])
				c1.image(img, width='stretch')
				c1.image(results.colourbar(), caption=f'{lo:.4g} (2nd percentile) to {hi:.4g} (98th percentile)',
				         width=300)
				sm = results.summary(p)
				c2.dataframe([{'statistic': k, 'value': f'{v:.6g}' if isinstance(v, float) else str(v)}
				              for k, v in sm.items()], hide_index=True)
				c2.caption('Values as InVEST wrote them; their unit is that of the output (see the wiki page Models). '
				           'Pixel-level values of these models are not validated: interpret aggregates by watershed '
				           'or polygon.')
			except Exception as e:  # noqa: BLE001
				st.error(f'{type(e).__name__}: {e}')
	with tab_v:
		if not out['vectors']:
			st.write('No vectors.')
		for p in out['vectors']:
			st.markdown(f"**{p.relative_to(run / 'workspace').as_posix()}**")
			try:
				cols, rows = results.vector_table(p)
				st.dataframe(rows, hide_index=True, width='stretch')
			except Exception as e:  # noqa: BLE001
				st.error(f'{type(e).__name__}: {e}')
	with tab_t:
		if not out['tables']:
			st.write('No tables.')
		for p in out['tables']:
			st.markdown(f"**{p.relative_to(run / 'workspace').as_posix()}**")
			try:
				st.dataframe(tables.read(p), hide_index=True, width='stretch')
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
