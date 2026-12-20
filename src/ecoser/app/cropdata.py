"""The crop data of InVEST for Crop Production: the observed yields of 175 crops (Monfreda et al. 2008), their climate
bins and percentile yields (Mueller et al. 2012) and their nutrients, which the Natural Capital Alliance publishes as
the sample data CropProduction of each release of InVEST (about 60 MB, 85 MB unzipped). ecoser does not ship them: the
app downloads them from there, as InVEST Workbench does (Download sample data), into the folder of the user's data
(~/ecoser/crop_data), and makes their folder model_data the setting crop_data of the app.

    Monfreda, C., Ramankutty, N., & Foley, J. A. (2008). Farming the planet: 2. Global Biogeochemical Cycles, 22,
      GB1022. https://doi.org/10.1029/2007GB002947
    Mueller, N. D., et al. (2012). Closing yield gaps through nutrient and water management. Nature, 490, 254-257.
      https://doi.org/10.1038/nature11420
"""

import os
import shutil
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from . import projects

URL = 'https://storage.googleapis.com/releases.naturalcapitalproject.org/invest/{version}/data/CropProduction.zip'
DEFAULT_VERSION = '3.21.0'  # the natcap.invest of environment.yml
SIZE_MB = 60


def invest_version():
	"""The installed natcap.invest (X.Y.Z), or DEFAULT_VERSION."""
	try:
		from importlib.metadata import version
		v = version('natcap.invest')
	except Exception:  # noqa: BLE001
		return DEFAULT_VERSION
	parts = v.split('+')[0].split('.')
	return '.'.join(parts[:3]) if len(parts) >= 3 and all(p.isdigit() for p in parts[:3]) else DEFAULT_VERSION


def folder():
	"""The folder of the crop data in the user's data (~/ecoser/crop_data)."""
	return projects.data_dir() / 'crop_data'


def model_data(version=None):
	"""The folder model_data of the downloaded crop data of VERSION (by default, of the installed natcap.invest), or
	None if they are not downloaded."""
	d = folder() / f'CropProduction-{version or invest_version()}' / 'model_data'
	return d if (d / 'crop_to_observed_yield.csv').exists() else None


def sample_data(version=None):
	"""The folder sample_user_data of the downloaded crop data (the sample land cover of InVEST), or None."""
	m = model_data(version)
	d = m.parent / 'sample_user_data' if m else None
	return d if d and (d / 'landcover.tif').exists() else None


def _extract(zf, dest):
	"""Extract ZF into DEST, refusing members outside it."""
	root = Path(dest).resolve()
	for info in zf.infolist():
		target = (root / info.filename).resolve()
		if root != target and root not in target.parents:
			raise ValueError(f'the zip of the crop data has a path outside its folder: {info.filename}')
	zf.extractall(root)


def download(version=None, url=None, progress=None):
	"""Download the crop data of InVEST of VERSION (by default, of the installed natcap.invest) from URL (by default,
	URL), unzip them in folder() and make their model_data the setting crop_data of the app. PROGRESS(done, total), in
	bytes, while it downloads. Returns the folder model_data."""
	version = version or invest_version()
	url = url or URL.format(version=version)
	dest = folder() / f'CropProduction-{version}'
	folder().mkdir(parents=True, exist_ok=True)
	with tempfile.TemporaryDirectory(dir=folder()) as tmp:
		zpath = os.path.join(tmp, 'CropProduction.zip')
		with urllib.request.urlopen(url, timeout=120) as r, open(zpath, 'wb') as f:
			total = int(r.headers.get('Content-Length') or 0)
			done = 0
			while True:
				chunk = r.read(1 << 20)
				if not chunk:
					break
				f.write(chunk)
				done += len(chunk)
				if progress:
					progress(done, total)
		if total and done != total:
			raise OSError(f'the download of the crop data stopped at {done} of {total} bytes: try again')
		out = os.path.join(tmp, 'out')
		with zipfile.ZipFile(zpath) as zf:
			_extract(zf, out)
		src = Path(out) / 'CropProduction'
		if not (src / 'model_data' / 'crop_to_observed_yield.csv').exists():
			raise ValueError(f'{url} has no CropProduction/model_data: not the crop data of InVEST')
		if dest.exists():
			shutil.rmtree(dest)
		shutil.move(str(src), str(dest))
	s = projects.settings()
	projects.save_settings({**s, 'crop_data': str(dest / 'model_data')})
	return dest / 'model_data'
