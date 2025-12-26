# SuPy/SUEWS Urban Climate Simulation Toolkit

This repository provides a workflow for preparing forcing data, initializing city states, and running the SuPy/SUEWS urban climate model. It is designed for flexibility, supporting multiple cities and multiple forcing datasets per city.

---

## **Contents**

- `supy_forcing_helpers.py` : GRIB handling, derived meteorological variables, 5-minute forcing builder, and SuPy-ready CSV creation.
- `state_init_helper.py` : City initialization helpers, default parameters, validation, and conversion to SuPy-ready state DataFrames.
- `run_supy.py` : Main runner to execute SuPy/SUEWS simulations using initialized cities and forcing CSVs.
- `supy_tutorial_tutorial.py` : Tutorial script, explains all functions, inputs and defaults.

---

Install dependencies:
pip install numpy pandas xarray cfgrib supy

---