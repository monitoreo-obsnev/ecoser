"""The desktop app of ecoser: a Streamlit interface (main.py) in a window of its own (launcher.py, pywebview), in the
style of borreguil-detector. Everything it does goes through the same functions as the command line: recipe.load,
cli.problems, fetch.monitoreo_recipe and run.run (in another process, job.py), so the app and the command line give
the same results. Its data (projects, uploads, runs) live in ~/ecoser (ECOSER_DATA_DIR)."""
