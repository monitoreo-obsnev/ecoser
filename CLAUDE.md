# ecoser

Ecosystem services with InVEST models fed by MonitorEO (`monitoreo-obsnev/monitoreo`). The team works here as in
MonitorEO (see its skill `monitoreo-change`), in short:

- a branch from `origin/main`, never commits on `main`; a pull request to `main`, which the developer merges when the
  workflow Tests is green;
- ask before pushing, opening or merging a pull request, or publishing anything;
- every change that users get (`src/`, `environment.yml`, `installer/`) is released (Javier, 2026-12-19): its pull
  request raises the version (`pyproject.toml`, `src/ecoser/__init__.py`, `CITATION.cff`; a patch for fixes and small
  changes, a minor for a new model or feature) and writes its entry in the changes of the README (ES and EN); once it
  is merged, the workflow Release tags `v<version>` on `main` and publishes the release, so nobody tags by hand. The
  check Version of the workflow Tests fails if the version or its notes are missing. Changes only to the docs, the
  tests or the workflows wait for the next release;
- every download goes through the package `monitoreo` in its latest release: no Earth Engine code here;
- every value of a parameter table has a source (DOI when there is one), a scope and a unit in UDUNITS; no default
  values without a source;
- the change in the code, its tests and its help (README in Spanish and English);
- the wiki lives in `wiki/` (English) and changes in the same pull request; after the merge the workflow Wiki publishes
  it, so nobody pushes the wiki by hand (`wiki/Inputs-and-parameters.md` is `ecoser.help.wiki_page()`, checked by a
  test);
- say that it computes in Google Earth Engine, and with which project, before running anything that does;
- the product is not named after InVEST (a trademark of Stanford University), and nothing suggests endorsement.

The texts of the tool are in English. Answer the developer in their own language.
