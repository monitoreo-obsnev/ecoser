"""ecoser: ecosystem services with the InVEST® models of the Natural Capital Alliance, fed by MonitorEO.

InVEST is a registered trademark of Stanford University. ecoser is not affiliated with nor endorsed by the Natural
Capital Alliance or Stanford University: it prepares the inputs of some InVEST models with the data that MonitorEO
downloads from Earth Engine (and local files), runs the models through the Python API of natcap.invest (Apache-2.0),
and checks their results against observations.

Flow of a recipe (recipe.py): fetch (MonitorEO) -> prep (local) -> tables (parameters with sources) -> run (InVEST)
-> validate -> report.
"""

__version__ = '0.6.0'

import os as _os
import sys as _sys


def _conda_data(prefix=_sys.prefix, environ=_os.environ):
	"""Point PROJ and GDAL to the data of the environment of ecoser when it is not activated (an app, a shortcut or
	its python called by its path): without PROJ_DATA, PROJ cannot open proj.db and no CRS can be read. Keeps the
	values already set. Returns the variables that it set."""
	out = {}
	for var, name, probe in (('PROJ_DATA', 'proj', 'proj.db'), ('GDAL_DATA', 'gdal', 'gdalvrt.xsd')):
		if environ.get(var):
			continue
		for folder in (_os.path.join(prefix, 'share', name), _os.path.join(prefix, 'Library', 'share', name)):
			if _os.path.exists(_os.path.join(folder, probe)):  # Library/share on Windows
				environ[var] = out[var] = folder
				break
	if 'PROJ_DATA' in out and not environ.get('PROJ_LIB'):  # PROJ < 9.1 reads PROJ_LIB
		environ['PROJ_LIB'] = out['PROJ_LIB'] = out['PROJ_DATA']
	return out


_conda_data()
