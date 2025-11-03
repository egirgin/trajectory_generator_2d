"""
Configuration File for the Indoor Ground Truth Pipeline
"""

import numpy as np

# --- 1. correct_plan.py ---
# Path to the original, possibly tilted, photo of the floor plan.
SOURCE_IMAGE_PATH = 'indoor_plan.jpeg'

# File path to save the corrected, top-down image to.
CORRECTED_IMAGE_PATH = 'corrected_plan.jpg'


# --- 2. calculate_scale.py ---
# Window name for the scale calculator GUI.
WINDOW_NAME_SCALE = 'Step 2: Calculate Scale'


# --- 3. draw_gt.py ---
# !! IMPORTANT !!
# This scale is used to convert pixel drawings to meters.
# You MUST update this value after running 'calculate_scale.py'.
SCALE_METERS_PER_PIXEL = 0.1005  # e.g., 0.1005 meters/pixel

# Directory to save the raw waypoint .txt files and .png images.
WAYPOINT_OUTPUT_DIR = 'waypoints'
# Base name for the output files (e.g., 'waypoints_0.txt', 'waypoints_1.txt').
WAYPOINT_BASENAME = 'waypoints'

# --- GUI settings for draw_gt.py ---
WINDOW_NAME_DRAW = 'Step 3: Draw Waypoints (s=Save, r=Remove, c=Clear, q=Quit)'
DRAG_RADIUS_PX = 10      # Click within 10 pixels to drag a point.
POINT_COLOR_BGR = (0, 0, 255)  # Red
DRAG_COLOR_BGR = (0, 255, 255) # Yellow
PATH_COLOR_BGR = (0, 255, 0)   # Green


# --- 4. generate_gt.py ---
# !! IMPORTANT !!
# Define the start/end times and frequency for each path you created.
#
# Format:
# "filename.txt": ("DisplayName", (start_sec, start_nsec, end_sec, end_nsec, freq_hz))
#
# - "filename.txt": The exact file saved by 'draw_gt.py' (e.g., "waypoints_0.txt").
# - "DisplayName": The human-readable name you want for plots and CSVs
#                  (e.g., "Main-Hallway").
# - (start_sec, ...): Tuple with start/end times in ROS format and frequency in Hz.
#
desired_hz = 20
PATH_CONFIGS = {
    "waypoints_0.txt": ("east2Main", (1758140457, 709763050, 1758140569, 550715208, desired_hz)),
    "waypoints_1.txt": ("main2side", (1758140629, 41331053, 1758140707, 342673063, desired_hz)),
    "waypoints_2.txt": ("rightTurnLong", (1758140767, 95790625, 1758140844, 396174908, desired_hz)),
    "waypoints_3.txt": ("east2east", (1758140878, 94395638, 1758141000, 183909655, desired_hz)),
    "waypoints_4.txt": ("leftTurn", (1758141044, 949566126, 1758141119, 870227814, desired_hz)),
    # Add more paths here as you create them
    # "waypoints_5.txt": ("NewPathName", (START_SEC, START_NSEC, END_SEC, END_NSEC, desired_hz)),
}

# --- Output directories for generate_gt.py ---
CSV_OUTPUT_DIR = 'path_csvs_indoor'
PLOT_OUTPUT_DIR = 'path_plots_indoor'
COMBINED_PLOT_FILE = "indoor_dataset_global.png"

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

