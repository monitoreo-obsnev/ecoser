# Earth Engine account

The Earth Engine inputs of a recipe are downloaded by `monitoreo`, which computes in Google Earth Engine with:

1. the project of the recipe (`project:`), or
2. the project in the environment variable `EE_PROJECT`, or
3. without either, the **shared account of MonitorEO**, as one of its tools.

The shared account has a monthly quota of research EECU-hours per user and its own
[terms of use](https://github.com/monitoreo-obsnev/monitoreo/wiki/Concepts#terms-of-use-of-the-shared-account). For
large areas or many runs, use your own project: register a Google Cloud project for Earth Engine, run
`earthengine authenticate` once, and give the project in the recipe or in `EE_PROJECT`.

A recipe whose inputs are all local files needs no Earth Engine.
