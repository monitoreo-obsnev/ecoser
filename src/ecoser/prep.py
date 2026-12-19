"""Local preparation of the inputs for InVEST: integer class codes, recoding of classes, unit conversions and derived
layers. The array functions work with numpy alone (and are tested without GDAL); the raster functions need GDAL.

Units are those of UDUNITS: mm, cm, 1 (fractions), t/ha, % (slopes).
"""

import numpy as np

NODATA_INT = -9999  # the NoData of monitoreo's GeoTIFFs, kept in Int16 and Int32
SOILGRIDS_LAYERS_CM = ((0, 5), (5, 15), (15, 30), (30, 60), (60, 100), (100, 200))


# arrays ------------------------------------------------------------------------------------------------------------

def to_codes(arr, nodata=NODATA_INT, dtype=np.int16, nodata_out=NODATA_INT):
	"""Class codes of an array ARR (e.g. a GeoTIFF float32 of monitoreo): NaN and NODATA (the NoData of the source)
	-> NODATA_OUT. Raises ValueError if a value is not a whole number (a layer averaged or interpolated: its codes are
	no classes)."""
	a = np.asarray(arr, dtype='float64')
	bad = np.isnan(a) | (a == nodata if nodata is not None else False)
	frac = ~bad & (np.abs(a - np.round(a)) > 1e-6)
	if frac.any():
		raise ValueError(f'{int(frac.sum())} pixels are not whole numbers: the layer was averaged or interpolated '
		                 '(download it with categorical: true)')
	info = np.iinfo(dtype)
	if (~bad).any() and (a[~bad].min() < info.min or a[~bad].max() > info.max):
		raise ValueError(f'codes outside {np.dtype(dtype).name}')
	if (~bad & (np.round(a) == nodata_out)).any():
		raise ValueError(f'a class has the code {nodata_out}, the NoData of the output')
	return np.where(bad, nodata_out, np.round(a)).astype(dtype)


def recode(codes, mapping, nodata=NODATA_INT):
	"""CODES recoded with MAPPING ({old: new}); codes not in MAPPING become NODATA (and are counted by the caller)."""
	out = np.full(codes.shape, nodata, dtype=codes.dtype)
	for old, new in mapping.items():
		out[codes == old] = new
	return out


def composite_codes(strata, classes, factor=1000, nodata=NODATA_INT):
	"""Codes of stratum x class, STRATA * FACTOR + CLASSES, in Int32 (ecoregions of RESOLVE go up to ~850 and the
	classes of WorldCover to 100: in Int16 or with a factor of 100 they would overflow or collide)."""
	s, c = np.asarray(strata, dtype=np.int64), np.asarray(classes, dtype=np.int64)
	if (c[c != nodata] >= factor).any():
		raise ValueError(f'a class code is {factor} or more: use a larger factor')
	out = np.where((s == nodata) | (c == nodata), nodata, s * factor + c)
	if out.max() > np.iinfo(np.int32).max:
		raise ValueError('codes outside int32')
	return out.astype(np.int32)


def pawc(theta33, theta1500, cfvo, depth_cm, layers=SOILGRIDS_LAYERS_CM, scale=1000.0):
	"""Plant available water content (fraction 0-1) of the soil down to DEPTH_CM: the mean of (theta33 - theta1500)
	* (1 - coarse fragments) over the LAYERS (top, bottom in cm) weighted by their thickness within DEPTH_CM.
	THETA33, THETA1500: volumetric water content at 33 and 1500 kPa of each layer (stacked on axis 0), in 1/SCALE
	(SoilGrids 2.0: 10^-3 cm3/cm3); CFVO: volume of coarse fragments in 1/SCALE (SoilGrids: cm3/dm3, i.e. 10^-3).
	DEPTH_CM: a number or an array (e.g. the root depth of each pixel)."""
	t33 = np.asarray(theta33, dtype='float64') / scale
	t15 = np.asarray(theta1500, dtype='float64') / scale
	cf = np.asarray(cfvo, dtype='float64') / scale
	depth = np.asarray(depth_cm, dtype='float64')
	total = np.zeros(np.broadcast(t33[0], depth).shape)
	weight = np.zeros_like(total)
	for i, (top, bottom) in enumerate(layers):
		ok = (t33[i] >= 0) & (t15[i] >= 0) & (cf[i] >= 0)  # SoilGrids NoData is -32768: such layers do not count
		w = np.where(ok, np.clip(np.minimum(depth, bottom) - top, 0, None), 0)
		total += w * np.clip(np.where(ok, t33[i] - t15[i], 0), 0, None) * (1 - np.clip(np.where(ok, cf[i], 0), 0, 1))
		weight += w
	with np.errstate(invalid='ignore', divide='ignore'):
		return np.where(weight > 0, total / weight, np.nan)


CN_FORMULAS = ('exact', 'temez')


def cn_from_p0(p0_mm, formula):
	"""Curve number (AMC II) from the runoff threshold P0 (mm) of the Spanish method (Témez 1987; Instrucción 5.2-IC,
	Orden FOM/298/2016). P0 is the initial abstraction Ia of the SCS method with Ia = 0.2 S, so S = 5 P0 and CN =
	25400 / (254 + S) in mm. FORMULA (to be declared, as the two differ by up to 1 CN):

	    exact   CN = 5080 / (50.8 + P0)   (the SCS relation in mm, 1 in = 25.4 mm)
	    temez   CN = 5000 / (50 + P0)     (the rounded form of Témez 1987; at most 0.4 CN apart, near P0 = 50 mm)

	The 5.2-IC multiplies the P0i of its tables by a regional factor beta (P0 = P0i * beta): apply it to P0 first if
	wanted (see cn52ic). Raises ValueError for P0 < 0."""
	p0 = np.asarray(p0_mm, dtype='float64')
	if (p0 < 0).any():
		raise ValueError('P0 must be >= 0 mm')
	if formula == 'exact':
		return 5080.0 / (50.8 + p0)
	if formula == 'temez':
		return 5000.0 / (50.0 + p0)
	raise ValueError(f"formula must be one of {', '.join(CN_FORMULAS)}, not {formula!r}")


def slope_class(slope_percent, threshold=3.0, nodata_mask=None):
	"""The slope class of Table 2.3 of the 5.2-IC: 1 where the slope is THRESHOLD % or more, 0 where it is less,
	NODATA_INT where NODATA_MASK is True or the slope is NaN."""
	s = np.asarray(slope_percent, dtype='float64')
	bad = np.isnan(s) if nodata_mask is None else (np.isnan(s) | nodata_mask)
	return np.where(bad, NODATA_INT, (s >= threshold).astype(np.int32)).astype(np.int32)


def monthly_alpha(precip_means):
	"""alpha_m of Seasonal Water Yield from the mean precipitation of each month over the area: alpha_m = P(m-1) /
	P(year), the share of the annual recharge available in month m (user guide of InVEST, for strongly seasonal
	climates). PRECIP_MEANS: the twelve monthly means (January first), in any one unit. Returns {month: alpha}; the
	alphas sum to 1. It assumes that recharge follows rain with a lag of one month: where snow stores the water of
	winter (e.g. Sierra Nevada), summer gets almost no alpha, the opposite of a baseflow fed by the thaw."""
	p = np.asarray(precip_means, dtype='float64')
	if p.shape != (12,) or np.isnan(p).any() or (p < 0).any() or p.sum() <= 0:
		raise ValueError('monthly_alpha needs twelve monthly means of precipitation, not negative, with a total > 0')
	return {m: float(p[(m - 2) % 12] / p.sum()) for m in range(1, 13)}


def cm_to_mm(a):
	return np.asarray(a, dtype='float64') * 10.0


# rasters (GDAL) ----------------------------------------------------------------------------------------------------

def read_raster(path):
	"""(array, geotransform, projection WKT, nodata) of the first band of PATH."""
	from osgeo import gdal
	ds = gdal.Open(path)
	band = ds.GetRasterBand(1)
	return band.ReadAsArray(), ds.GetGeoTransform(), ds.GetProjection(), band.GetNoDataValue()


def write_raster(path, arr, geotransform, projection, nodata):
	"""Write ARR as a compressed GeoTIFF with the type of ARR."""
	from osgeo import gdal, gdal_array
	gtype = gdal_array.NumericTypeCodeToGDALTypeCode(arr.dtype)
	ds = gdal.GetDriverByName('GTiff').Create(path, arr.shape[1], arr.shape[0], 1, gtype,
	                                          ['COMPRESS=DEFLATE', 'TILED=YES'])
	ds.SetGeoTransform(geotransform)
	ds.SetProjection(projection)
	band = ds.GetRasterBand(1)
	band.SetNoDataValue(nodata)
	band.WriteArray(arr)
	ds = None
	return path


def area_mask(path, area, layer=None):
	"""Boolean array on the grid of the GeoTIFF PATH: True on the pixels whose centre is inside the polygons of the
	vector file AREA (its LAYER, or its first one), reprojected to the CRS of the raster."""
	from osgeo import gdal, ogr
	gdal.UseExceptions()
	ds = gdal.Open(path)
	import uuid
	tmp = f'/vsimem/ecoser_area_{uuid.uuid4().hex}.gpkg'
	opts = gdal.VectorTranslateOptions(format='GPKG', dstSRS=ds.GetProjection(), layers=[layer] if layer else None,
	                                   layerName='area', geometryType='PROMOTE_TO_MULTI')
	gdal.VectorTranslate(tmp, area, options=opts)
	mem = gdal.GetDriverByName('MEM').Create('', ds.RasterXSize, ds.RasterYSize, 1, gdal.GDT_Byte)
	mem.SetGeoTransform(ds.GetGeoTransform())
	mem.SetProjection(ds.GetProjection())
	vec = ogr.Open(tmp)
	gdal.RasterizeLayer(mem, [1], vec.GetLayer(0), burn_values=[1])
	inside = mem.GetRasterBand(1).ReadAsArray().astype(bool)
	vec = None
	gdal.Unlink(tmp)
	return inside


def vector_to_crs(src, crs, dst):
	"""The vector file SRC in the CRS of the recipe (e.g. 'EPSG:25830') as a GeoPackage DST: InVEST needs every vector
	in a projected CRS in metres, and aligns the rasters but not the vectors. Returns DST."""
	from osgeo import gdal
	gdal.UseExceptions()
	gdal.VectorTranslate(dst, src, options=gdal.VectorTranslateOptions(format='GPKG', dstSRS=crs))
	return dst


def mask_outside(src, area, dst, layer=None):
	"""The GeoTIFF SRC written to DST with NoData outside the study AREA (a vector file): the grid of monitoreo covers
	the rectangle of the area, so without this InVEST would count the pixels around it in its totals. Returns DST
	and the share of pixels set to NoData."""
	arr, gt, proj, nodata = read_raster(src)
	if nodata is None:
		nodata = NODATA_INT
	inside = area_mask(src, area, layer)
	out = np.where(inside, arr, np.array(nodata, dtype=arr.dtype)).astype(arr.dtype)
	return write_raster(dst, out, gt, proj, nodata), float(1 - inside.mean())


def raster_codes(src, dst, mapping=None, dtype=np.int16):
	"""The class codes of the GeoTIFF SRC written to DST as integers (recoded with MAPPING if given)."""
	arr, gt, proj, nodata = read_raster(src)
	codes = to_codes(arr, nodata, dtype)
	if mapping:
		codes = recode(codes, mapping)
	return write_raster(dst, codes, gt, proj, NODATA_INT)


def slope_percent(dem, like=None):
	"""The slope (%) of the GeoTIFF DEM (a projected CRS in metres) as an array, with NaN on its NoData (gdal
	DEMProcessing, Horn 1981). At the coarse pixel of a recipe (e.g. 100 m) the slope is lower than on the ground:
	say so when the classes of slope of a table depend on it."""
	from osgeo import gdal
	gdal.UseExceptions()
	import uuid
	tmp = f'/vsimem/ecoser_slope_{uuid.uuid4().hex}.tif'
	gdal.DEMProcessing(tmp, dem, 'slope', options=gdal.DEMProcessingOptions(slopeFormat='percent',
	                                                                         computeEdges=True))
	ds = gdal.Open(tmp)
	band = ds.GetRasterBand(1)
	arr = band.ReadAsArray().astype('float64')
	nd = band.GetNoDataValue()
	if nd is not None:
		arr[arr == nd] = np.nan
	ds = None
	gdal.Unlink(tmp)
	return arr


def align(src, like, dst, resample='bilinear'):
	"""The raster SRC on the grid of the raster LIKE (its CRS, bounds and pixel), resampled with RESAMPLE, in DST
	(GeoTIFF, Float32, NoData -9999): a local file of another grid, for a computation pixel by pixel. Returns DST."""
	from osgeo import gdal
	gdal.UseExceptions()
	ref = gdal.Open(like)
	gt, w, h = ref.GetGeoTransform(), ref.RasterXSize, ref.RasterYSize
	gdal.Warp(dst, src, options=gdal.WarpOptions(
		format='GTiff', dstSRS=ref.GetProjection(), outputBounds=(gt[0], gt[3] + h * gt[5], gt[0] + w * gt[1], gt[3]),
		width=w, height=h, resampleAlg=resample, outputType=gdal.GDT_Float32, dstNodata=-9999,
		creationOptions=['COMPRESS=DEFLATE', 'TILED=YES']))
	return dst


def area_mean(path):
	"""The mean of the valid pixels (not NoData nor NaN) of the GeoTIFF PATH."""
	arr, _, _, nodata = read_raster(path)
	a = arr.astype('float64')
	ok = ~np.isnan(a) & ((a != nodata) if nodata is not None else True)
	if not ok.any():
		raise ValueError(f'{path}: no valid pixel')
	return float(a[ok].mean())
