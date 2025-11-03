"""
Configuration File for the Outdoor Ground Truth (KML) Pipeline
"""

# --- 1. parse_kml.py ---

# Path to the KML file exported from Google Earth.
KML_FILE_PATH = "go2-campus-dataset.kml"

# !! IMPORTANT !!
# Define the start/end times and frequency for each path from your KML file.
#
# Format:
# "PathNameInKML": (start_sec, start_nsec, end_sec, end_nsec, freq_hz)
#
# - "PathNameInKML": The exact name of the path as it appears in Google Earth/KML.
#   (Use the PATH_ALIASES dictionary below if the name has spaces, e.g., "coas short")
# - (start_sec, ...): Tuple with start/end times in ROS format and frequency in Hz.
#
desired_freq = 2
PATH_CONFIGS = {
    "coasShort": (1758135567, 953543901, 1758135638, 224453688, desired_freq),
    "lehman2su": (1758133162, 383837700, 1758133294, 811224699, desired_freq),
    "curved": (1758133387, 25544167, 1758133499, 513409138, desired_freq),
    "coas2palmway": (1758133647, 283488750, 1758133726, 270304680, desired_freq),
    "palmwayStraightReverseShort": (1758133863, 522578716, 1758133935, 690067053, desired_freq),
    "palmwayStraightForward": (1758134047, 945019722, 1758134320, 51927805, desired_freq),
    "palmwayStraightReverse": (1758134555, 62698841, 1758134824, 892885447, desired_freq),
    "palmwayL": (1758134965, 290652275, 1758135095, 189872503, desired_freq),
    "back2lehman": (1758135713, 351426601, 1758135837, 914515972, desired_freq),
}

# (Optional) Use this if your KML path names are inconvenient
# (e.g., "coas short") and you want to map them to the keys
# used in PATH_CONFIGS (e.g., "coasShort").
# Format: {"Name in KML": "Name to use in Config"}
PATH_ALIASES = {
    "coas short": "coasShort"
}

# --- Output directories for parse_kml.py ---
CSV_OUTPUT_DIR = 'path_csvs_outdoor'
PLOT_OUTPUT_DIR = 'path_plots_outdoor'
COMBINED_PLOT_FILE = "outdoor_dataset.png"

# --- Plotting Style ---
MATPLOTLIB_STYLE = {
    'font.family': 'serif',
    'font.size': 10,
    'axes.labelsize': 12,
    'legend.fontsize': 10,
    'xtick.labelsize': 10,
    'ytick.labelsize': 10,
    'lines.linewidth': 1.5,
    'grid.color': '0.75',
    'grid.linestyle': '--',
    'grid.linewidth': 0.5
}

