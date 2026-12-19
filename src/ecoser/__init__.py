"""ecoser: ecosystem services with the InVEST® models of the Natural Capital Alliance, fed by MonitorEO.

InVEST is a registered trademark of Stanford University. ecoser is not affiliated with nor endorsed by the Natural
Capital Alliance or Stanford University: it prepares the inputs of some InVEST models with the data that MonitorEO
downloads from Earth Engine (and local files), runs the models through the Python API of natcap.invest (Apache-2.0),
and checks their results against observations.

Flow of a recipe (recipe.py): fetch (MonitorEO) -> prep (local) -> tables (parameters with sources) -> run (InVEST)
-> validate -> report.
"""

__version__ = '0.0.1'
