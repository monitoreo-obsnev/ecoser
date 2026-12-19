"""The study area and period of a project, the first step after it is made: the area as a vector file of the project
(files/study_area.gpkg), from polygons drawn on the map (mapdraw), a region of MonitorEO (a protected area of WDPA,
an administrative unit of FAO GAUL or a municipality of Spain, watersheds of HydroBASINS, with every basin upstream of them if asked), an
uploaded file (a zipped shapefile, a GeoPackage, a GeoJSON) or a rectangle; then the CRS and the pixel size it suggests, and the period
of the variables that change in time, checked against the dates of their data.

The regions come from Earth Engine through monitoreo (areas.save_region, areas.basins_in: ecoser has no Earth Engine
code of its own), with the account of the app. The area file has the integer fields ws_id and subws_id (1, 2, ...: one
per feature), so that the water models of InVEST can take it as their watersheds; its source (the region of
MonitorEO, the file or the rectangle) goes to the recipe as area_source, to repeat it."""

import datetime as _dt
import io
import json
import math
import os
import shutil
import tempfile
import traceback
import zipfile
from pathlib import Path

import yaml

AREA_FILE = 'files/study_area.gpkg'
AREA_LAYER = 'study_area'
UPLOAD_EXTS = ('.zip', '.gpkg', '.geojson', '.json', '.shp', '.shx', '.dbf', '.prj', '.cpg')
# the input of each model that the study area can be: the watersheds of the water models
AREA_INPUTS = {'annual_water_yield': 'watersheds', 'seasonal_water_yield': 'aoi', 'crop_production': 'aggregate_polygons'}
WATER_MODELS = ('annual_water_yield', 'seasonal_water_yield')
# the polygons drawn on the map, kept as a file of the project (not in the recipe: they can be large), to repeat them
DRAWN_FILE = 'files/study_area_drawn.geojson'
WHOLE_CATCHMENTS = ('the results of Annual Water Yield and Seasonal Water Yield are only meaningful over whole '
                    'catchments: an area that cuts one loses the water that comes from upstream. Choose watersheds of '
                    'HydroBASINS with every basin upstream, or upload your watersheds')
# the pixel size suggested for the area: the finest of these that keeps the grid under MAX_PIXELS
NICE_RESOLUTIONS = (30, 50, 100, 200, 250, 500, 1000, 2000, 5000)  # 30 m: the DEM of the water models
MAX_PIXELS = 10_000_000
LARGE_AREA_KM2 = 50_000  # an area this big takes long in Earth Engine with the shared account: say so
LONG_PERIOD_YEARS = 10  # the water models are laws of catchments: a mean over at least this many years


class MonitoreoTooOld(RuntimeError):
	"""The installed monitoreo does not have the regions or functions the study area needs."""


def check_monitoreo():
	"""Raise MonitoreoTooOld if the installed monitoreo cannot make the regions of the study area."""
	_areas()


def _areas():
	"""monitoreo.areas, with save_region and basins_in (monitoreo-obsnev/monitoreo#315), else MonitoreoTooOld."""
	try:
		from monitoreo import areas
	except ImportError as e:
		raise MonitoreoTooOld('monitoreo is not installed') from e
	if not (hasattr(areas, 'save_region') and hasattr(areas, 'basins_in')):
		raise MonitoreoTooOld('the installed monitoreo cannot download the protected areas, administrative units nor '
		                      'watersheds as the study area: update it (the button below, or run the installer again); '
		                      'drawing the area or uploading it work without it')
	return areas


def connect(project=None):
	"""Connect monitoreo to Earth Engine as ecoser (fetch.connect): with PROJECT, else the shared account of
	MonitorEO."""
	from monitoreo import services

	from .. import fetch
	return fetch.connect(services, project)


# Regions of MonitorEO ----------------------------------------------------------------------------------------------

def find_protected_areas(text, limit=20):
	"""Protected areas of WDPA whose name contains TEXT: [(label, region)]. Asks Earth Engine."""
	from monitoreo import areas
	out = []
	for p in areas.find_protected_areas(text, limit=limit):
		label = f"{p.get('NAME')} ({p.get('DESIG_ENG') or p.get('DESIG') or ''}, {p.get('ISO3') or ''}, " \
		        f"WDPA {p.get('SITE_ID')})"
		out.append((label, {'wdpa_id': int(p['SITE_ID'])}))
	return out


def find_admin_units(text, level=1, country=None, limit=20):
	"""Administrative units whose name contains TEXT: of FAO GAUL 2025 (LEVEL 1 or 2, asks Earth Engine) or the
	municipalities of Spain (LEVEL 3, without Earth Engine): [(label, region)]."""
	from monitoreo import areas
	level = int(level)
	out = []
	for u in areas.find_admin_units(text, level=level, country=country or None, limit=limit):
		code = u.get(f'GAUL{level}_CODE') if level in (1, 2) else u.get('ADMIN3_CODE')
		if code is None:
			continue
		label = (u.get('DISP_EN') or str(code)) + (' (closest name)' if u.get('closest') else '')
		out.append((label, {f'admin{level}': code if level == 3 else int(code)}))
	return out


def basins(bbox, level):
	"""The watersheds of HydroBASINS of LEVEL in BBOX ([west, south, east, north]): a GeoJSON FeatureCollection with
	HYBAS_ID, UP_AREA... (monitoreo.areas.basins_in). Asks Earth Engine."""
	return _areas().basins_in(bbox, level)


def area_as_input(model, source):
	"""Whether the study area from SOURCE (its area_source) is, by default, also the input AREA_INPUTS of MODEL: always
	for the polygons of Crop Production; for the water models only watersheds of HydroBASINS (WHOLE_CATCHMENTS)."""
	if model not in AREA_INPUTS:
		return False
	if model not in WATER_MODELS:
		return True
	return isinstance(source, dict) and 'basin_id' in source


def basin_region(ids, upstream=True):
	"""The region of monitoreo of the watersheds IDS (HYBAS_IDs), each with every basin upstream of it if UPSTREAM."""
	r = {'basin_id': [int(i) for i in ids]}
	if upstream:
		r['upstream'] = True
	return r


# The area file -----------------------------------------------------------------------------------------------------

def _ogr():
	from osgeo import ogr
	return ogr


def area_path(folder):
	return Path(folder) / AREA_FILE


def save_region(folder, region):
	"""Download the region REGION of MonitorEO (a dictionary of monitoreo.areas.region) as the study area of the project
	FOLDER. Asks Earth Engine. Returns summary()."""
	areas = _areas()
	with tempfile.TemporaryDirectory() as d:
		tmp = os.path.join(d, 'region.gpkg')
		areas.save_region(region, tmp)
		_write_area(tmp, area_path(folder))
	return summary(area_path(folder))


def save_bbox(folder, bbox):
	"""The rectangle BBOX ([west, south, east, north], degrees) as the study area of the project FOLDER (without Earth
	Engine). Returns summary()."""
	w, s, e, n = [float(x) for x in bbox]
	if not (-180 <= w < e <= 180 and -90 <= s < n <= 90):
		raise ValueError('the rectangle needs west < east (-180 to 180) and south < north (-90 to 90), in degrees')
	ogr = _ogr()
	geom = ogr.CreateGeometryFromWkt(f'POLYGON(({w} {s},{e} {s},{e} {n},{w} {n},{w} {s}))')
	with tempfile.TemporaryDirectory() as d:
		tmp = os.path.join(d, 'bbox.gpkg')
		_write_features(tmp, [('rectangle', geom)], _wgs84())
		_write_area(tmp, area_path(folder))
	return summary(area_path(folder))


def save_geojson(folder, fc):
	"""The polygons drawn on the map, FC (a GeoJSON FeatureCollection in EPSG:4326), as the study area of the project
	FOLDER (without Earth Engine), kept too as DRAWN_FILE to repeat them (area_source {'file': DRAWN_FILE}). Returns
	summary()."""
	feats = [f for f in (fc or {}).get('features', []) if (f.get('geometry') or {}).get('type') in
	         ('Polygon', 'MultiPolygon')]
	if not feats:
		raise ValueError('draw at least one polygon or rectangle on the map')
	ogr = _ogr()
	rows = []
	for i, f in enumerate(feats, 1):
		g = ogr.CreateGeometryFromJson(json.dumps(f['geometry']))
		if g is None or g.IsEmpty():
			raise ValueError(f'the drawn polygon {i} is not valid')
		if not g.IsValid():
			g = g.MakeValid()
		rows.append(((f.get('properties') or {}).get('name') or f'drawn polygon {i}', g))
	with tempfile.TemporaryDirectory() as d:
		tmp = os.path.join(d, 'drawn.gpkg')
		_write_features(tmp, rows, _wgs84())
		_write_area(tmp, area_path(folder))
	drawn = Path(folder) / DRAWN_FILE
	drawn.write_text(json.dumps({'type': 'FeatureCollection', 'features': feats}), encoding='utf-8')
	return summary(area_path(folder))


def save_upload(folder, files):
	"""The uploaded vector FILES ([(name, bytes)]: a zipped shapefile, a GeoPackage, a GeoJSON, or the parts of a
	shapefile: .shp, .shx, .dbf and .prj) as the study area of the project FOLDER, in its CRS (it must have one).
	Returns summary()."""
	if not files:
		raise ValueError('upload a vector file')
	with tempfile.TemporaryDirectory() as d:
		for name, data in files:
			base = os.path.basename(str(name).replace('\\', '/'))
			ext = os.path.splitext(base)[1].lower()
			if ext not in UPLOAD_EXTS:
				raise ValueError(f"{base}: upload a zipped shapefile, a GeoPackage or a GeoJSON ({', '.join(UPLOAD_EXTS)})")
			if ext == '.zip':
				with zipfile.ZipFile(io.BytesIO(data)) as z:
					for member in z.namelist():
						m = os.path.basename(member)
						if member.startswith('__MACOSX/') or m.startswith('._'):
							continue  # the resource forks that the Finder of macOS adds to its zips
						if m and not member.endswith('/') and os.path.splitext(m)[1].lower() in UPLOAD_EXTS:
							with z.open(member) as src, open(os.path.join(d, m), 'wb') as dst:
								shutil.copyfileobj(src, dst)
			else:
				Path(d, base).write_bytes(data)
		src = _vector_in(d)
		_write_area(src, area_path(folder))
	return summary(area_path(folder))


def _vector_in(folder):
	"""The vector file of the uploaded files in FOLDER: a GeoPackage, a GeoJSON or a shapefile with its .shx, .dbf and
	.prj."""
	files = sorted(Path(folder).iterdir())
	vectors = [p for p in files if p.suffix.lower() in ('.gpkg', '.geojson', '.json', '.shp')]
	if len(vectors) > 1:
		raise ValueError(f"several vector files ({', '.join(p.name for p in vectors)}): upload only the one of the "
		                 'study area')
	for ext in ('.gpkg', '.geojson', '.json'):
		found = [p for p in files if p.suffix.lower() == ext]
		if found:
			return str(found[0])
	shp = [p for p in files if p.suffix.lower() == '.shp']
	if not shp:
		raise ValueError('no vector file among the uploaded files: a zipped shapefile, a GeoPackage or a GeoJSON')
	missing = [e for e in ('.shx', '.dbf', '.prj') if not any(p.stem == shp[0].stem and p.suffix.lower() == e
	                                                          for p in files)]
	if missing:
		raise ValueError(f"the shapefile {shp[0].name} needs {', '.join(missing)} too: upload them all, or a .zip of "
		                 'them')
	return str(shp[0])


def _wgs84():
	from osgeo import osr
	s = osr.SpatialReference()
	s.ImportFromEPSG(4326)
	s.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
	return s


def _write_features(path, features, srs):
	"""Write FEATURES ([(name, ogr geometry)]) to the GeoPackage PATH in SRS, with the fields name, ws_id and subws_id."""
	ogr = _ogr()
	if os.path.exists(path):
		ogr.GetDriverByName('GPKG').DeleteDataSource(str(path))
	ds = ogr.GetDriverByName('GPKG').CreateDataSource(str(path))
	lyr = ds.CreateLayer(AREA_LAYER, srs, ogr.wkbMultiPolygon)
	for f, kind in (('name', ogr.OFTString), ('ws_id', ogr.OFTInteger), ('subws_id', ogr.OFTInteger),
	                ('hybas_id', ogr.OFTInteger64)):
		lyr.CreateField(ogr.FieldDefn(f, kind))
	for i, feat in enumerate(features, 1):
		name, geom = feat[0], feat[1]
		out = ogr.Feature(lyr.GetLayerDefn())
		out.SetField('name', str(name) if name is not None else f'feature {i}')
		out.SetField('ws_id', i)
		out.SetField('subws_id', i)
		if len(feat) > 2 and feat[2] is not None:
			out.SetField('hybas_id', int(feat[2]))
		out.SetGeometry(ogr.ForceToMultiPolygon(geom))
		lyr.CreateFeature(out)
	ds = None


def _write_area(src, dst):
	"""Copy the polygons of the vector file SRC (its first layer) to the area file DST, in the CRS of SRC, with one
	feature per polygon feature, named by a field name (or NAME, nombre) and numbered ws_id = subws_id = 1, 2, ...
	Raises ValueError for a file without polygons or without a CRS."""
	ogr = _ogr()
	ds = ogr.Open(str(src))
	if ds is None:
		raise ValueError(f'{os.path.basename(str(src))} is not a vector file GDAL can read')
	try:
		feats, srs = _read_polygons(ds, src, ogr)
	except Exception as e:
		# the frames of its traceback hold the layer of DS, which would stay open while it goes up (and Windows
		# cannot remove the temporary folder of an open file): cleared, so that DS closes below
		traceback.clear_frames(e.__traceback__)
		raise
	finally:
		ds = None  # closed before the temporary folder is removed (Windows cannot remove an open file)
	Path(dst).parent.mkdir(parents=True, exist_ok=True)
	_write_features(str(dst), feats, srs)


def _read_polygons(ds, src, ogr):
	"""The polygon features of the layer of DS (it must have one): ([(name, geometry, hybas_id)], its CRS)."""
	if ds.GetLayerCount() > 1:
		names = ', '.join(ds.GetLayer(i).GetName() for i in range(ds.GetLayerCount()))
		raise ValueError(f'{os.path.basename(str(src))} has {ds.GetLayerCount()} layers ({names}): save the layer of '
		                 'the study area alone in a file and upload it')
	lyr = ds.GetLayer(0)
	srs = lyr.GetSpatialRef()
	if srs is None:
		raise ValueError(f'{os.path.basename(str(src))} has no coordinate reference system (a shapefile needs its .prj)')
	fields = [lyr.GetLayerDefn().GetFieldDefn(i).GetName() for i in range(lyr.GetLayerDefn().GetFieldCount())]
	name_field = next((f for f in fields if f.lower() in ('name', 'nombre', 'nom', 'name_en')), None)
	feats = []
	for f in lyr:
		g = f.GetGeometryRef()
		if g is None:
			continue
		g = g.GetLinearGeometry() if g.HasCurveGeometry() else g.Clone()
		if g.IsEmpty():
			continue
		if not g.IsValid():
			g = g.MakeValid()
		if ogr.GT_Flatten(g.GetGeometryType()) not in (ogr.wkbPolygon, ogr.wkbMultiPolygon):
			g = _only_polygons(g, ogr)
			if g is None:
				continue
		hybas = f.GetField('hybas_id') if 'hybas_id' in fields else None
		feats.append((f.GetField(name_field) if name_field else None, g, hybas))
	if not feats:
		raise ValueError(f'{os.path.basename(str(src))} has no polygons: the study area is an area')
	return feats, srs.Clone()


def _only_polygons(g, ogr):
	out = ogr.Geometry(ogr.wkbMultiPolygon)
	for i in range(g.GetGeometryCount()):
		part = g.GetGeometryRef(i)
		if ogr.GT_Flatten(part.GetGeometryType()) in (ogr.wkbPolygon, ogr.wkbMultiPolygon):
			part = ogr.ForceToMultiPolygon(part)
			for j in range(part.GetGeometryCount()):
				out.AddGeometry(part.GetGeometryRef(j))
	return out if out.GetGeometryCount() else None


def summary(path, simplify_m=50):
	"""What the area file PATH is: {'features', 'names', 'area_km2' (geodesic, overlaps counted twice), 'overlap_km2'
	(the area where its polygons overlap: each one is a watershed of the models, so it would count twice), 'bounds'
	([west, south, east, north], degrees), 'geojson' (its polygons in EPSG:4326, simplified by about SIMPLIFY_M metres, for the map)}."""
	ogr = _ogr()
	from osgeo import osr
	ds = ogr.Open(str(path))
	if ds is None:
		raise ValueError(f'no study area file {path}')
	lyr = ds.GetLayer(0)
	src = lyr.GetSpatialRef()
	src.SetAxisMappingStrategy(osr.OAMS_TRADITIONAL_GIS_ORDER)
	wgs = _wgs84()
	to_wgs = osr.CoordinateTransformation(src, wgs)
	feats, names, km2, geoms = [], [], 0.0, []
	w, s, e, n = 180.0, 90.0, -180.0, -90.0
	for f in lyr:
		g = f.GetGeometryRef().Clone()
		g.Transform(to_wgs)
		g.AssignSpatialReference(wgs)
		geoms.append(g)
		km2 += g.GeodesicArea() / 1e6
		x0, x1, y0, y1 = g.GetEnvelope()
		w, e, s, n = min(w, x0), max(e, x1), min(s, y0), max(n, y1)
		names.append(f.GetField('name'))
		light = g.SimplifyPreserveTopology(simplify_m / 111_000)
		feats.append({'type': 'Feature', 'geometry': json.loads(light.ExportToJson()),
		              'properties': {'name': f.GetField('name'), 'ws_id': f.GetField('ws_id')}})
	overlap = 0.0
	for i, a in enumerate(geoms):
		for b in geoms[i + 1:]:
			if a.Intersects(b):
				x = a.Intersection(b)
				if x is not None and not x.IsEmpty():
					x.AssignSpatialReference(wgs)
					overlap += x.GeodesicArea() / 1e6
	return {'features': len(feats), 'names': names, 'area_km2': km2, 'bounds': [w, s, e, n], 'overlap_km2': overlap,
	        'geojson': {'type': 'FeatureCollection', 'features': feats}}


def suggest_crs(bounds):
	"""A projected CRS in metres for an area of BOUNDS ([west, south, east, north], degrees): the UTM zone of its centre,
	of ETRS89 in Europe (EPSG:258zz, as the official cartography of Spain: zones 28 to 38) and of WGS 84 elsewhere
	(EPSG:326zz north, 327zz south); REGCAN95 / UTM 28N (EPSG:4083) in the Canary Islands, as their official
	cartography; and ETRS89-LAEA Europe (EPSG:3035, equal area) for an area of Europe wider than a UTM zone (6°), where
	UTM deforms too much."""
	w, s, e, n = bounds
	lon, lat = (w + e) / 2, (s + n) / 2
	if -18.5 <= w and e <= -13 and 27.4 <= s and n <= 29.5:
		return 'EPSG:4083'
	zone = min(60, max(1, int(math.floor((lon + 180) / 6)) + 1))
	europe = 34 <= lat <= 72 and -32 <= lon <= 45
	if europe and e - w > 6:
		return 'EPSG:3035'
	if 34 <= lat <= 72 and 28 <= zone <= 38:
		return f'EPSG:{25800 + zone}'
	return f'EPSG:{(32600 if lat >= 0 else 32700) + zone}'


def suggest_resolution(area_km2):
	"""The finest pixel size of NICE_RESOLUTIONS (m) whose grid over AREA_KM2 has at most MAX_PIXELS pixels."""
	for r in NICE_RESOLUTIONS:
		if area_km2 * 1e6 / (r * r) <= MAX_PIXELS:
			return r
	return NICE_RESOLUTIONS[-1]


# The recipe ---------------------------------------------------------------------------------------------------------

def _load(folder):
	from . import projects
	return yaml.safe_load(projects.recipe_text(folder)) or {}


def describe_source(source):
	"""A short text for the area_source of a recipe."""
	if not isinstance(source, dict) or not source:
		return 'from a file'
	if 'geojson' in source:
		n = len((source['geojson'] or {}).get('features', []))
		return f"drawn on the map ({n} polygon{'' if n == 1 else 's'})"
	if source.get('file') == DRAWN_FILE:
		return f'drawn on the map ({DRAWN_FILE})'
	if 'file' in source:
		return f"uploaded: {source['file']}"
	if 'bbox' in source:
		return f"the rectangle {source['bbox']}"
	if 'basin_id' in source:
		ids = source['basin_id'] if isinstance(source['basin_id'], list) else [source['basin_id']]
		up = ', with every basin upstream' if source.get('upstream') else ''
		return f"watersheds of HydroBASINS {', '.join(map(str, ids))}{up}"
	return 'the region of MonitorEO ' + ', '.join(f'{k} {v}' for k, v in source.items())


def is_area_file(area):
	"""Whether AREA, the area of a recipe, is the study area file of the project (AREA_FILE)."""
	if not isinstance(area, str):
		return False
	import posixpath
	return posixpath.normpath(Path(area).as_posix()) == AREA_FILE


def grid_for(made, r):
	"""(crs, resolution) for a new study area MADE (summary()) in the recipe R: those it suggests (suggest_crs,
	suggest_resolution), but the pixel of the recipe when the CRS stays the same."""
	crs = suggest_crs(made['bounds'])
	res = suggest_resolution(made['area_km2'])
	try:
		if r.get('crs') == crs and r.get('resolution'):
			res = float(r['resolution'])
			res = int(res) if res.is_integer() else res
	except (TypeError, ValueError):
		pass
	return crs, res


def apply_area(folder, source, crs, resolution, as_input=True):
	"""Write the study area file of the project FOLDER into its recipe: area, area_source (SOURCE: the region of
	MonitorEO, {'file': name} or {'bbox': [...]}), crs and resolution; and, if AS_INPUT, the input of the model that is
	the area (the watersheds of Annual Water Yield, the aoi of Seasonal Water Yield, the polygons of Crop Production:
	AREA_INPUTS). Keeps the comments of the recipe in recipe.yaml.bak (sources.write)."""
	from . import sources
	r = _load(folder)
	r['area'] = AREA_FILE
	r['area_source'] = source
	r['crs'] = crs
	r['resolution'] = int(resolution) if float(resolution).is_integer() else float(resolution)
	r.pop('layer', None)
	name = AREA_INPUTS.get(r.get('model'))
	if as_input and name:
		r['inputs'] = dict(r.get('inputs') or {})
		r['inputs'][name] = {'file': AREA_FILE}
	sources.write(folder, _ordered(r))


def apply_period(folder, start, end):
	"""Write the period [START, END] (YYYY-MM-DD) into the recipe of the project FOLDER, after checking it."""
	from . import sources
	start, end = check_period(start, end)
	r = _load(folder)
	r['period'] = [start, end]
	sources.write(folder, _ordered(r))


def _ordered(r):
	order = ['model', 'name', 'area', 'area_source', 'layer', 'project', 'crs', 'resolution', 'period', 'season',
	         'inputs', 'tables', 'parameters', 'validation']
	return {**{k: r[k] for k in order if k in r}, **{k: v for k, v in r.items() if k not in order}}


def check_period(start, end):
	"""(START, END) as dates YYYY-MM-DD, START before END and END not after today; else ValueError."""
	try:
		a = _dt.date.fromisoformat(str(start).strip())
		b = _dt.date.fromisoformat(str(end).strip())
	except ValueError as e:
		raise ValueError('give the dates as YYYY-MM-DD') from e
	if a >= b:
		raise ValueError('the period must start before it ends')
	if b > _dt.date.today():
		raise ValueError('the period cannot end after today')
	return a.isoformat(), b.isoformat()


def presets(today=None):
	"""The periods to choose from: {label: (start, end)}."""
	today = today or _dt.date.today()
	last = today.year - 1
	return {'Climate normal 1991-2020': ('1991-01-01', '2020-12-31'),
	        f'Last 10 full years ({last - 9}-{last})': (f'{last - 9}-01-01', f'{last}-12-31'),
	        f'Last full year ({last})': (f'{last}-01-01', f'{last}-12-31')}


def data_dates(spec):
	"""(first, last day) of the data of the Earth Engine input SPEC of a recipe ('YYYY-MM-DD', last None if it goes on),
	as the copy of the Earth Engine data catalog of monitoreo says (a catalog variable: describe_variable), or None
	when unknown (a fixed layer, a dataset of the community catalog)."""
	if not isinstance(spec, dict) or 'file' in spec:
		return None
	try:
		if 'index' in spec:
			from monitoreo import services
			d = services.describe_variable(spec['index'], spec.get('sensor'), spec.get('collection'),
			                               spec.get('ref')).get('data_dates')
			return (d['start'], d.get('end')) if d else None
		ident = spec.get('collection') or spec.get('image')
		if not ident:
			return None
		from monitoreo import eecatalog
		for rec in eecatalog.load()['datasets']:
			if rec.get('id') == ident:
				if rec.get('type') == 'image':
					return None  # a fixed layer: no period
				return rec.get('start') or None, rec.get('end') or None
	except Exception:  # noqa: BLE001 (an old monitoreo, an unknown variable: no dates, no warning)
		return None
	return None


def period_warnings(r, start, end):
	"""The warnings of the period [START, END] for the recipe R: the inputs whose data begin after it starts or end
	before it ends (those days have no data), and a period shorter than LONG_PERIOD_YEARS for the water models."""
	out = []
	for name, spec in (r.get('inputs') or {}).items():
		if isinstance(spec, dict) and (spec.get('period') or spec.get('categorical')):
			continue  # its own period; a map of classes (land cover) is of one date, not of the period
		dates = data_dates(spec)
		if not dates:
			continue
		first, last = dates
		if first and start < first:
			out.append(f'{name}: its data begin on {first}, after the period starts: give the period a later start, or '
			           'this input a period of its own (in the YAML: period under the input)')
		if last and end[:7] > last[:7]:  # monthly collections date their images on the 1st of the month
			out.append(f'{name}: its data end on {last} in the copy of the catalog of Earth Engine (it may have added '
			           'images since): the days after may have no data')
	if r.get('model') in ('annual_water_yield', 'seasonal_water_yield'):
		years = (_dt.date.fromisoformat(end) - _dt.date.fromisoformat(start)).days / 365.25
		if years < LONG_PERIOD_YEARS - 0.05:
			out.append(f'{years:.1f} years: the water models give the mean of a catchment without change of storage, '
			           f'which holds over long periods (at least {LONG_PERIOD_YEARS} years)')
	return out


PERIOD_MEANING = {
	'annual_water_yield': 'The mean over the years of the period (precipitation, ET0): a long period, 10 years or more.',
	'seasonal_water_yield': 'The mean of each calendar month over the years of the period: a long period, 10 years or '
	                        'more.',
	'carbon': 'Carbon has no period: its land covers are maps of one date each (choose the year of each map in its '
	          'input: e.g. ESA WorldCover 2020 and 2021).',
	'crop_production': 'Crop Production has no period: the crop map is of one year (choose it in its input).',
}
