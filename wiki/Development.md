# Development

The team works on ecoser as on MonitorEO (see its skill `monitoreo-change`):

- a branch from `origin/main`, never commits on `main`; a pull request to `main`, merged when the workflow **Tests**
  is green;
- every download goes through the package `monitoreo` in its latest release: no Earth Engine code in ecoser;
- every value of a parameter table has a source (DOI when there is one), a scope and a unit in UDUNITS;
- the change in the code, its tests and its help;
- the wiki lives in the folder `wiki/` of the repository and changes in the same pull request as the code; once it is
  merged, the workflow **Wiki** copies `wiki/` to the wiki and publishes it (do not edit the pages in the web editor of
  the wiki: the next run overwrites them). The page *Inputs and parameters* is written by `ecoser.help.wiki_page()`:
  after changing the help, run `python -c "from ecoser import help; print(help.wiki_page(), end='')" >
  wiki/Inputs-and-parameters.md` (a test checks it);
- the product is not named after InVEST (a trademark of Stanford University), and nothing suggests endorsement.

Tests: `pytest -q -m "not ee"` (those marked `ee` compute in Earth Engine; those that need `natcap.invest` are skipped
without it).
