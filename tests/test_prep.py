import numpy as np
import pytest

from ecoser import prep


def test_to_codes_keeps_nodata_and_refuses_averaged_codes():
	a = np.array([[10.0, 20.0], [np.nan, -9999.0]], dtype='float32')
	out = prep.to_codes(a)
	assert out.dtype == np.int16
	assert out.tolist() == [[10, 20], [-9999, -9999]]
	with pytest.raises(ValueError, match='not whole numbers'):
		prep.to_codes(np.array([10.0, 15.5]))


def test_recode_unknown_to_nodata():
	c = np.array([10, 20, 30], dtype=np.int16)
	assert prep.recode(c, {10: 1, 20: 2}).tolist() == [1, 2, -9999]


def test_composite_codes_do_not_collide():
	# ecoregion 793 with WorldCover class 100 and ecoregion 794 with class 0 must differ
	out = prep.composite_codes([793, 794, -9999], [100, 0, 10])
	assert out.dtype == np.int32
	assert out.tolist() == [793100, 794000, -9999]
	with pytest.raises(ValueError, match='larger factor'):
		prep.composite_codes([1], [1000])


def test_pawc_weighted_over_root_zone():
	# two layers of 50 cm: available water 0.20 and 0.10, no coarse fragments
	layers = ((0, 50), (50, 100))
	t33 = np.array([300, 250]) * 1.0
	t15 = np.array([100, 150]) * 1.0
	cf = np.zeros(2)
	assert prep.pawc(t33, t15, cf, 50, layers) == pytest.approx(0.20)
	assert prep.pawc(t33, t15, cf, 100, layers) == pytest.approx(0.15)
	assert prep.pawc(t33, t15, cf, 75, layers) == pytest.approx((50 * 0.2 + 25 * 0.1) / 75)
	# 50 % coarse fragments halve it
	assert prep.pawc(t33, t15, np.array([500, 500]), 100, layers) == pytest.approx(0.075)


def test_pawc_per_pixel_depth():
	layers = ((0, 50), (50, 100))
	t33 = np.array([[300, 300], [250, 250]], dtype=float)
	t15 = np.array([[100, 100], [150, 150]], dtype=float)
	out = prep.pawc(t33, t15, np.zeros((2, 2)), np.array([50, 100]), layers)
	assert out.tolist() == pytest.approx([0.20, 0.15])


def test_cn_from_p0():
	# P0 = 0 -> CN 100; P0 = 50 mm -> CN 50
	assert prep.cn_from_p0([0, 50]).tolist() == pytest.approx([100, 50])


def test_to_codes_other_nodata():
	# a local LULC with NoData 255 (uint8): those pixels become -9999, not a class 255
	assert prep.to_codes(np.array([1, 255], dtype='uint8'), nodata=255).tolist() == [1, -9999]
	assert prep.to_codes(np.array([3.0, -3.4e38]), nodata=-3.4e38).tolist() == [3, -9999]


def test_pawc_ignores_nodata_layers():
	layers = ((0, 50), (50, 100))
	out = prep.pawc(np.array([300.0, -32768]), np.array([100.0, -32768]), np.zeros(2), 100, layers)
	assert out == pytest.approx(0.20)
	assert np.isnan(prep.pawc(np.array([-32768.0, -32768]), np.array([-32768.0, -32768]), np.zeros(2), 100, layers))


def test_rasters_roundtrip(tmp_path):
	pytest.importorskip('osgeo')
	gt = (500000, 100, 0, 4100000, 0, -100)
	src = prep.write_raster(str(tmp_path / 'f.tif'), np.array([[10, 20], [-9999, 30]], dtype='float32'), gt, '',
	                        -9999)
	dst = prep.raster_codes(src, str(tmp_path / 'c.tif'), {10: 1, 20: 2})
	arr, gt2, _, nodata = prep.read_raster(dst)
	assert arr.dtype == np.int16 and arr.tolist() == [[1, 2], [-9999, -9999]] and nodata == -9999 and gt2 == gt
