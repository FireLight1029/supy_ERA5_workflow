# supy_forcing_helpers.py
# -----------------------------
# GRIB HANDLING AND DERIVED VARIABLES (with logging)
# -----------------------------

import xarray as xr
import cfgrib
import numpy as np
import pandas as pd
import supy as sp
from pathlib import Path
import logging
import time

# -----------------------------
# Logging setup
# -----------------------------
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)-7s | %(message)s",
    datefmt="%H:%M:%S"
)
log = logging.getLogger(__name__)

# -----------------------------
# Preset and variable mappings
# -----------------------------
preset_vars = ["ssrd", "strd", "tp", "t2m", "sp", "u10", "v10", "d2m", "sf", "tcc", "fdir"]

var_map = {
    "Tair": "Tair",
    "pres": "pres",
    "U": "U",
    "RH": "RH",
    "kdown": "kdown",
    "rain": "rain",
    "snow": "snow",
    "ldown": "ldown",
    "fcld": "fcld",
    "kdiff": "kdiff",
    "kdir": "kdir",
    "wdir": "wdir"
}

ESSENTIAL_INST = ["t2m", "sp", "u10", "v10", "d2m"]
ESSENTIAL_ACC  = ["ssrd", "tp"]
OPTIONAL_ACC   = ["sf", "strd", "fdir", "tcc"]

ESSENTIAL_OUTPUT = ["Tair", "pres", "U", "RH", "wdir", "kdown", "rain"]
OPTIONAL_OUTPUT  = ["ldown", "kdir", "kdiff", "snow"]

# -----------------------------
# GRIB unpacking
# -----------------------------
def grib_unpackager(grib_path):
    """
    Load GRIB files and separate instantaneous and accumulated variables.

    Parameters
    ----------
    grib_path : str
        Path to the GRIB file to read.

    Returns
    -------
    ds_inst : xarray.Dataset
        Dataset containing instantaneous variables (no 'step' dimension).
    ds_acc : xarray.Dataset
        Dataset containing accumulated variables (with 'step' dimension).
    
    Notes
    -----
    The function opens the GRIB file(s) using cfgrib, merges all datasets of the
    same type, and separates them based on whether they have a 'step' dimension.
    """
    log.info(f"Opening GRIB: {grib_path}")
    t0 = time.time()
    datasets = cfgrib.open_datasets(grib_path, backend_kwargs={"indexpath": ""})

    inst_ds, acc_ds = [], []
    for ds in datasets:
        (acc_ds if "step" in ds.dims else inst_ds).append(ds)

    ds_inst = xr.merge(inst_ds)
    ds_acc = xr.merge(acc_ds)
    log.info(
        f"Loaded GRIB | inst vars={len(ds_inst.data_vars)} "
        f"| acc vars={len(ds_acc.data_vars)} | time={time.time()-t0:.1f}s"
    )
    return ds_inst, ds_acc

# -----------------------------
# Location selection
# -----------------------------
def location_select(ds, cities):
    """
    Select data for specific city coordinates.

    Parameters
    ----------
    ds : xarray.Dataset
        Dataset containing latitude and longitude dimensions.
    cities : dict
        Dictionary of city names to coordinates, e.g., {"Pune": (18.5, 73.8)}.

    Returns
    -------
    city_ds : dict
        Dictionary mapping city names to xarray.Dataset slices at nearest coordinates.
    
    Notes
    -----
    Useful for extracting point-level time series from gridded GRIB data.
    """
    city_ds = {}
    for name, (lat, lon) in cities.items():
        city_ds[name] = ds.sel(latitude=lat, longitude=lon, method="nearest")
    return city_ds

# -----------------------------
# Available variables
# -----------------------------
def available_vars(ds):
    """
    Determine which of the preset variables are present in a dataset.

    Parameters
    ----------
    ds : xarray.Dataset
        Dataset to check for presence of preset variables.

    Returns
    -------
    list
        List of variable names from preset_vars that exist in the dataset.
    """
    return [x for x in preset_vars if x in ds.data_vars]

# -----------------------------
# Flatten accumulated variables
# -----------------------------
def flatten_steps(acc_ds, required_vars=ESSENTIAL_ACC, optional_vars=OPTIONAL_ACC):
    """
    Convert accumulated GRIB variables with 'step' dimension into a continuous time series.

    Parameters
    ----------
    acc_ds : xarray.Dataset
        Dataset containing accumulated variables with dimensions 'time' and 'step'.
    required_vars : list of str
        Variables that must be present in acc_ds.
    optional_vars : list of str
        Variables that may be present. If missing, they are skipped entirely.

    Returns
    -------
    dict
        Dictionary of flattened xarray.DataArray objects keyed by variable name. 
        Only variables present in acc_ds are returned.
    
    Raises
    ------
    ValueError
        If any required variable is missing from acc_ds.

    Notes
    -----
    - Converts accumulated radiation (ssrd, strd, fdir) to rate (W/m²).
    - Converts precipitation and snowfall (tp, sf) from meters to millimeters.
    """
    log.info(f"Flattening accumulated variables: {required_vars + optional_vars}")
    acc_vars = list(acc_ds.data_vars)
    missing_essentials = [v for v in required_vars if v not in acc_vars]
    if missing_essentials:
        raise ValueError(f"Missing essential accumulated variables: {missing_essentials}")

    flattened_ds = {}
    for var in required_vars + optional_vars:
        if var not in acc_vars:
            continue

        da = acc_ds[var]
        parts = []
        for hr in np.unique(da.time.dt.hour.values):
            sub = da.sel(time=da.time.dt.hour == hr)
            values = sub.values.copy()
            if var in ["ssrd", "strd", "fdir"]:
                step_sec = sub.step.astype("timedelta64[s]").astype(float).values
                values = values / step_sec
            elif var in ["tp", "sf"]:
                values = values * 1000

            times_2d = sub.time.values[:, None] + sub.step.values[None, :]
            part_da = xr.DataArray(values.ravel(), coords={"time": times_2d.ravel()}, dims=["time"])
            parts.append(part_da)

        flattened_ds[var] = xr.concat(parts, dim="time").sortby("time")
    return flattened_ds

# -----------------------------
# Derived meteorological variables
# -----------------------------
def derived_vars(inst_ds, acc_ds) -> xr.Dataset:
    """
    Compute meteorological variables from instantaneous and accumulated datasets.

    Parameters
    ----------
    inst_ds : xarray.Dataset
        Dataset of instantaneous variables (t2m, sp, u10, v10, d2m) indexed by time.
    acc_ds : xarray.Dataset
        Dataset of accumulated variables (ssrd, tp) with steps, plus optional variables.

    Returns
    -------
    final_ds : xarray.Dataset
        Dataset with derived variables:
        - Tair : Air temperature [°C]
        - pres : Surface pressure [hPa]
        - U    : Wind speed [m/s]
        - RH   : Relative humidity [%]
        - wdir : Wind direction [°]
        - kdiff: Diffuse radiation [W/m²] (if fdir exists)
        - kdown: Downward shortwave radiation [W/m²]
        - ldown: Downward longwave radiation [W/m²] (if strd exists)
        - kdir : Direct radiation [W/m²] (if fdir exists)
        - rain : Rainfall [mm]
        - snow : Snowfall [mm] (if sf exists)
    
    Notes
    -----
    - Only variables present in the input datasets are included in final_ds.
    - Essential variables must exist; missing optional variables are simply skipped.
    """
    log.info("Computing derived meteorological variables")
    missing_inst = [v for v in ESSENTIAL_INST if v not in inst_ds.data_vars]
    if missing_inst:
        raise ValueError(f"Missing essential instantaneous variables: {missing_inst}")

    flatten_ds = flatten_steps(acc_ds)
    target_time = flatten_ds["ssrd"].time
    inst_ds = inst_ds.sel(time=target_time, method="nearest")

    Tair = inst_ds.t2m - 273.15
    pres = inst_ds.sp / 100.0
    U = np.sqrt(inst_ds.u10**2 + inst_ds.v10**2)
    wdir = (np.degrees(np.arctan2(-inst_ds.u10, -inst_ds.v10)) + 360) % 360
    Td = inst_ds.d2m - 273.15
    es = 6.112 * np.exp((17.67 * Tair) / (Tair + 243.5))
    e  = 6.112 * np.exp((17.67 * Td) / (Td + 243.5))
    RH = (100.0 * e / es).clip(0, 100)

    data_vars = {
        "Tair": Tair.values,
        "pres": pres.values,
        "U": U.values,
        "RH": RH.values,
        "wdir": wdir.values,
        "kdown": flatten_ds["ssrd"].values,
        "rain": flatten_ds["tp"].values
    }

    if "fdir" in flatten_ds:
        data_vars["kdir"] = flatten_ds["fdir"].values
        data_vars["kdiff"] = (flatten_ds["ssrd"] - flatten_ds["fdir"]).values
    if "strd" in flatten_ds:
        data_vars["ldown"] = flatten_ds["strd"].values
    if "sf" in flatten_ds:
        data_vars["snow"] = flatten_ds["sf"].values

    return xr.Dataset({k: (["time"], v) for k, v in data_vars.items()}, coords={"time": target_time.values})

# -----------------------------
# 5-minute forcing builder
# -----------------------------
def build_5min_forcing(final_ds: xr.Dataset) -> pd.DataFrame:
    """
    Convert an xarray.Dataset of hourly (or irregular) meteorological variables
    into a 5-minute resolution Pandas DataFrame. Handles all variables present
    in final_ds automatically and preserves only the available ones.

    Rules for variable treatment:
        - Rainfall and snowfall ('rain', 'snow') → forward fill and scale to 5-min
        - Radiation variables ('kdown', 'ldown', 'kdir', 'kdiff') → time interpolation, clipped at 0
        - All other variables → forward fill

    Parameters
    ----------
    final_ds : xarray.Dataset
        Dataset of meteorological variables indexed by 'time'. 
        Must contain at least the essential variables:
            'Tair', 'pres', 'U', 'RH', 'wdir', 'kdown', 'rain'
        Optional variables: 'ldown', 'kdir', 'kdiff', 'snow'

    Returns
    -------
    pd.DataFrame
        5-minute resolution DataFrame with datetime index and all variables from final_ds.

    Raises
    ------
    ValueError
        If any essential variable is missing from final_ds.
    AssertionError
        If NaNs remain after filling/interpolation.
    """
    log.info("Building 5-minute forcing time series")
    df_hourly = final_ds.to_dataframe().reset_index().set_index("time")
    missing_essentials = [v for v in ESSENTIAL_OUTPUT if v not in df_hourly.columns]
    if missing_essentials:
        raise ValueError(f"Missing essential variables in final_ds: {missing_essentials}")

    valid_idx = df_hourly[ESSENTIAL_OUTPUT].dropna().index
    if valid_idx.empty:
        raise ValueError("No valid data in essential variables; all NaNs.")
    df_hourly = df_hourly.loc[valid_idx[0]:valid_idx[-1]]

    idx_5min = pd.date_range(df_hourly.index[0], df_hourly.index[-1], freq="5min")
    df = df_hourly.reindex(idx_5min)

    for var in df.columns:
        if var in ["rain", "snow"]:
            df[var] = df[var].ffill() / 12.0
        elif var in ["kdown", "ldown", "kdir", "kdiff"]:
            df[var] = df[var].interpolate("time").clip(lower=0.0)
        else:
            df[var] = df[var].ffill()

    if df.isna().any().any():
        raise AssertionError("NaNs remain after 5-min build")
    df.index.name = "datetime"
    return df

# -----------------------------
# Create SuPy forcing CSV
# -----------------------------
def create_supy_forcing(df_5min: pd.DataFrame, out_file: str):
    """
    Convert a 5-minute Pandas DataFrame of forcing into a SuPy-ready forcing CSV.
    
    Parameters:
        df_5min (pd.DataFrame): DataFrame indexed by datetime, containing variables from final_ds.
        out_file (str): Path where the SuPy-ready CSV will be saved.

    Returns
    -------
    df_out : dataframe
        SuPy-ready 5-minute forcing DataFrame.

    Behavior:
        - Loads a sample template from SuPy.
        - Reindexes template to match df_5min's index.
        - Computes time-related variables required by SuPy: iy, id, it, imin.
        - Fills forcing variables from df_5min, skips optional ones if missing.
        - Performs SuPy sanity check using `sp.check_forcing`.
        - Adjusts index to IST (+5.5 h) before saving.
    """
    log.info(f"Saving SuPy forcing CSV: {out_file}")
    _, template = sp.load_sample_data()
    df_out = template.copy().reindex(df_5min.index)
    df_out.index = pd.DatetimeIndex(df_out.index.values, freq="5T")

    df_out["iy"] = df_out.index.year
    df_out["id"] = df_out.index.dayofyear
    df_out["it"] = df_out.index.hour
    df_out["imin"] = df_out.index.minute

    for src_var, supy_var in var_map.items():
        if src_var in df_5min.columns:
            df_out[supy_var] = df_5min[src_var].values

    sp.check_forcing(df_out)
    df_out.index = df_out.index + pd.Timedelta(hours=5.5)
    df_out.to_csv(out_file)
    log.info(f"Saved SuPy-ready forcing | shape={df_out.shape}")
    return df_out

def drop_forcing_var(df, var):
    """
    Remove an existing variable column (if present)
    and recreate it filled with NaN.
    """
    if var in df.columns:
        df = df.drop(columns=[var])
    df[var] = np.nan
    return df

# -----------------------------
# Forcing wrapper
# -----------------------------
def forcing_wrapper(grib_file: str, cities: dict, out_dir: str):
    """
    End-to-end SuPy forcing builder.

    Parameters
    ----------
    grib_file : str
        Path to ERA5 GRIB file(s).
    cities : dict
        {"CityName": (lat, lon)}
    out_dir : str
        Directory to store the final SuPy forcing CSVs.

    Returns
    -------
    supy_ds : dict
        Dictionary mapping city name → SuPy-ready 5-minute forcing DataFrame.
    """
    out_dir = Path(out_dir).expanduser().resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    grib_path = Path(grib_file).expanduser()

    # Validations
    if not grib_path.exists():
        raise FileNotFoundError(f"GRIB file not found: {grib_path}")
    if grib_path.is_dir():
        raise ValueError(f"Expected GRIB file, got directory: {grib_path}")
    if grib_path.suffix.lower() not in [".grib", ".grb", ".grib2"]:
        raise ValueError(f"Not a GRIB file: {grib_path}")
    if not isinstance(cities, dict):
        raise TypeError("cities must be a dict: {'City': (lat, lon)}")
    for k, v in cities.items():
        if not isinstance(v, (tuple, list)) or len(v) != 2:
            raise ValueError(f"City '{k}' must be (lat, lon)")

    ds_inst, ds_acc = grib_unpackager(str(grib_path))

    log.info(f"Processing cities: {list(cities.keys())} | output dir: {out_dir}")
    ds_filtered_inst = location_select(ds_inst, cities)
    ds_filtered_acc  = location_select(ds_acc, cities)

    supy_ds = {}
    grib_stem = grib_path.stem[:6]

    for i, name in enumerate(cities.keys(), 1):
        log.info(f"[{i}/{len(cities)}] Processing city: {name}")
        t_city = time.time()

        hourly_ds = derived_vars(ds_filtered_inst[name], ds_filtered_acc[name])
        log.info(f"{name}: derived hourly variables")

        df_5min = build_5min_forcing(hourly_ds)
        log.info(f"{name}: built 5-min forcing ({len(df_5min)} rows)")

        out_file = out_dir / f"supy_forcing_{name}_{grib_stem}.csv"
        supy_ds[name] = create_supy_forcing(df_5min, out_file.as_posix())

        log.info(f"{name}: DONE | elapsed={time.time()-t_city:.1f}s")

    return supy_ds

def load_forcing_csv(forcing_file):
    """
    Function which loads the forcing files ready for SUEWS runs.

    Parameters
    ----------
    forcing_file: str
        Location of the forcing file.

    Returns
    -------
    df: Dataframe
        Dataframe of the forcing file.
    """
    # Load CSV, use first column as datetime index
    df = pd.read_csv(forcing_file, index_col=0, parse_dates=True)

    # Make sure the index has a 5-minute frequency
    df.index = pd.DatetimeIndex(df.index.values, freq="5T")

    # Optional: sanity check
    sp.check_forcing(df)
    return df