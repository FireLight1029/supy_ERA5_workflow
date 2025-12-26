# state_init_helper.py

"""
city_init_helper.py

Helper functions to create, validate, and manage city initialization data
for SuPy/SUEWS. This allows easy creation of city dictionaries without
manually managing nested structures.

Example Usage:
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

import pickle

# Albedo defaults
DEFAULT_ALBEDO_ALL   = (0.15, 0.20, 0.20, 0.20, 0.18, 0.28, 0.06)
DEFAULT_ALBEDO_GRASS = (0.15, 0.18, 0.22)  # (id, min, max)
DEFAULT_ALBEDO_EVETR = (0.20, 0.22, 0.24)
DEFAULT_ALBEDO_DECTR = (0.20, 0.20, 0.26)

# LAI defaults (id, min, max)
DEFAULT_LAI_GRASS = (1.5, 0.5, 2.0)
DEFAULT_LAI_EVETR = (3.5, 2.0, 6.0)
DEFAULT_LAI_DECTR = (2.5, 1.0, 5.0)

# Base temperature defaults
DEFAULT_BASET = (5, 5, 5)
DEFAULT_BASETE = (0, 5, 5)

# SSD / GDD defaults
DEFAULT_SSDFULL = (200, 180, 200)
DEFAULT_GDDFULL = (350, 400, 300)

# Conductance and stomatal parameters
DEFAULT_MAXCONDUCTANCE = 18.7
DEFAULT_G1 = 1
DEFAULT_G2 = 104.215
DEFAULT_G3 = 0.424
DEFAULT_G4 = 0.814
DEFAULT_G5 = 36.945
DEFAULT_G6 = 0.025

# ------------------------------
# HELPER FUNCTIONS
# ------------------------------

def add_city(cities_dict, city_name, coords, fractions,
             albedo_all=None, albedo_grass=None, albedo_evetr=None, albedo_dectr=None,
             lai_grass=None, lai_evetr=None, lai_dectr=None,
             BaseT=None, BaseTe=None, SSDFull=None, GDDFull=None,
             maxconductance=None, g1=None, g2=None, g3=None, g4=None, g5=None, g6=None):
    """
    Adds a new city to the cities dictionary in the standard SuPy format,
    including conductance and g1-g6 constants.

    Parameters
    ----------
    cities_dict : dict
        Dictionary where the city will be added.
    city_name : str
        Name of the city.
    coords : tuple
        (lat, lon, alt)
    fractions : list of float
        7 urban fractions
    albedo_all, albedo_grass, albedo_evetr, albedo_dectr : tuples
        Albedo values
    lai_grass, lai_evetr, lai_dectr : tuples
        Leaf area index
    BaseT, BaseTe : tuples
        Base temperatures
    SSDFull, GDDFull : tuples
        Full SSD and GDD values
    maxconductance : float
        Maximum conductance for vegetation
    g1…g6 : floats
        Model constants
    """
    cities_dict[city_name] = {
        "coords": coords,
        "fractions": fractions,
        "albedo": {
            "all": albedo_all or DEFAULT_ALBEDO_ALL,
            "grass": albedo_grass or DEFAULT_ALBEDO_GRASS,
            "evetr": albedo_evetr or DEFAULT_ALBEDO_EVETR,
            "dectr": albedo_dectr or DEFAULT_ALBEDO_DECTR
        },
        "lai": {
            "grass": lai_grass or DEFAULT_LAI_GRASS,
            "evetr": lai_evetr or DEFAULT_LAI_EVETR,
            "dectr": lai_dectr or DEFAULT_LAI_DECTR
        },
        "BaseT": BaseT or DEFAULT_BASET,
        "BaseTe": BaseTe or DEFAULT_BASETE,
        "SSDFull": SSDFull or DEFAULT_SSDFULL,
        "GDDFull": GDDFull or DEFAULT_GDDFULL,
        "maxconductance": maxconductance or DEFAULT_MAXCONDUCTANCE,
        "g1": g1 or DEFAULT_G1,
        "g2": g2 or DEFAULT_G2,
        "g3": g3 or DEFAULT_G3,
        "g4": g4 or DEFAULT_G4,
        "g5": g5 or DEFAULT_G5,
        "g6": g6 or DEFAULT_G6
    }


def validate_city(city_dict):
    """
    Validates that a city dictionary conforms to the required SuPy format,
    including conductance and model constants.

    Raises
    ------
    ValueError
        If any required key or subkey is missing, or if lengths of lists/tuples
        are incorrect.
    """
    required_keys = ["coords", "fractions", "albedo", "lai", "BaseT", "BaseTe",
                     "SSDFull", "GDDFull", "maxconductance", "g1", "g2", "g3", "g4", "g5", "g6"]
    for k in required_keys:
        if k not in city_dict:
            raise ValueError(f"Missing key: {k}")
    if len(city_dict["fractions"]) != 7:
        raise ValueError("fractions must have length 7")
    
    for sub in ["all", "grass", "evetr", "dectr"]:
        if sub not in city_dict["albedo"]:
            raise ValueError(f"Missing albedo subkey: {sub}")
        if sub in ["grass", "evetr", "dectr"] and len(city_dict["albedo"][sub]) != 3:
            raise ValueError(f"Albedo {sub} must have length 3")
    
    for sub in ["grass", "evetr", "dectr"]:
        if sub not in city_dict["lai"]:
            raise ValueError(f"Missing LAI subkey: {sub}")
        if len(city_dict["lai"][sub]) != 3:
            raise ValueError(f"LAI {sub} must have length 3")

    # Check that conductance and constants are numeric
    for key in ["maxconductance", "g1", "g2", "g3", "g4", "g5", "g6"]:
        if not isinstance(city_dict[key], (int, float)):
            raise ValueError(f"{key} must be a numeric value")
        

def save_cities(cities_dict, filepath):
    """
    Saves the cities dictionary to a pickle file.

    Parameters
    ----------
    cities_dict : dict
        Dictionary containing city initialization data.
    filepath : str
        Path to the output pickle file.
    """
    with open(filepath, "wb") as f:
        pickle.dump(cities_dict, f)

def load_init_states(filepath, popday = 0, popnight = 0):
    """
    Load a cities pickle file and convert it into SuPy-ready state DataFrames.

    Parameters
    ----------
    filepath : str
        Path to the pickle file containing city initialization dictionaries.
    popday == 0 :int
        Population density to model during the day, keep zero to deactivate anthropogenic heating.
    popnight == 0 :int
        Population density to model during the night, keep zero to deactivate anthropogenic heating.
        
    Returns
    -------
    dict
        Dictionary mapping city names to fully populated SuPy DataFrames.
        Each DataFrame has coordinates, fractions, albedo, LAI, BaseT, BaseTe,
        SSD/GDD, and other required variables already set.
    """
    import pickle
    import supy as sp

    # Load raw city dictionary
    with open(filepath, "rb") as f:
        cities_init = pickle.load(f)

    # Load sample state template
    df_state_init, df_forcing_template = sp.load_sample_data()

    city_init = {}

    for city, vars in cities_init.items():
        df_state_amf = df_state_init.copy()

        for var, value in vars.items():
            if var == "coords":
                df_state_amf.loc[:, 'lat'] = value[0]
                df_state_amf.loc[:, 'lng'] = value[1]
                df_state_amf.loc[:, 'alt'] = value[2]
            elif var == "fractions":
                df_state_amf.loc[:, 'sfr_surf'] = value
            elif var == "albedo":
                df_state_amf.loc[:, 'alb'] = value["all"]
                df_state_amf.albmax_grass = value["grass"][1]
                df_state_amf.albmin_grass = value["grass"][2]
                df_state_amf.loc[:, 'albgrass_id'] = value["grass"][0]

                df_state_amf.albmax_dectr = value["dectr"][1]
                df_state_amf.albmin_dectr = value["dectr"][2]
                df_state_amf.loc[:, 'albdectr_id'] = value["dectr"][0]

                df_state_amf.albmax_evetr = value["evetr"][1]
                df_state_amf.albmin_evetr = value["evetr"][2]
                df_state_amf.loc[:, 'albevetr_id'] = value["evetr"][0]
            elif var == "lai":
                evetr, dectr, grass = value["evetr"], value["dectr"], value["grass"]
                df_state_amf.loc[:, 'laimax'] = (evetr[2], dectr[2], grass[2])
                df_state_amf.loc[:, 'laimin'] = (evetr[1], dectr[1], grass[1])
                df_state_amf.loc[:, 'lai_id'] = (evetr[0], dectr[0], grass[0])
            elif var == "BaseT":
                df_state_amf.loc[:, 'baset'] = value
            elif var == "BaseTe":
                df_state_amf.loc[:, 'basete'] = value
            elif var == "SSDFull":
                df_state_amf.loc[:, 'sddfull'] = value
            elif var == "GDDFull":
                df_state_amf.loc[:, 'gddfull'] = value
            elif var == "maxconductance":
                df_state_amf.maxconductance = value
            elif var.startswith("g") and var[1:].isdigit():
                setattr(df_state_amf, var, value)

        df_state_amf.popdensdaytime = popday
        df_state_amf.popdensnighttime = popnight

        # Final check with SuPy
        df_state_amf = sp.check_state(df_state_amf)
        city_init[city] = df_state_amf

    return city_init

