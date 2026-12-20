# Getting started

## Installation

To use the app, without the command line, see [Desktop app](Desktop-app): its installers do all of this.

ecoser runs on a laptop (Windows, macOS or Linux) in its own conda environment, because `natcap.invest` needs GDAL
(ecoser finds the data of PROJ and GDAL of its environment even when it is not activated):

```bash
git clone https://github.com/monitoreo-obsnev/ecoser.git
cd ecoser
micromamba env create -f environment.yml      # or conda / mamba
micromamba activate ecoser
pip install -e .
ecoser --version
```

`environment.yml` installs Python 3.12, `natcap.invest` 3.21 and GDAL from conda-forge, and `monitoreo` from its
GitHub release. `ecoser update` installs the latest release of `monitoreo` whenever there is a newer one.

## Commands

| Command | What it does | Earth Engine |
|---|---|---|
| `ecoser check RECIPE` | Checks the recipe and its parameter tables (columns, units, sources, ranges). | No |
| `ecoser plan RECIPE` | Prints the recipe of MonitorEO that would download the Earth Engine inputs. | No |
| `ecoser run RECIPE WORKSPACE` | Updates `monitoreo` if needed (not with `--no-update`), downloads the inputs, prepares them on one grid (class codes as integers, NoData outside the outline of the area, vectors in the CRS of the recipe), validates the arguments with InVEST and runs the model. | Yes |
| `ecoser tables` | Checks the published tables against their SHA-256 in `tablas.json`. | No |
| `ecoser update` | Installs the latest release of `monitoreo`. | No |

`ecoser run` writes `ecoser_run.json` in the workspace: the versions of ecoser, `monitoreo` and `natcap.invest`, the
model and every argument, so that a run can be repeated.

## A first run

```bash
ecoser check src/ecoser/recipes/andalucia_awy.yaml
ecoser plan src/ecoser/recipes/andalucia_awy.yaml
ecoser run src/ecoser/recipes/andalucia_awy.yaml output/
```

The example recipe of Andalucía is a sketch: its local files (watersheds of the gauges in natural regime, available
water content, depth to bedrock) and its biophysical table are still to be made, so `check` reports the empty table.

Before `run`, see [Earth Engine account](Earth-Engine-account): the downloads compute in Google Earth Engine.
