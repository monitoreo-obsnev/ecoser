# ecoser

Ecosystem services with InVEST models fed by MonitorEO (`monitoreo-obsnev/monitoreo`). The team works here as in
MonitorEO (see its skill `monitoreo-change`), in short:

- a branch from `origin/main`, never commits on `main`; a pull request to `main`, which the developer merges when the
  workflow Tests is green;
- ask before pushing, opening or merging a pull request, or publishing anything;
- every download goes through the package `monitoreo` in its latest release: no Earth Engine code here;
- every value of a parameter table has a source (DOI when there is one), a scope and a unit in UDUNITS; no default
  values without a source;
- the change in the code, its tests and its help (README in Spanish and English);
- say that it computes in Google Earth Engine, and with which project, before running anything that does;
- the product is not named after InVEST (a trademark of Stanford University), and nothing suggests endorsement.

The texts of the tool are in English. Answer the developer in their own language.
