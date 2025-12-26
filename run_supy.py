# run_supy.py
from supy_forcing_helpers import load_forcing_csv
from state_init_helper import load_init_states
import supy as sp
import os, glob

def run_supy(init_path: str,
             forcing_path: str,
             out_path: str,
             popday: float = 0,
             popnight: float = 0):
    """
    Run SuPy/SUEWS simulations for all cities and forcing files in a directory.

    Parameters
    ----------
    init_path : str
        Path to the pickled city initialization dictionary produced by
        `state_init_helper`. Must contain one entry per city.
    forcing_path : str
        Directory containing SuPy-ready forcing CSV files named as:
        `supy_forcing_<city>_<identifier>.csv`.
    out_path : str
        Directory where SUEWS output CSV files will be written.
    popday : float, optional
        Daytime population density (persons m⁻²). Applied uniformly to all cities.
        Default is 0.
    popnight : float, optional
        Nighttime population density (persons m⁻²). Applied uniformly to all cities.
        Default is 0.

    Notes
    -----
    - Forcing files are grouped by city name inferred from the filename.
    - All forcing files for a city are processed sequentially.
    - Existing output files are skipped (safe to rerun).
    - Only SUEWS output for the first grid is saved.

    Outputs
    -------
    Writes one CSV per forcing file:
        `output_<city>_<index>.csv`

    Raises
    ------
    KeyError
        If a forcing file references a city not present in the initialization data.
    RuntimeError
        If SuPy fails during model execution.
    """

    #load the initial conditions
    cities_states = load_init_states(init_path, popday, popnight)

    os.makedirs(out_path, exist_ok=True)

    #initializing forcing files
    files = glob.glob(os.path.join(forcing_path, "*.csv"))

    #supy_forcing_{name}_{grib_stem}.csv
    forcing_inputs = {}
    for file in files:
        city = os.path.basename(file).split("_")[2]
        forcing_inputs.setdefault(city, []).append(file)

    for city, city_files in forcing_inputs.items():
        df_state_amf = cities_states[city]

        for idx, forcing_file in enumerate(sorted(city_files), 1):
            output_name = os.path.join(out_path, f"output_{city}_{idx}.csv")

            if os.path.exists(output_name):
                print(f"Skipping {os.path.basename(output_name)}, already exists.")
                continue

            print(f"\nProcessing {city}, forcing file: {forcing_file}")

            try:
                df_forcing_amf = load_forcing_csv(forcing_file)

                # Run SuPy
                df_output, df_final_state = sp.run_supy(df_forcing_amf, df_state_amf)

                # Extract SUEWS output (first grid)
                
                grid = df_state_amf.index[0]
                df_output_suews = df_output.loc[grid, 'SUEWS']

                # Save CSV
                df_output_suews.to_csv(output_name)
                print(f"Successfully saved {os.path.basename(output_name)}")

            except Exception as e:
                print(f"{city} run failed with exception: {e}")