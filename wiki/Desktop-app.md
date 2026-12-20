# Desktop app

The app opens ecoser in a window of its own (pywebview, with the web engine of the system, and Streamlit), like the
other apps of the team (borreguil-detector). It needs no command line, and it does exactly what the command line does:
the same recipe, checks and run (only the Earth Engine account is chosen in the app, see Run).

## Install

Without administrator rights, in the folder `ecoser` of your user (Python and its libraries, about 2 GB):

- **macOS and Linux**, in the Terminal:

  ```bash
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/monitoreo-obsnev/ecoser/main/installer/unix/install.sh)"
  ```

  On macOS it puts the app `ecoser` on the Desktop (the window needs Safari 16.4 or later); on Linux, in the menu of
  applications (without GTK or Qt for the window, the app opens in the browser).
- **Windows**, in the Command Prompt:

  ```bat
  curl -fsSLo "%TEMP%\install-ecoser.bat" https://raw.githubusercontent.com/monitoreo-obsnev/ecoser/main/installer/windows/install.bat && "%TEMP%\install-ecoser.bat"
  ```

  It puts the shortcut `ecoser` on the Desktop.

The installer takes the latest release of ecoser (`ECOSER_REF` chooses another tag, branch or commit). At every start,
the app looks for a newer release and installs it if it passes its self-test; if the release needs new libraries, it
says to run the installer again. Before every download, ecoser installs the latest release of MonitorEO. From a copy of
the repository: `pip install -e .` in the environment of `environment.yml`, and `ecoser-app` (or
`ecoser-app --browser`).

## Use

1. **Projects.** Create a project from an example recipe. A project is a folder in `~/ecoser/projects/`: its recipe
   (`recipe.yaml`), the files you upload (`files/`) and its runs (`runs/`). Or **import the parameters of InVEST
   Workbench**: see [Recipes](Recipes#from-the-parameters-of-invest-workbench).
2. **Study area and period**, the first step of a new project. The study area is, on a map (OpenStreetMap, or the
   imagery of Esri from the layers button; the map needs the internet):
   - *drawn on the map*: one or more polygons or rectangles, with the tools on its left (draw, edit, move, remove);
   - *watersheds of HydroBASINS* (Lehner & Grill 2013, [10.1002/hyp.9740](https://doi.org/10.1002/hyp.9740)): choose a
     level (4, large, to 12, a few km²), move the map to your study, press *Show the watersheds of this view*, click
     the ones of your study (again to drop one) and keep *with every basin upstream* to model whole catchments (each
     becomes the union of the basin and of all that drain into it);
   - a *protected area* of WDPA or an *administrative unit* (FAO GAUL levels 1 and 2, or a municipality of Spain),
     found by its name;
   - an *uploaded file*: a zipped shapefile (with its `.shp`, `.shx`, `.dbf` and `.prj`; also as the Finder of macOS
     zips it), a GeoPackage or a GeoJSON, in any CRS (it must have one); its polygons are kept, named by a field `name`
     or `nombre` if there is one.

   The regions of MonitorEO are downloaded from Earth Engine with the account of the sidebar. The area becomes the file
   `files/study_area.gpkg` of the project, with the integer fields `ws_id` and `subws_id` (1, 2, ...: one per polygon),
   so that it is also the watersheds of Annual Water Yield, the area of interest of Seasonal Water Yield or the polygons
   of Crop Production (unless you untick it); the recipe keeps where it came from (`area_source`). The app suggests a
   projected CRS, the UTM zone of the centre of the area (of ETRS89 in Europe, EPSG:258zz; of WGS 84 elsewhere), and the
   finest pixel of 30, 50, 100, 200... m whose grid has at most 10 million pixels (a new area in the same CRS keeps the
   pixel of the recipe); change them if you need. The recipe keeps in `recipe.yaml.bak` the last text not written by
   the app (the example recipe, or yours), with its comments.

   The **period** is that of the variables that change in time (precipitation, evapotranspiration...; Carbon and Crop
   Production have none: their maps are of one date): the climate normal 1991-2020, the last 10 full years, the last
   full year, or any dates. The app warns of an input whose data begin after the period starts or end before it ends
   (as the copy of the Earth Engine data catalog of MonitorEO says), and of a period under 10 years for the water
   models, whose results are means of catchments without change of storage.
3. **Recipe.** Upload your data and tables (rasters as GeoTIFF, vectors as GeoPackage, tables as CSV). Then, in the
   form, choose for every input of the model where it comes from:
   - *Earth Engine: source of ecoser*, as in the example recipes (see [Data sources](Data-sources));
   - *Earth Engine: catalog of MonitorEO*, any of its variables, with the metric over the period;
   - *Earth Engine: any dataset*, by its ID and band (an image, or a collection aggregated over the period);
   - *my file*, one you uploaded;

   and for every table, one of ecoser (including the tables that ecoser builds) or yours; the area, the CRS, the pixel
   and the period; and the parameters, each with its explanation (see [Parameters](Parameters)). The tab *Recipe (YAML)*
   shows and edits the same recipe. The panel *Check* lists every problem, with the checks of `ecoser check`, and what
   MonitorEO will download.
4. **Run.** It says first whether the run computes in Google Earth Engine and with which project: the **shared account
   of MonitorEO** (by default; its quota belongs to everyone) or **your project** (sidebar). The account of the
   sidebar wins over a `project:` written in the recipe, and the app warns when they differ. The run goes in another
   process, with its log live; it can be cancelled. One run at a time.
5. **Results.** For each run: a preview of each raster (colours between its 2nd and 98th percentiles, NoData
   transparent) with its summary (pixels, minimum, mean, maximum, sum), the attribute tables of the vectors (results by
   watershed or polygon: the ones to interpret), the tables, and the folder of the run as a zip: the recipe as it ran,
   its log, the inputs as InVEST read them and every output, with `ecoser_run.json` (versions and arguments, to repeat
   it).

Read [Limitations](Limitations) before using a result.

## Troubleshooting

- The messages of the app go to `~/ecoser/output.log` when it is opened from its icon.
- `python -m ecoser.app.launcher --selftest` (with the Python of `~/ecoser/env`) checks that every library works.
- A blank window on macOS: update macOS (Safari 16.4 or later), or, while the app is open, open in Chrome or Firefox
  the address that the window gives (usually `http://localhost:8601`).
