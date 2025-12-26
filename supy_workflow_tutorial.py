# supy_workflow_tutorial.py

################################################################
# SuPy/SUEWS Workflow Tutorial
# -----------------------------
# This tutorial demonstrates how to:
#   1. Define city initialization data
#   2. Generate 5-minute SuPy-ready forcing from ERA5 GRIB files
#   3. Run SUEWS simulations and save outputs
#
# Notes:
#   - This file is meant for demonstration and educational purposes.
#   - Modify file paths, city names, and parameters to match your own data.
################################################################

# -----------------------------
# Step 1: Define city initialization
# -----------------------------
# Use state_init_helper.py to define cities with required parameters:
# code here...
# ----

from state_init_helper import add_city, validate_city, save_cities

cities = {}
add_city(
    cities, "Pune",
    coords=(18.5, 73.8, 560),
    fractions=[0.3,0.2,0.1,0.1,0.2,0.05,0.05]   # sum should be equal to 1, fractions of urban land types described below
)
validate_city(cities["Pune"])
save_cities(cities, "input_data/init_data.pkl")
"""
Example Usage for all valid inputs:

All variables in the city initialization (albedo, LAI, BaseT, BaseTe, SSDFull, GDDFull,
maxconductance, g1-g6) have preset default values. Only `coords` and `fractions`
must be explicitly provided. Omitting optional parameters will automatically
use the default values defined in `state_init_helper.py`.

Most importantly, the defaults values are not based in any sort of scientific study, they
are simply the values I was using for my personal runs, so unless it is absolutely nesseccary, 
do not rely on the defaults. Thankyou :)

--------------
from city_init_helper import add_city, validate_city, save_cities, load_cities

cities = {}
add_city(
    cities, "city name",
    coords=[latitude, longitude, altitude],
    fractions=[Paved, Building, Evergreen Trees, Deciduous Trees, Grass, Bare Soil, Water],
    albedo_all=[Paved, Building, Evergreen Trees, Deciduous Trees, Grass, Bare Soil, Water],
    albedo_grass=[initial, minimum, maximum],
    albedo_evetr=[initial, minimum, maximum],
    albedo_dectr=[initial, minimum, maximum],
    lai_grass=[initial, minimum, maximum],
    lai_evetr=[initial, minimum, maximum],
    lai_dectr=[initial, minimum, maximum],
    BaseT=[EveTr, DecTr, Grass],
    BaseTe=[EveTr, DecTr, Grass],
    SSDFull=[EveTr, DecTr, Grass],
    GDDFull=[EveTr, DecTr, Grass],
    maxconductance=18.7,  # example value
    g1=1,                  # example values
    g2=104.215,
    g3=0.424,
    g4=0.814,
    g5=36.945,
    g6=0.025
)
validate_city(cities["pune"])
save_cities(cities, "input_data/init_data.pkl")
"""

# -----------------------------
# Step 2: Generate forcing CSVs
# -----------------------------
# Generate Forcing CSVs
# Use supy_forcing_helpers.py to process ERA5 GRIB files and produce SuPy-ready 5-min CSVs
# code here...
# ----

from supy_forcing_helpers import forcing_wrapper

cities = {"Pune": (18.5, 73.8)}
forcing_files = forcing_wrapper(
    grib_file="era5_grib/Pune.grib",
    cities=cities,
    out_dir="input_data/forcing"
)

"""
 -----------------------------
 ERA5 Forcing Variables for SuPy/SUEWS
 -----------------------------
 Essential variables (must be present in the forcing):
   - t2m   : 2-meter air temperature [K]
   - sp    : Surface pressure [Pa]
   - u10   : 10-meter zonal wind speed [m/s]
   - v10   : 10-meter meridional wind speed [m/s]
   - d2m   : 2-meter dewpoint temperature [K]
   - ssrd  : Surface net solar radiation downwards [J/m² or W/m² after conversion]
   - tp    : Total precipitation [m, converted to mm]

 Optional variables (if available, improve model performance but can be skipped):
   - strd  : Surface net thermal radiation downwards [J/m² or W/m²]
   - sf    : Snowfall [m, converted to mm]
   - fdir  : Direct solar radiation at surface [J/m² or W/m²]
   - tcc   : Total cloud cover [%]

 Notes:
   - All accumulated radiation and precipitation variables are converted
     to rates/units compatible with SUEWS forcing.
   - If optional variables are missing, the model will still run using only
     essential variables.
"""


# -----------------------------
# Step 3: Run SUEWS
# -----------------------------
# # After completing the steps above and generating and validating initial state dataset and forcing datasets
# We run SUEWS for all forcing files
# code here...
# ----

from run_supy import run_supy

run_supy(
    init_path="input_data/init_data.pkl",
    forcing_path="input_data/forcing",
    out_path="output_data",
    popday=0,
    popnight=0
)

"""
Important Notes on run_supy:
----------------------------
- `popday` and `popnight` control anthropogenic heat via population density
  (persons m⁻²). Setting both to 0 disables anthropogenic heat flux (QF = 0).

- Population density is applied uniformly to all cities and all time steps.
  If city-specific or time-varying population is required, the state must be
  modified before calling `run_supy`.

- Forcing files are grouped by city name inferred from the filename
  (`supy_forcing_<city>_<identifier>.csv`). City names must exactly match
  those used in the initialization file.

- Each forcing file is run independently starting from the same initial state.
  There is no state carry-over between forcing files.
"""
