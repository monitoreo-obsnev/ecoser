import os

from ecoser import _conda_data


def test_conda_data_points_to_the_environment(tmp_path):
	(tmp_path / 'share' / 'proj').mkdir(parents=True)
	(tmp_path / 'share' / 'proj' / 'proj.db').write_text('')
	env = {}
	assert _conda_data(str(tmp_path), env) == {'PROJ_DATA': os.path.join(str(tmp_path), 'share', 'proj'),
	                                           'PROJ_LIB': os.path.join(str(tmp_path), 'share', 'proj')}
	assert env['PROJ_DATA'].endswith('proj') and 'GDAL_DATA' not in env


def test_conda_data_keeps_what_is_set_and_finds_windows_folders(tmp_path):
	(tmp_path / 'Library' / 'share' / 'gdal').mkdir(parents=True)
	(tmp_path / 'Library' / 'share' / 'gdal' / 'gdalvrt.xsd').write_text('')
	env = {'PROJ_DATA': '/mine'}
	assert _conda_data(str(tmp_path), env) == {'GDAL_DATA': os.path.join(str(tmp_path), 'Library', 'share', 'gdal')}
	assert env['PROJ_DATA'] == '/mine'
