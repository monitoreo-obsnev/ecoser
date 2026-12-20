"""The results of a run for the app: the files of the workspace of InVEST, a preview of each raster (a colour image
of its values, stretched between two percentiles), its summary (pixels, minimum, mean, maximum, sum) and the
attribute table of its vectors, and a zip of the whole run. The values are those that InVEST wrote: ecoser does not
change them here."""

import io
import os
import zipfile
from pathlib import Path

import numpy as np

RASTERS = ('.tif', '.tiff')
VECTORS = ('.gpkg', '.shp', '.geojson')
TABLES = ('.csv',)
SKIP = {'inputs', 'taskgraph_cache'}  # folders of a workspace that are not outputs
# viridis (perceptually uniform and readable with colour blindness; van der Walt & Smith, matplotlib), 10 steps
VIRIDIS = np.array([[68, 1, 84], [72, 40, 120], [62, 73, 137], [49, 104, 142], [38, 130, 142], [31, 158, 137],
                    [53, 183, 121], [110, 206, 88], [181, 222, 43], [253, 231, 37]], dtype=float)


def outputs(workspace):
	"""The outputs of a workspace of InVEST: {'rasters': [...], 'vectors': [...], 'tables': [...]} with the paths of
	its main folder and its subfolders of outputs first and those of intermediate* after them (the prepared inputs,
	in inputs/, and the caches of InVEST are left out)."""
	ws = Path(workspace)
	out = {'rasters': [], 'vectors': [], 'tables': []}
	if not ws.exists():
		return out
	folders = [d for d in sorted(ws.rglob('*')) if d.is_dir() and not (set(d.relative_to(ws).parts) & SKIP)
	           and not any(x.startswith('_tmp') for x in d.relative_to(ws).parts)]
	# the main folder and its outputs (output/, output/per_pixel/ of Annual Water Yield) first, intermediate after
	folders = [ws] + sorted(folders, key=lambda d: (d.relative_to(ws).parts[0].startswith('intermediate'), str(d)))
	for folder in folders:
		for p in sorted(folder.iterdir()):
			ext = p.suffix.lower()
			if p.is_file():
				for key, exts in (('rasters', RASTERS), ('vectors', VECTORS), ('tables', TABLES)):
					if ext in exts:
						out[key].append(p)
	return out


# pint symbols that UDUNITS writes otherwise
_UDUNITS = {'a': 'year', 'metric_ton': 't', 'currency': 'currency', 'none': '1'}


def units_text(units):
	"""A unit of the MODEL_SPEC of InVEST (pint) as UDUNITS writes it ('mm', 't ha-1', 'mm year-1', '1' for none), or
	None if it has no unit (classes, codes)."""
	if units is None:
		return None
	items = getattr(units, '_units', None)
	if items is None:
		return str(units)
	if not items:
		return '1'
	reg = getattr(units, '_REGISTRY', None)
	out = []
	for name, power in items.items():
		try:
			sym = reg.get_symbol(name) if reg is not None else name
		except Exception:  # noqa: BLE001 (a unit pint has no symbol for, e.g. currency)
			sym = name
		sym = _UDUNITS.get(sym, _UDUNITS.get(name, sym))
		power = int(power) if float(power).is_integer() else power
		out.append(sym if power == 1 else f'{sym}{power}')
	return ' '.join(out)


def _template(path, suffix=''):
	"""The regular expression of a path of the MODEL_SPEC of InVEST: [CROP], [MONTH]... are any text, and the results
	suffix SUFFIX (_SUFFIX before the extension) is optional."""
	import re
	stem, ext = os.path.splitext(path)
	rx = re.sub(r'\\\[[A-Z_]+\\\]', '.+', re.escape(stem))
	return re.compile(rx + (f'(_{re.escape(suffix)})?' if suffix else '') + re.escape(ext) + '$')


def output_spec(model, workspace, path, suffix=''):
	"""The output of the MODEL_SPEC of InVEST of MODEL (a model of ecoser) that is the file PATH of WORKSPACE, run with
	the results suffix SUFFIX (the name of the recipe):
	{'units': units_text or None, 'about': its description, 'fields': {column: units_text}} (fields of vectors and
	tables), or None if InVEST does not describe it (or natcap.invest is not installed)."""
	import importlib
	from ..models import MODELS
	try:
		spec = importlib.import_module(MODELS[model].MODULE).MODEL_SPEC
	except Exception:  # noqa: BLE001
		return None
	try:
		rel = Path(path).relative_to(workspace).as_posix()
	except ValueError:
		return None
	for out in spec.outputs:
		p = getattr(out, 'path', None)
		if not p or not _template(p, suffix).match(rel):
			continue
		fields = {}
		for f in (getattr(out, 'columns', None) or getattr(out, 'fields', None) or []):
			u = units_text(getattr(f, 'units', None))
			if u and not (u == '1' and (f.id.lower().endswith('id') or f.id.lower() == 'month')):  # ids, not values
				fields[f.id] = u
		u = units_text(getattr(out, 'units', None))
		if u is None and 'float' in str(getattr(out, 'data_type', '')):
			u = '1'  # a ratio or fraction: no unit
		return {'units': u, 'about': ' '.join(str(getattr(out, 'about', '') or '').split()), 'fields': fields}
	return None


def total(sm, units):
	"""The total over the raster of a summary SM (summary()) of values in UNITS (units_text) per area or as a depth of
	water: (value, its unit) for t ha-1 (t: the sum times the pixel in ha) and mm, mm year-1, mm month-1 (m3, m3
	year-1...: the sum times the pixel in m2 / 1000), else None."""
	if not units or sm.get('sum') is None or not sm.get('pixel_area_m2'):
		return None
	head, *rest = units.split(' ')
	if units.endswith(' ha-1') and len(rest) == 1:
		return sm['sum'] * sm['pixel_area_m2'] / 1e4, head
	if head == 'mm':
		return sm['sum'] * sm['pixel_area_m2'] / 1000, ' '.join(['m3', *rest])
	return None


def _read(path, max_size=None):
	"""(values as float64 with NaN for NoData, geotransform, projection WKT, full shape) of band 1 of PATH, read at
	most MAX_SIZE pixels per side (nearest neighbour) when given."""
	from osgeo import gdal
	ds = gdal.Open(str(path))
	if ds is None:
		raise ValueError(f'{path}: not a raster that GDAL can open')
	band = ds.GetRasterBand(1)
	nx, ny = ds.RasterXSize, ds.RasterYSize
	kw = {}
	if max_size and max(nx, ny) > max_size:
		f = max_size / max(nx, ny)
		kw = {'buf_xsize': max(1, round(nx * f)), 'buf_ysize': max(1, round(ny * f))}
	a = band.ReadAsArray(**kw).astype('float64')
	nodata = band.GetNoDataValue()
	if nodata is not None:
		a[a == nodata] = np.nan
	a[~np.isfinite(a)] = np.nan
	return a, ds.GetGeoTransform(), ds.GetProjection(), (ny, nx)


def summary(path, rows=512):
	"""The summary of band 1 of the raster PATH over its valid pixels: {'pixels', 'nodata', 'min', 'mean', 'max',
	'sum', 'pixel_area_m2', 'crs_units'}, read ROWS lines at a time (big rasters do not fill the memory). The sum is
	of the pixel values (what it means depends on the output: a total for values per pixel, nothing for values per
	area)."""
	from osgeo import gdal, osr
	ds = gdal.Open(str(path))
	if ds is None:
		raise ValueError(f'{path}: not a raster that GDAL can open')
	band = ds.GetRasterBand(1)
	nodata = band.GetNoDataValue()
	n = total = 0
	lo, hi, acc = np.inf, -np.inf, 0.0
	for y in range(0, ds.RasterYSize, rows):
		a = band.ReadAsArray(0, y, ds.RasterXSize, min(rows, ds.RasterYSize - y)).astype('float64')
		ok = np.isfinite(a)
		if nodata is not None:
			ok &= a != nodata
		v = a[ok]
		total += a.size
		if v.size:
			n += v.size
			acc += float(v.sum())
			lo, hi = min(lo, float(v.min())), max(hi, float(v.max()))
	gt, wkt = ds.GetGeoTransform(), ds.GetProjection()
	srs = osr.SpatialReference(wkt=wkt) if wkt else None
	projected = bool(srs and srs.IsProjected())
	return {'pixels': n, 'nodata': total - n, 'min': lo if n else None, 'mean': acc / n if n else None,
	        'max': hi if n else None, 'sum': acc if n else None,
	        'pixel_area_m2': abs(gt[1] * gt[5]) if projected and srs.GetLinearUnits() == 1.0 else None,
	        'crs_units': srs.GetLinearUnitsName() if projected else None}


def stretch(a, low=2, high=98):
	"""The values of percentiles LOW and HIGH of the valid values of A (for the colours of the preview)."""
	v = a[np.isfinite(a)]
	if not v.size:
		return 0.0, 1.0
	lo, hi = (float(x) for x in np.percentile(v, [low, high]))
	if hi <= lo:
		lo, hi = float(v.min()), float(v.max())
	if hi <= lo:
		hi = lo + 1.0
	return lo, hi


def colours(a, lo, hi):
	"""A (2-D, NaN for NoData) as an RGBA image (uint8) with viridis between LO and HI; NoData transparent."""
	t = np.clip((a - lo) / (hi - lo), 0, 1)
	t = np.where(np.isfinite(t), t, 0)
	x = t * (len(VIRIDIS) - 1)
	i = np.minimum(x.astype(int), len(VIRIDIS) - 2)
	f = (x - i)[..., None]
	rgb = VIRIDIS[i] * (1 - f) + VIRIDIS[i + 1] * f
	alpha = np.where(np.isfinite(a), 255, 0)[..., None]
	return np.concatenate([rgb, alpha], axis=-1).round().astype('uint8')


def preview(path, max_size=900):
	"""(RGBA image, (lo, hi)) of band 1 of the raster PATH, at most MAX_SIZE pixels per side."""
	a, _, _, _ = _read(path, max_size)
	lo, hi = stretch(a)
	img = colours(a, lo, hi)
	k = max(1, (max_size // 2) // max(a.shape))  # small rasters: bigger pixels, not blurred by the browser
	if k > 1:
		img = img.repeat(k, axis=0).repeat(k, axis=1)
	return img, (lo, hi)


def colourbar(width=300, height=14):
	"""The colour scale of the previews, from low (left) to high (right)."""
	a = np.tile(np.linspace(0, 1, width), (height, 1))
	return colours(a, 0, 1)


def vector_table(path, limit=5000):
	"""The attribute table of the first layer of the vector PATH: (columns, rows), at most LIMIT rows."""
	from osgeo import ogr
	ds = ogr.Open(str(path))
	if ds is None:
		raise ValueError(f'{path}: not a vector that GDAL can open')
	layer = ds.GetLayer(0)
	defn = layer.GetLayerDefn()
	cols = [defn.GetFieldDefn(i).GetName() for i in range(defn.GetFieldCount())]
	rows = []
	for k, feat in enumerate(layer):
		if k >= limit:
			break
		rows.append({c: feat.GetField(c) for c in cols})
	return cols, rows


def zip_run(run):
	"""A zip of the run folder RUN (recipe, log, status and workspace), in memory. Returns its bytes."""
	run = Path(run)
	buf = io.BytesIO()
	with zipfile.ZipFile(buf, 'w', zipfile.ZIP_DEFLATED) as z:
		for root, _, files in os.walk(run):
			for name in files:
				p = Path(root) / name
				z.write(p, p.relative_to(run.parent).as_posix())
	return buf.getvalue()


def size(folder):
	"""The size in bytes of the files of FOLDER."""
	return sum(p.stat().st_size for p in Path(folder).rglob('*') if p.is_file())


def open_folder(folder):
	"""Open FOLDER in the file manager of the system (Finder, Explorer, the default of Linux)."""
	import subprocess
	import sys
	if sys.platform == 'win32':
		os.startfile(str(folder))  # noqa: S606
	elif sys.platform == 'darwin':
		subprocess.Popen(['open', str(folder)])
	else:
		subprocess.Popen(['xdg-open', str(folder)])
