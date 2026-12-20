# ecoser

**Ecosystem services with the InVEST® models of the Natural Capital Alliance, fed by MonitorEO.**

ecoser prepares the inputs of some [InVEST](https://naturalcapitalalliance.stanford.edu/software/invest) models with
the data that [MonitorEO](https://github.com/monitoreo-obsnev/monitoreo) downloads from Google Earth Engine and with
local files, runs the models through the Python API of `natcap.invest`, and checks their results against observations
(stream gauges, forest inventory plots, agricultural statistics). It works without AI: a YAML recipe and the command
line.

> **Status: skeleton (0.0.1).** No model is validated yet: read [Limitations](Limitations). The pilot area is
> Andalucía (Spain). A [desktop app](Desktop-app) runs everything without the command line.

## Principles

- **Every download goes through `monitoreo`, in its latest release** (`ecoser update`, and a check before each run):
  the same computation gives the same values as the other tools of MonitorEO. ecoser has no Earth Engine code of its
  own.
- **The parameter tables are the scientific product.** Every row has its source (a DOI when there is one), its scope
  (where it holds) and, optionally, a range for the uncertainty analysis. There are no default values without a source.
- **Results are only as good as their validation.** Each model is checked against independent observations, with a
  spatial cross-validation (leave one watershed or region out), and reported with its uncertainty.
- **Open data first.** Data with restrictive licences are used only when the information lost without them would be
  large, and every output lists the licences of its data.

## Pages

- [Desktop app](Desktop-app): install it, and run a model with your data or that of MonitorEO.
- [Getting started](Getting-started): installation, first recipe, commands.
- [Recipes](Recipes): the YAML file that describes a run.
- [Models](Models): Annual Water Yield, Seasonal Water Yield, Carbon and Crop Production, what each one needs and
  how to read it.
- [Methods](Methods): how ecoser prepares the inputs: grid, masks, curve numbers, crop coefficients, monthly alpha.
- [Parameters](Parameters): every parameter, its unit and how to set it.
- [Data sources](Data-sources): the datasets of the example recipes, their resolution, licence and citation.
- [Limitations](Limitations): what the models and their data cannot say.
- [Parameter tables](Parameter-tables): the CSV tables, their sources and how they are checked.
- [Earth Engine account](Earth-Engine-account): your own project, or the shared account of MonitorEO.
- [Development](Development): how the team works on ecoser.

## Licence and trademark

ecoser is free software under the GPL-3.0-or-later. `natcap.invest` is Apache-2.0 and is installed as a dependency;
an installer that bundles it must include its `LICENSE.txt` and `NOTICE.txt`. **InVEST is a registered trademark of
Stanford University.** ecoser is not affiliated with, nor endorsed by, the Natural Capital Alliance or Stanford
University. The data it downloads keep their own licences.
