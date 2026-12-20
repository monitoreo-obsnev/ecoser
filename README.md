# ecoser

<p align="center"><img src="docs/logo/logo-1400.png" alt="ecoser" width="420"></p>

*Servicios ecosistémicos con los modelos InVEST® de la Natural Capital Alliance, alimentados por MonitorEO*
· *[English below](#english)*

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.25419691.svg)](https://doi.org/10.5281/zenodo.25419691)

**Estado: primera versión (0.1.0), para ensayo.** Los valores de las tablas de parámetros tienen fuente, pero no se han calibrado ni validado en Andalucía: ver [Plan](#plan) y [Limitations](https://github.com/monitoreo-obsnev/ecoser/wiki/Limitations). Documentación (en inglés): la [wiki](https://github.com/monitoreo-obsnev/ecoser/wiki).

ecoser prepara las entradas de algunos modelos de [InVEST](https://naturalcapitalalliance.stanford.edu/software/invest)
con los datos que [MonitorEO](https://github.com/monitoreo-obsnev/monitoreo) descarga de Google Earth Engine y con
ficheros locales, ejecuta los modelos con la API de Python de `natcap.invest` y contrasta sus resultados con
observaciones (aforos, parcelas de inventario, estadísticas agrarias). Funciona sin IA: una receta YAML y la línea de
comandos.

- **Toda descarga pasa por `monitoreo`, en su última versión**: `ecoser run` la instala antes de descargar (salvo con
  `--no-update`) y guarda la versión usada en `ecoser_run.json`. El mismo cálculo da los mismos valores que el resto de
  herramientas de MonitorEO.
- **Solo cuenta el área de estudio**: la rejilla de monitoreo cubre el rectángulo del área, y ecoser pone NoData fuera
  de su contorno antes de InVEST. Los vectores se reproyectan al CRS de la receta.
- **Las tablas de parámetros son el producto científico**: cada fila con su fuente (DOI) y su ámbito, y rangos para el
  análisis de incertidumbre (`src/ecoser/tablas/`). No hay valores por defecto sin fuente. Una tabla tuya tal como la
  lee InVEST (de un proyecto del Workbench, por ejemplo) se acepta como está, con un aviso si le faltan `source` y
  `scope`.
- **Modelos**: Annual Water Yield, Seasonal Water Yield (mensual: escorrentía rápida y flujo base), Carbon y Crop
  Production (percentil). Piloto: Andalucía.
- **Número de curva de la norma española** (Seasonal Water Yield): con `biophysical: {cn: 52ic, kc: ..., practice: mean,
  formula: exact}`, ecoser construye la tabla biofísica a partir de la **Tabla 2.3 de la Instrucción 5.2-IC** (Orden
  FOM/298/2016, umbral de escorrentía P0 por uso de CORINE Land Cover, pendiente y grupo de suelo), con un cruce
  documentado de los 44 usos de CORINE nivel 3 (`tablas/clc_52ic.csv`). Divide cada uso por pendiente (≥ 3 % o
  < 3 %) con el DEM de la receta. Por defecto usa P0i, sin el coeficiente regional β de la norma (calibrado con
  caudales punta, casi siempre mayor que 1): eso **sobrestima la escorrentía rápida y subestima la recarga**, y se puede
  corregir con `beta:` (el βm de la región, con su fuente). También acepta una rejilla
  de CN o de P0 (`cn: raster` con la entrada `cn` o `p0`). Con `alpha_m: precipitation` calcula
  alpha_m = P(m−1)/P(anual) con la precipitación mensual de la receta (`src/ecoser/recipes/andalucia_swy_52ic.yaml`).
- **Kc de FAO-56** (Seasonal Water Yield): con `kc: fao56`, los cultivos de CORINE toman la curva de Kc de FAO-56
  (Tablas 11 y 12, fases y siembras mediterráneas; olivar con los Kc mensuales medidos en España) y la vegetación
  natural, el Kc mensual de cada píxel a partir de su fracción de cubierta (NDVI de cada mes) y su altura (FAO-56,
  cap. 9, ec. 98-101), con las entradas `ndvi` (mensual) y `canopy_height` (p. ej. la altura de dosel de ETH, Lang et al.
  2023). Son Kc sin estrés hídrico. Sin `u2` y `rhmin` son los de un clima subhúmedo (algo bajos para los veranos
  secos de Andalucía), y sin `rl` no reducen la transpiración de la vegetación esclerófila (Kc altos en el bosque y el
  matorral mediterráneos).
- **Recetas sin ficheros** (`global_carbon`, `global_awy`, `global_swy`): todas las entradas de Earth Engine
  y las tablas construidas con mapas del área, cada valor con su fuente (`src/ecoser/defaults.py`, `tablas/`).
  Carbon: los depósitos de cada clase de WorldCover son la media de los mapas de carbono (Spawn et al. 2020,
  SoilGrids 2.0), y la hojarasca de los bosques, la del Nivel 1 del IPCC (2006, vol. 4, tabla 2.2) para el clima de
  cada píxel (TerraClimate; sin madera muerta, que esa tabla no da). Annual Water Yield: el PAWC de SoilGrids 2.0, la
  profundidad hasta la roca de Shangguan et al. (2017; solo España en MonitorEO, con aviso fuera), la profundidad de
  raíz D95 de Schenk y Jackson (2002, tabla 4) por clase y bioma de RESOLVE, y el Kc anual de FAO-56 de cada clase
  (media de los Kc mensuales de cada píxel ponderados por la ET0, con aviso si sale del rango 0,15–1,25: FAO-56, ec. 72). Seasonal
  Water Yield: los números de curva de la tabla 2-2 de TR-55 por clase de WorldCover y grupo hidrológico de
  HiHydroSoil v2.0 (los grupos duales, como D), el Kc mensual de FAO-56 y los eventos de lluvia de ERA5-Land (días con
  1 mm o más de cada mes, con `above` de monitoreo). Los cruces de clases (`worldcover_tr55.csv`,
  `resolve_sj2002.csv`) dicen qué supone cada elección.

```bash
micromamba env create -f environment.yml && micromamba activate ecoser
pip install -e .                            
ecoser check src/ecoser/recipes/andalucia_awy.yaml     # receta y tablas, sin Earth Engine
ecoser plan src/ecoser/recipes/andalucia_awy.yaml      # la receta de monitoreo que descargaría las entradas
ecoser run src/ecoser/recipes/andalucia_awy.yaml salida/
ecoser run --no-update src/ecoser/recipes/andalucia_swy.yaml salida_swy/   # sin instalar otra versión de monitoreo
ecoser import parametros.invest.json receta.yaml       # una receta de los parámetros del InVEST Workbench
```

Earth Engine calcula con el proyecto de la receta (`project:`) o de `EE_PROJECT`. Sin ninguno de los dos, calcula con la
cuenta compartida de MonitorEO, como sus demás herramientas (ecoser es una de ellas desde la versión de `monitoreo` que
la añade a `monitoreo.services.APPS`), con sus
[condiciones de uso](https://github.com/monitoreo-obsnev/monitoreo/wiki/Conceptos#condiciones-de-uso-de-la-cuenta-compartida)
y su cuota de research EECUs por usuario.

## App de escritorio

La app (en inglés) abre ecoser en su propia ventana (pywebview con Streamlit, como
[borreguil-detector](https://github.com/monitoreo-obsnev/borreguil-detector)), sin línea de comandos:

- **Proyectos**: una receta, sus ficheros y sus ejecuciones, en `~/ecoser/projects/` (`ECOSER_DATA_DIR`). Se crean
  eligiendo qué modelar, con un nombre automático que se puede cambiar, y se pueden renombrar y borrar. Para Carbon,
  Annual Water Yield y Seasonal Water Yield hay un ejemplo listo para ejecutar sobre una cuenca de Sierra Nevada.
- **Área y periodo de estudio**, el primer paso de un proyecto nuevo: el área, en un mapa (OpenStreetMap o imagen de
  Esri), son polígonos o rectángulos dibujados en él, las cuencas de [HydroBASINS](https://doi.org/10.1002/hyp.9740)
  de la vista que se pulsen (con toda la cuenca aguas arriba, si se quiere), un área protegida de WDPA, una unidad
  administrativa de FAO GAUL o un municipio de España (buscados por su nombre) o un fichero subido (shapefile en zip,
  GeoPackage, GeoJSON). Se guarda como
  `files/study_area.gpkg` (con `ws_id`, para usarlo como las cuencas de los modelos de agua) y sugiere el CRS (la zona
  UTM) y el píxel. El periodo se elige entre la normal climática 1991-2020, los últimos 10 años o uno, o se escribe, y
  avisa de las entradas cuyos datos no cubren el periodo.
- **Receta**: un formulario en el que cada entrada (raster o vector) y cada tabla CSV del modelo sale de una fuente de
  ecoser (las de las recetas de ejemplo), de una variable del catálogo de MonitorEO, de cualquier dataset de Earth
  Engine o de un fichero propio subido a la app; los parámetros del modelo, con su explicación; y el YAML, editable.
  Las comprobaciones son las de `ecoser check`.
- **Ejecutar**: en otro proceso (se puede cancelar), con el registro en directo. Antes avisa de si calcula en Earth
  Engine y con qué proyecto: la cuenta compartida de MonitorEO (por defecto) o el proyecto propio.
- **Resultados**: vista previa y resumen de cada raster, tablas de los vectores por cuenca o polígono, y un zip de la
  ejecución (receta, registro, entradas y salidas de InVEST, versiones en `ecoser_run.json`).
- Al abrirse busca una versión nueva de ecoser (su última *release*) y la instala si pasa el autodiagnóstico; antes
  de cada descarga, instala la última versión de `monitoreo`.

Instalación, sin permisos de administrador (Python y librerías en `~/ecoser`, unos 2 GB):

```bash
# macOS y Linux, en la Terminal
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/monitoreo-obsnev/ecoser/main/installer/unix/install.sh)"
```

```bat
rem Windows, en el Símbolo del sistema
curl -fsSLo "%TEMP%\install-ecoser.bat" https://raw.githubusercontent.com/monitoreo-obsnev/ecoser/main/installer/windows/install.bat && "%TEMP%\install-ecoser.bat"
```

Desde una copia del repositorio: `pip install -e .` en el entorno de `environment.yml` y `ecoser-app` (o
`ecoser-app --browser`). Una versión nueva de la app se publica con una *release* de ecoser (etiqueta `v<versión>`).

## Plan

Ver la propuesta de implementación del proyecto. Fases: F0, exportación categórica de capas externas en `monitoreo`
(hecha: `categorical: true`, desde monitoreo v0.3.114); F1, este esqueleto; F2, Carbon;
F3, Annual Water Yield con validación en cuencas aforadas de Andalucía (ROEA); F4, Crop Production;
F5, app de escritorio como [borreguil-detector](https://github.com/monitoreo-obsnev/borreguil-detector) (hecha:
ver [App de escritorio](#app-de-escritorio)).

## Cambios

Cada versión es una *release* de GitHub, que Zenodo archiva con su propio DOI. Toda PR que cambie lo que
reciben los usuarios (`src/`, `environment.yml`, `installer/`) sube la versión y añade aquí su entrada; al fusionarla,
el workflow Release crea la etiqueta `v<versión>` y publica la *release*, que la app instala sola.

### 0.7.2 (2026-12-20)

- App, página Receta: junto a cada entrada, tabla y parámetro, una explicación breve y un enlace a su sección de la
  nueva página de la wiki *Inputs and parameters*, que `ecoser.help.wiki_page()` escribe con los mismos textos.
- App: los pilotos de Andalucía ya no se ofrecen al crear un proyecto (necesitan ficheros locales que aún no existen y
  los ejemplos listos para ejecutar los sustituyen). Sus recetas siguen en `src/ecoser/recipes/` para la línea de
  órdenes y la validación futura con las estaciones de aforo de la ROEA.

### 0.7.1 (2026-12-20)

- Resultados: cada raster lleva la unidad y la descripción que InVEST da a esa salida (su `MODEL_SPEC`, en UDUNITS:
  `mm`, `mm year-1`, `t ha-1`...) en la leyenda y en el resumen, con el total sobre el área (t, m3) cuando la unidad es
  por hectárea o una lámina de agua; las columnas de vectores y tablas, con su unidad. Ahora también se ven las
  salidas de `output/` y `output/per_pixel/` (Annual Water Yield), que no aparecían.

### 0.7.0 (2026-12-20)

- App: un proyecto nuevo se crea eligiendo solo qué modelar; su nombre se pone solo (`carbon_1`, `awy_1`...) y se
  puede cambiar después. En *Your projects*, cada proyecto se abre, se renombra o se borra (con confirmación; no
  mientras se ejecuta). Los pilotos de Andalucía, que necesitan ficheros locales, solo aparecen si se piden. La
  importación de los parámetros de InVEST Workbench tampoco pide nombre.
- App: ejemplos listos para ejecutar de Carbon, Annual Water Yield y Seasonal Water Yield: la receta sin ficheros del
  modelo sobre una cuenca pequeña de Sierra Nevada (Granada; HydroBASINS 2090704140, nivel 9, 127 km²,
  [Lehner y Grill 2013](https://doi.org/10.1002/hyp.9740)), con su CRS, píxel y periodo, que la app trae en
  `src/ecoser/examples/` (crearlos no usa Earth Engine; ejecutarlos, sí).
- App: los datos de cultivos de InVEST (rendimientos observados de [Monfreda et al. 2008](https://doi.org/10.1029/2007GB002947)
  y por percentil y clima de [Mueller et al. 2012](https://doi.org/10.1038/nature11420), unos 60 MB) se descargan con
  un botón desde las *releases* de InVEST a `~/ecoser/crop_data` y quedan como ajuste de la app. Con ellos, un ejemplo
  de Crop Production sin Earth Engine: la muestra de InVEST (usos del suelo de 30 m en Oregón, EE. UU.; cebada, trigo
  y soja).
- Crop Production: los códigos del uso del suelo que no están en `landcover_to_crop` no son cultivos (InVEST solo
  avisa), así que no se exige una fila para cada código.
- Corregido: `global_awy` y `global_swy` no se ejecutaban, porque la comprobación de los códigos tomaba el bioma de
  RESOLVE y el grupo hidrológico del suelo por usos del suelo sin fila `lucode`. Solo se comprueban las entradas de
  uso del suelo (`land_cover` en los modelos).

### 0.6.0 (2026-12-19)

- Recetas sin ficheros: `global_carbon`, `global_awy` (con la profundidad hasta la roca de MonitorEO, solo en España:
  fuera, la tuya) y `global_swy`, con sus tablas construidas con mapas del área y sus fuentes (ver arriba). La app las
  ofrece primero al crear un proyecto.
- Annual Water Yield: `biophysical: {from: maps, ndvi_soil: ..., ndvi_veg: ...}` (profundidad de raíz de Schenk y
  Jackson 2002 por clase de WorldCover y bioma, Kc anual de FAO-56 ponderado por la ET0) y PAWC de SoilGrids 2.0
  cuando falta la entrada `pawc`.
- Seasonal Water Yield: `cn: tr55` con `lulc: worldcover` (TR-55, tabla 2-2), `kc: fao56` para WorldCover, `rain_events:
  {from: maps}` con la entrada mensual `rain_days`, y los grupos hidrológicos duales (14, 24, 34) como D.
- Carbon: `carbon_pools: {from: maps, dead: ipcc2006, forest: [10, 95]}`: c_above y c_below de Spawn et al. (2020) y c_soil de SoilGrids 2.0, medias por clase de WorldCover; c_dead, la hojarasca del IPCC (2006).
- Crop Production: la carpeta de datos de cultivos de InVEST como ajuste de la app.
- Aviso cuando la profundidad hasta la roca de MonitorEO (península, Baleares y Canarias) no cubre el área.

### 0.5.0 (2026-12-19)

- App: cada entrada con *my file* y cada tabla de la receta tienen su propio botón de subida, donde se eligen; el
  fichero va a `files/` y queda elegido (un *shapefile* con su `.shx`, `.dbf` y `.prj`). Una entrada mensual local
  se elige como su tabla `month,path` (CSV), que se sube con sus rásteres: sus rutas relativas son a la carpeta de la
  tabla, como las lee InVEST, y *Check* dice qué rásteres faltan.

### 0.4.0 (2026-12-19)

- Importa los parámetros del InVEST Workbench (*Save as > Parameters only*, `.invest.json`, o el `.invs.json`
  antiguo) de Carbon, Annual Water Yield, Seasonal Water Yield y Crop Production (percentil): en la app, en
  *Projects > Or import the parameters of InVEST Workbench*, y con `ecoser import`. Sus ficheros, tablas y parámetros
  pasan a la receta; el área de estudio es el vector del modelo (cuencas, AOI o polígonos) y la malla la de la
  cubierta del suelo. Las notas de la receta dicen lo que se deja fuera (valoración, demanda, recarga o zonas
  climáticas propias) y qué ficheros no están en el ordenador.
- Al importar: las rutas de otro sistema (`C:\...` en macOS o Linux) se buscan por su nombre junto al fichero de parámetros, y si no están se piden por su nombre; los parámetros con coma decimal se leen bien.

### 0.3.0 (2026-12-19)

- Las tablas de InVEST se aceptan como están: nombres de columna en mayúsculas o minúsculas, separadas por comas,
  punto y coma o tabuladores, con o sin el BOM de Excel; sin `source` y `scope` se ejecutan con un aviso (en *Check* de la app, en
  `ecoser check` y en el registro y `ecoser_run.json` de la ejecución). Las tablas de ecoser siguen exigiéndolos.
- Tablas del Excel en español: en cp1252 y con coma decimal (con `;` como separador), con un aviso. Cada código de la
  cubierta debe tener su fila `lucode`: *Check* y la ejecución lo comprueban antes de InVEST.

### 0.2.0 (2026-12-19)

- App: el paso **Área y periodo de estudio** tras crear un proyecto, con un mapa: polígonos dibujados, cuencas de
  HydroBASINS (con todo lo que drena a ellas), área protegida de WDPA, unidad administrativa o municipio, o fichero
  subido; el
  área se guarda como fichero del proyecto y es también las cuencas de los modelos de agua. CRS y píxel sugeridos.
  Periodo con opciones y avisos sobre las fechas de los datos. Las regiones se descargan con `monitoreo`
  (una versión con las cuencas de HydroBASINS, monitoreo-obsnev/monitoreo#315).
- Recetas: clave `area_source`, de dónde salió el fichero del área, para repetirlo.
- El área solo se usa por defecto como cuencas de Annual Water Yield o Seasonal Water Yield cuando son cuencas de HydroBASINS (los resultados de agua solo tienen sentido en cuencas enteras); avisos de polígonos solapados y de ficheros con varias capas; los polígonos dibujados quedan en `files/study_area_drawn.geojson`; CRS sugerido REGCAN95 en Canarias y LAEA Europa (EPSG:3035) para áreas de Europa más anchas de 6°.

### 0.1.0 (2026-12-19)

- Primera versión: Carbon, Annual Water Yield, Seasonal Water Yield y Crop Production, con datos que descarga
  `monitoreo` (v0.3.119) y ficheros locales; recetas de ejemplo de Annual y Seasonal Water Yield en Andalucía.
- Seasonal Water Yield con números de curva de la Instrucción 5.2-IC (tabla 2.3) cruzados con CORINE Land Cover,
  rásters de CN o P0 y alfa mensual a partir de la precipitación.
- Kc de FAO-56: cultivos por clase de CORINE y método de la cubierta por píxel a partir del NDVI y la altura.
- App de escritorio con instaladores para Windows, macOS y Linux, y actualización desde las *releases* de ecoser.

## Cómo citarlo

Javier Martínez-López y Domingo Alcaraz-Segura (Universidad de Granada). GitHub lo cita desde *Cite this repository*
(`CITATION.cff`); Zenodo archiva cada *release* con su propio DOI (`.zenodo.json`). Cita el DOI de todas las versiones,
[10.5281/zenodo.25419691](https://doi.org/10.5281/zenodo.25419691), o el de la versión que hayas usado.

## Licencia y marca

GPL-3.0-or-later. `natcap.invest` es Apache-2.0 (compatible) y se instala como dependencia; si un instalador lo
empaqueta, debe incluir su `LICENSE.txt` y su `NOTICE.txt`. **InVEST es una marca registrada de la Universidad de
Stanford.** ecoser no está afiliado ni respaldado por la Natural Capital Alliance ni por Stanford. Los datos que se
descargan mantienen sus licencias, y cada salida las lista.

---

## English

ecoser prepares the inputs of some [InVEST](https://naturalcapitalalliance.stanford.edu/software/invest) models with the
data that [MonitorEO](https://github.com/monitoreo-obsnev/monitoreo) downloads from Google Earth Engine and with local
files, runs them through the Python API of `natcap.invest`, and checks the results against observations. It works
without AI: a YAML recipe and the command line. Models: Annual Water Yield, Seasonal Water Yield (monthly quickflow and
baseflow), Carbon and Crop Production. Every download goes through the latest release of `monitoreo`, which
`ecoser run` installs first (unless `--no-update`); the inputs are masked to the outline of the study area.
Parameter tables carry a source (DOI) and scope on every row; a table of yours as InVEST reads it is accepted as it
is, with a warning when it lacks them. For Seasonal Water Yield, ecoser can build the curve
numbers from Table 2.3 of the Spanish Instrucción 5.2-IC (runoff threshold P0 by CORINE land use, slope and soil
group; `biophysical: {cn: 52ic, kc: ..., practice: mean, formula: exact}`, with a documented crosswalk from the 44
CORINE level-3 classes; by default without the regional factor beta of the norm, calibrated on flood peaks and
mostly above 1, which overestimates quickflow and underestimates recharge: give `beta:` to correct it), or from a raster of CN or P0
(`cn: raster`), and alpha_m = P(m−1)/P(year) from the monthly precipitation of the recipe (`alpha_m: precipitation`).
With `kc: fao56`, the crops of CORINE take the Kc curves of FAO-56 (Tables 11 and 12, Mediterranean stages; olive
groves with the monthly Kc measured in Spain) and natural vegetation the Kc of each pixel from its ground cover and
height (FAO-56 chapter 9, Eq. 98–101; inputs `ndvi`, monthly, and `canopy_height`), optionally adjusted to the
climate (`u2`, `rhmin`) and to stomatal control (`rl`, `tmean`).

Recipes without files (`global_carbon`, `global_awy`, `global_swy`) take every input from
Earth Engine and build their tables from maps of the area, each value with its source (`src/ecoser/defaults.py`,
`tablas/`): for Carbon, the mean of the maps of carbon over each class of WorldCover and the Tier 1 litter of IPCC
(2006, Vol. 4, Table 2.2) in the forests, by the climate of each pixel; for Annual Water Yield, the PAWC of SoilGrids
2.0, the depth to bedrock of Shangguan et al. (2017; only Spain in MonitorEO, with a warning elsewhere), the root depth
D95 of Schenk & Jackson (2002, Table 4) by class and biome of RESOLVE, and the annual Kc of FAO-56 of each class (the
monthly Kc of each pixel weighted by ET0, with a warning outside 0.15–1.25: FAO-56 Eq. 72); for Seasonal Water Yield, the curve numbers
of TR-55 Table 2-2 by class of WorldCover and hydrologic soil group of HiHydroSoil v2.0 (dual groups as D), the
monthly Kc of FAO-56 and the rain events of ERA5-Land (the days of each month with 1 mm or more, with `above` of
monitoreo). The crosswalks of classes (`worldcover_tr55.csv`, `resolve_sj2002.csv`) say what each choice assumes.

**Desktop app.** `ecoser-app` opens ecoser in a window of its own (pywebview and Streamlit, like borreguil-detector):
projects in `~/ecoser` (created by choosing what to model, with a name of their own that can be changed, and deleted
from the app); first the study area and period of a new project, on a map: polygons or rectangles drawn on it, the
watersheds of HydroBASINS of the view clicked on the map (each with every basin upstream, if asked), a protected area
of WDPA, an administrative unit of FAO GAUL or a municipality of Spain (found by name) or an uploaded file (zipped
shapefile, GeoPackage, GeoJSON), saved as `files/study_area.gpkg` (with `ws_id`, so that it is also the watersheds of
the water models) with a suggested CRS (the UTM zone) and pixel; and the period, from presets or typed, with warnings
about the dates of the data; a form where every input (raster or vector) and every CSV table of the model comes from a
source of ecoser, a variable of the MonitorEO catalog, any Earth Engine dataset or a file uploaded by the user, with
the parameters of the model explained and the YAML editable; runs in another process with a live log, saying first
whether and with which project it computes in Earth Engine; results with a preview and summary of each raster, the
tables of the vectors and a zip of the run. At start it installs the latest release of ecoser if it passes the
self-test. Installers without administrator rights (Python and libraries in `~/ecoser`, about 2 GB):

```bash
# macOS and Linux, in the Terminal
/bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/monitoreo-obsnev/ecoser/main/installer/unix/install.sh)"
```

```bat
rem Windows, in the Command Prompt
curl -fsSLo "%TEMP%\install-ecoser.bat" https://raw.githubusercontent.com/monitoreo-obsnev/ecoser/main/installer/windows/install.bat && "%TEMP%\install-ecoser.bat"
```

Status: first version (0.1.0), for testing. The values of the parameter tables have sources, but they have not been
calibrated nor validated in Andalucía: see the [limitations](https://github.com/monitoreo-obsnev/ecoser/wiki/Limitations).
Documentation (in English): the [wiki](https://github.com/monitoreo-obsnev/ecoser/wiki).

Earth Engine computes with the project of the recipe (`project:`) or `EE_PROJECT`. Without either, it computes with
the shared account of MonitorEO, like its other tools (ecoser is one of them from the version of `monitoreo` that adds
it to `monitoreo.services.APPS`), under its
[terms of use](https://github.com/monitoreo-obsnev/monitoreo/wiki/Concepts#terms-of-use-of-the-shared-account) and
its quota of research EECUs per user.

**Changes.** Each version is a release of GitHub, archived by Zenodo with a DOI of its own. Every pull request that
changes what users get (`src/`, `environment.yml`, `installer/`) raises the version and adds its entry here; once it
is merged, the workflow Release tags `v<version>` and publishes the release, which the app installs by itself.

*0.7.2 (2026-12-20)*

- App, page Recipe: next to each input, table and parameter, a short explanation and a link to its section of the new
  wiki page *Inputs and parameters*, which `ecoser.help.wiki_page()` writes from the same texts.
- App: the pilots of Andalucía are no longer offered when creating a project (they need local files that do not exist
  yet, and the ready-to-run examples replace them). Their recipes stay in `src/ecoser/recipes/` for the command line
  and the future validation against the gauging stations of ROEA.

*0.7.1 (2026-12-20)*

- Results: each raster has the unit and description that InVEST gives that output (its `MODEL_SPEC`, in UDUNITS: `mm`,
  `mm year-1`, `t ha-1`...) in the legend and the summary, with the total over the area (t, m3) when the unit is per
  hectare or a depth of water; the columns of vectors and tables, with their unit. The outputs of `output/` and
  `output/per_pixel/` (Annual Water Yield), which did not appear, are shown now.

*0.7.0 (2026-12-20)*

- App: a new project is created by choosing only what to model; it is named by itself (`carbon_1`, `awy_1`...) and
  can be renamed later. In *Your projects*, each project is opened, renamed or deleted (with a confirmation; not while
  it runs). The pilots of Andalucía, which need local files, are offered only when asked for. The import of the
  parameters of InVEST Workbench does not ask for a name either.
- App: ready-to-run examples of Carbon, Annual Water Yield and Seasonal Water Yield: the recipe without files of the
  model over a small watershed of Sierra Nevada (Granada; HydroBASINS 2090704140, level 9, 127 km²,
  [Lehner & Grill 2013](https://doi.org/10.1002/hyp.9740)), with its CRS, pixel and period, which the app ships in
  `src/ecoser/examples/` (making them needs no Earth Engine; running them does).
- App: the crop data of InVEST (observed yields of [Monfreda et al. 2008](https://doi.org/10.1029/2007GB002947) and
  percentile yields by climate bin of [Mueller et al. 2012](https://doi.org/10.1038/nature11420), about 60 MB) are
  downloaded with a button from the releases of InVEST to `~/ecoser/crop_data` and become the setting of the app.
  With them, an example of Crop Production without Earth Engine: the sample of InVEST (a land cover of 30 m in
  Oregon, USA; barley, wheat and soybean).
- Crop Production: the codes of the land cover that `landcover_to_crop` does not list grow no crop (InVEST only warns),
  so no row is required for each code.
- Fixed: `global_awy` and `global_swy` did not run, because the check of the codes took the biome of RESOLVE and the
  hydrologic soil group for land covers without a row `lucode`. Only the land cover inputs (`land_cover` in the models)
  are checked.

*0.6.0 (2026-12-19)*

- Recipes without files: `global_carbon`, `global_awy` (with the depth to bedrock of MonitorEO, only in Spain: elsewhere,
  yours) and `global_swy`, with their tables built from maps of the area and their sources (see above). The app offers
  them first when a project is created.
- Annual Water Yield: `biophysical: {from: maps, ndvi_soil: ..., ndvi_veg: ...}` (root depth of Schenk & Jackson 2002
  by class of WorldCover and biome, annual Kc of FAO-56 weighted by ET0) and the PAWC of SoilGrids 2.0 when the input
  `pawc` is not given.
- Seasonal Water Yield: `cn: tr55` with `lulc: worldcover` (TR-55 Table 2-2), `kc: fao56` for WorldCover,
  `rain_events: {from: maps}` with the monthly input `rain_days`, and the dual hydrologic soil groups (14, 24, 34) as D.
- Carbon: `carbon_pools: {from: maps, dead: ipcc2006, forest: [10, 95]}`: c_above and c_below of Spawn et al. (2020) and c_soil of SoilGrids 2.0, means by class of WorldCover; c_dead, the litter of IPCC (2006).
- Crop Production: the InVEST crop data folder as a setting of the app.
- A warning when the depth to bedrock of MonitorEO (the Peninsula, the Balearic and the Canary Islands) does not cover
  the area.

*0.5.0 (2026-12-19)*

- App: each input with *my file* and each table of the recipe has its own upload button, where it is chosen; the file
  goes to `files/` and is chosen (a shapefile with its `.shx`, `.dbf` and `.prj`). A local monthly input is chosen as
  its table `month,path` (CSV), uploaded with its rasters: its relative paths are to the folder of the table, as InVEST
  reads them, and *Check* says which rasters are missing.

*0.4.0 (2026-12-19)*

- Imports the parameters of InVEST Workbench (*Save as > Parameters only*, `.invest.json`, or the older
  `.invs.json`) of Carbon, Annual Water Yield, Seasonal Water Yield and Crop Production (percentile): in the app, in
  *Projects > Or import the parameters of InVEST Workbench*, and with `ecoser import`. Their files, tables and
  parameters go into the recipe; the study area is the vector of the model (watersheds, AOI or polygons) and the grid
  that of the land cover. The notes of the recipe say what is left out (valuation, demand, local recharge or climate
  zones of your own) and which files are not on the computer.
- On import, paths of another system (`C:\...` on macOS or Linux) are looked for by their name next to the parameter set, else asked for by their name; parameters with a decimal comma are read.

*0.3.0 (2026-12-19)*

- Tables of InVEST are accepted as they are: column names in any case, separated by commas, semicolons or tabs, with or
  without the BOM of Excel; without `source` and `scope` they run with a warning (in *Check*, in `ecoser check` and in
  the log and `ecoser_run.json` of the run). The tables of ecoser itself still need them.
- Tables of the Excel of Spain: in cp1252 and with decimal commas (with `;` as separator), with a warning. Every code of
  the land cover must have its row `lucode`: *Check* and the run check it before InVEST.

*0.2.0 (2026-12-19)*

- App: the step **Study area and period** after a project is made, with a map: drawn polygons, watersheds of
  HydroBASINS (with everything that drains into them), a protected area of WDPA, an administrative unit or
  municipality, or an uploaded file; the area is saved as a file of the project and is also the watersheds of the water models.
  Suggested CRS and pixel. Period with presets and warnings about the dates of the data. The regions are downloaded
  with `monitoreo` (a version with the watersheds of HydroBASINS, monitoreo-obsnev/monitoreo#315).
- Recipes: the key `area_source`, where the area file came from, to repeat it.
- The area is by default the watersheds of Annual Water Yield or Seasonal Water Yield only when it is watersheds of HydroBASINS (water results are only meaningful over whole catchments); warnings for overlapping polygons and for files with several layers; drawn polygons are kept in `files/study_area_drawn.geojson`; suggested CRS REGCAN95 in the Canary Islands and LAEA Europe (EPSG:3035) for areas of Europe wider than 6°.

*0.1.0 (2026-12-19)*

- First version: Carbon, Annual Water Yield, Seasonal Water Yield and Crop Production, with data that `monitoreo`
  (v0.3.119) downloads and local files; example recipes of Annual and Seasonal Water Yield in Andalucía.
- Seasonal Water Yield with curve numbers of the Instrucción 5.2-IC (table 2.3) crossed with CORINE Land Cover,
  rasters of CN or P0, and monthly alpha from the precipitation.
- FAO-56 Kc: crops by CORINE class and the cover method by pixel from the NDVI and the height.
- Desktop app with installers for Windows, macOS and Linux, and updates from the releases of ecoser.

**How to cite.** Javier Martínez-López and Domingo Alcaraz-Segura (Universidad de Granada). GitHub cites it from
*Cite this repository* (`CITATION.cff`); Zenodo archives each release with a DOI of its own (`.zenodo.json`). Cite the DOI
of all the versions, [10.5281/zenodo.25419691](https://doi.org/10.5281/zenodo.25419691), or that of the version you used.

GPL-3.0-or-later. InVEST is a registered trademark of Stanford University; ecoser is not affiliated with nor endorsed
by the Natural Capital Alliance or Stanford University.
