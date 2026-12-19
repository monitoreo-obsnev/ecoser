# ecoser

<p align="center"><img src="docs/logo/logo-1400.png" alt="ecoser" width="420"></p>

*Servicios ecosistémicos con los modelos InVEST® de la Natural Capital Alliance, alimentados por MonitorEO*
· *[English below](#english)*

**Estado: esqueleto (0.0.1).** Todavía no hay tablas de parámetros validadas ni app de escritorio: ver
[Plan](#plan). Documentación (en inglés): la [wiki](https://github.com/monitoreo-obsnev/ecoser/wiki).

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
  análisis de incertidumbre (`src/ecoser/tablas/`). No hay valores por defecto sin fuente.
- **Modelos**: Annual Water Yield, Seasonal Water Yield (mensual: escorrentía rápida y flujo base), Carbon y Crop
  Production (percentil). Piloto: Andalucía.

```bash
micromamba env create -f environment.yml && micromamba activate ecoser
pip install -e .                            
ecoser check recipes/andalucia_awy.yaml     # receta y tablas, sin Earth Engine
ecoser plan recipes/andalucia_awy.yaml      # la receta de monitoreo que descargaría las entradas
ecoser run recipes/andalucia_awy.yaml salida/
ecoser run --no-update recipes/andalucia_swy.yaml salida_swy/   # sin instalar otra versión de monitoreo
```

Earth Engine calcula con el proyecto de la receta (`project:`) o de `EE_PROJECT`. Sin ninguno de los dos, calcula con la
cuenta compartida de MonitorEO, como sus demás herramientas (ecoser es una de ellas desde la versión de `monitoreo` que
la añade a `monitoreo.services.APPS`), con sus
[condiciones de uso](https://github.com/monitoreo-obsnev/monitoreo/wiki/Conceptos#condiciones-de-uso-de-la-cuenta-compartida)
y su cuota de research EECUs por usuario.

## Plan

Ver la propuesta de implementación del proyecto. Fases: F0, exportación categórica de capas externas en `monitoreo`
(hecha: `categorical: true`, desde monitoreo v0.3.114); F1, este esqueleto; F2, Carbon;
F3, Annual Water Yield con validación en cuencas aforadas de Andalucía (ROEA); F4, Crop Production;
F5, app de escritorio como [borreguil-detector](https://github.com/monitoreo-obsnev/borreguil-detector).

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
Parameter tables carry a source (DOI) and scope on every row. Status: skeleton (0.0.1). Documentation (in English):
the [wiki](https://github.com/monitoreo-obsnev/ecoser/wiki).

Earth Engine computes with the project of the recipe (`project:`) or `EE_PROJECT`. Without either, it computes with
the shared account of MonitorEO, like its other tools (ecoser is one of them from the version of `monitoreo` that adds
it to `monitoreo.services.APPS`), under its
[terms of use](https://github.com/monitoreo-obsnev/monitoreo/wiki/Concepts#terms-of-use-of-the-shared-account) and
its quota of research EECUs per user.

GPL-3.0-or-later. InVEST is a registered trademark of Stanford University; ecoser is not affiliated with nor endorsed
by the Natural Capital Alliance or Stanford University.
