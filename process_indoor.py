"""
Indoor Ground Truth Pipeline: Step 4 - Process Waypoints

This script reads the raw waypoint .txt files created by 'draw_gt.py',
interpolates them based on user-defined start/end times and frequencies,
and saves the processed data into timestamped CSV files.

Workflow:
1. Ensure 'draw_gt.py' has been run and waypoint files exist in the
   'waypoints' directory.
2. Edit 'config_indoor.py' and fill in the `PATH_CONFIGS` dictionary
   with the desired start time, end time, and frequency for each
   waypoint file.
3. Run this script.
4. The script will:
   - Read all 'waypoints_*.txt' files.
   - Look up each file in `PATH_CONFIGS`.
   - Interpolate the pixel path based on distance.
   - Generate timestamps for each interpolated point.
   - Convert pixel coordinates to global and local meter coordinates.
   - Calculate the heading (relative to +X axis).
   - Save the final data to a .csv file in the directory specified
     in `config_indoor.CSV_OUTPUT_DIR`.
   - Generate plots of all paths together and each path separately.
"""

import numpy as np
import matplotlib.pyplot as plt
from scipy.interpolate import interp1d
import os
import pandas as pd
from datetime import datetime, timezone
import glob
import re
import sys

try:
    import config_indoor
except ImportError:
    print("Error: Configuration file 'config_indoor.py' not found.")
    print("Please create it before running this script.")
    sys.exit(1)

# --- Helper Functions ---

def parse_waypoint_file(filepath):
    """
    Parses a 'waypoints_X.txt' file created by 'draw_gt.py'.

    Args:
        filepath (str): The path to the waypoint file.

    Returns:
        dict: A dictionary containing 'filename', 'origin_pixel',
              and 'pixel_points', or None if parsing fails.
    """
    try:
        with open(filepath, 'r') as f:
            lines = f.readlines()
    except FileNotFoundError:
        print(f"Error: File not found {filepath}")
        return None
    except IOError as e:
        print(f"Error reading {filepath}: {e}")
        return None

    origin_pixel = None
    data_points = []
    # Regex to find the line: # Origin (P0) pixel coordinate (x,y): 123,456
    origin_regex = re.compile(r"# Origin \(P0\) pixel coordinate \(x,y\): (\d+),(\d+)")

    for line in lines:
        line = line.strip()
        if not line:
            continue
        match = origin_regex.search(line)
        if match:
            origin_pixel = (int(match.group(1)), int(match.group(2)))
            continue
        if line.startswith('#'):
            continue
        try:
            # Format: pix_x,pix_y,meter_x,meter_y
            parts = [float(p) for p in line.split(',')]
            if len(parts) == 4:
                data_points.append(parts)
        except ValueError:
            pass # Skip malformed lines

    if not data_points:
        print(f"Error: No data points found in {filepath}")
        return None
    if origin_pixel is None:
        print(f"Error: Could not find origin pixel coordinate in {filepath}")
        return None

    data_array = np.array(data_points)
    parsed_data = {
        'filename': os.path.basename(filepath),
        'origin_pixel': origin_pixel,
        'pixel_points': data_array[:, 0:2], # Get only pix_x, pix_y
    }
    return parsed_data

def pixel_distance(p1, p2):
    """Calculate the Euclidean distance between two pixel coordinates."""
    return np.sqrt((p1[0] - p2[0])**2 + (p1[1] - p2[1])**2)

def interpolate_path_pixels(original_pixel_points, start_time, end_time, frequency_hz):
    """
    Interpolates a (pix_x, pix_y) path to match a new timestamp sequence.
    """
    distances = [0]
    for i in range(1, len(original_pixel_points)):
        p1 = original_pixel_points[i-1]
        p2 = original_pixel_points[i]
        dist = pixel_distance(p1, p2)
        distances.append(dist)
    
    cumulative_dist = np.cumsum(distances)
    total_dist = cumulative_dist[-1]
    
    if end_time < start_time:
        print(f"  ! Warning: End time {end_time}s is before start time {start_time}s. Skipping.")
        return np.array([]), np.array([])
    
    num_new_points = int(np.floor((end_time - start_time) * frequency_hz)) + 1
    new_timestamps = np.linspace(start_time, end_time, num_new_points)

    # Handle edge case: path has 0 length or 1 point
    if total_dist == 0 or len(original_pixel_points) < 2:
         interpolated_points = np.tile(original_pixel_points[0], (num_new_points, 1))
         return new_timestamps, interpolated_points

    # Normalize original path to a [0, 1] progress scale
    original_progress = cumulative_dist / total_dist
    original_px = original_pixel_points[:, 0]
    original_py = original_pixel_points[:, 1]
    
    # Ensure progress values are strictly increasing for interp1d
    if not np.all(np.diff(original_progress) > 0):
        unique_indices = np.unique(original_progress, return_index=True)[1]
        original_progress = original_progress[unique_indices]
        original_px = original_px[unique_indices]
        original_py = original_py[unique_indices]
        if len(original_progress) < 2:
             interpolated_points = np.tile(original_pixel_points[0], (num_new_points, 1))
             return new_timestamps, interpolated_points

    # Create interpolation functions
    f_px = interp1d(original_progress, original_px, kind='linear')
    f_py = interp1d(original_progress, original_py, kind='linear')
    
    # Generate new [0, 1] progress scale for new timestamps
    new_progress = np.linspace(0, 1, num_new_points)
    
    # Generate interpolated (lon, lat) points
    interpolated_px = f_px(new_progress)
    interpolated_py = f_py(new_progress)
    interpolated_points = np.vstack((interpolated_px, interpolated_py)).T
    
    return new_timestamps, interpolated_points

def convert_pixels_to_global_meters(pixel_points_dict, global_origin_pixel, scale):
    """
    Converts a dictionary of (pixel_x, pixel_y) paths to a common
    global (meter_x, meter_y) coordinate system.
    
    Global Coordinate System:
    - Origin: The P0 (start point) of 'waypoints_0.txt'.
    - +X: To the right (same as pixel +X).
    - +Y: Upwards (opposite of pixel +Y).
    """
    gox, goy = global_origin_pixel
    clms_paths_dict = {}
    
    for name, points in pixel_points_dict.items():
        px = points[:, 0]
        py = points[:, 1]
        
        delta_x_pix = px - gox
        delta_y_pix = py - goy
        
        meter_x = delta_x_pix * scale
        meter_y = -delta_y_pix * scale # Invert Y axis
        
        clms_paths_dict[name] = np.vstack((meter_x, meter_y)).T
        
    return clms_paths_dict

def normalize_path(xy_points):
    """
    Translates and rotates a path so it starts at (0,0)
    and its initial heading is along the +X axis.
    """
    start_point = xy_points[0, :]
    translated_points = xy_points - start_point
    
    # Find the first segment to determine heading
    heading_angle = 0.0
    for p in translated_points[1:]:
        if not np.allclose(p, [0, 0]):
            heading_angle = np.arctan2(p[1], p[0]) # Angle from +X
            break
            
    rotation_angle = -heading_angle
    c = np.cos(rotation_angle)
    s = np.sin(rotation_angle)
    
    rotation_matrix = np.array([
        [c, -s],
        [s, c]
    ])
    
    # Apply rotation
    normalized_points = translated_points @ rotation_matrix.T
    
    return normalized_points

def make_safe_filename(name):
    """Replaces spaces and slashes with underscores for safe filenames."""
    return name.replace(' ', '_').replace('/', '_').replace('\\', '_')

# --- Main Execution ---

def main():
    """
    Main function to parse, interpolate, convert, and plot indoor waypoint paths.
    """
    
    # Load settings from config file
    scale = config_indoor.SCALE_METERS_PER_PIXEL
    path_configs = config_indoor.PATH_CONFIGS
    waypoint_dir = config_indoor.WAYPOINT_OUTPUT_DIR
    csv_dir = config_indoor.CSV_OUTPUT_DIR
    plot_dir = config_indoor.PLOT_OUTPUT_DIR
    combined_plot_file = config_indoor.COMBINED_PLOT_FILE
    
    print("--- 4. Process Indoor Waypoints ---")
    
    # Set plot styling
    plt.rcParams.update(config_indoor.MATPLOTLIB_STYLE)
    
    # --- 1. Find and Parse all waypoint files ---
    search_pattern = os.path.join(waypoint_dir, f"{config_indoor.WAYPOINT_BASENAME}_*.txt")
    waypoint_files = sorted(glob.glob(search_pattern))
    if not waypoint_files:
        print(f"Error: No files found matching '{search_pattern}'.")
        print(f"Please run 'draw_gt.py' to create waypoint files in '{waypoint_dir}'.")
        return

    all_parsed_paths = []
    print(f"Found {len(waypoint_files)} waypoint files. Parsing...")
    for f in waypoint_files:
        parsed_data = parse_waypoint_file(f)
        if parsed_data:
            all_parsed_paths.append(parsed_data)
            print(f"  - Successfully parsed {f}")

    if not all_parsed_paths:
        print("No valid waypoint files could be parsed. Exiting.")
        return
        
    # Sort to ensure 'waypoints_0.txt' is first
    all_parsed_paths.sort(key=lambda p: p['filename'])
    global_origin_pixel = all_parsed_paths[0]['origin_pixel']
    print(f"\nUsing global map origin (Pixel X, Y) from {all_parsed_paths[0]['filename']}: {global_origin_pixel}")


    # --- 2. Interpolate all paths ---
    interpolated_paths_pixels = {}
    all_timestamps = {}
    
    print("\nInterpolating paths based on 'config_indoor.PATH_CONFIGS'...")
    for path_data in all_parsed_paths:
        filename = path_data['filename'] 
        
        if filename not in path_configs:
            print(f"  ! Warning: No config found for path '{filename}'. Skipping.")
            continue
        
        try:
            config_tuple = path_configs[filename]
            display_name = config_tuple[0]
            time_config = config_tuple[1]
            start_sec, start_nsec, end_sec, end_nsec, freq = time_config
            start_t = start_sec + start_nsec * 1e-9
            end_t = end_sec + end_nsec * 1e-9
        except (ValueError, TypeError, IndexError):
            print(f"  ! Error: Config for '{filename}' is in the wrong format.")
            continue
            
        print(f"  - Path '{filename}' -> '{display_name}':")
        
        timestamps, interp_points = interpolate_path_pixels(
            path_data['pixel_points'], start_t, end_t, freq
        )
        
        if timestamps.size == 0 or interp_points.size == 0:
            print(f"    ! Interpolation failed or produced 0 points.")
            continue
        
        if display_name in interpolated_paths_pixels:
             print(f"  ! Warning: Duplicate display name '{display_name}'. Overwriting.")
        interpolated_paths_pixels[display_name] = interp_points
        all_timestamps[display_name] = timestamps
        
        print(f"    Interpolated to {len(interp_points)} points "
              f"({start_t:.3f}s to {end_t:.3f}s @ {freq}Hz)")

    # --- 3. Convert all interpolated paths to Global X, Y Meters ---
    if not interpolated_paths_pixels:
        print("\nNo paths were interpolated. Exiting.")
        return
        
    global_xy_paths = convert_pixels_to_global_meters(
        interpolated_paths_pixels, 
        global_origin_pixel, 
        scale
    )

    # --- 4. Save all sequences to CSV files ---
    print("\nSaving sequences to CSV files...")
    
    if not os.path.exists(csv_dir):
        os.makedirs(csv_dir)
        print(f"  - Created directory '{csv_dir}' for output CSVs.")

    csv_columns = [
        'iso_timestamp', 'ros_sec', 'ros_nanosec', 'heading', 
        'global_meter_x', 'global_meter_y',
        'local_x', 'local_y', 'local_z',
        'pixel_x', 'pixel_y'
    ]

    for name in global_xy_paths.keys():
        timestamps = all_timestamps[name]
        pixel_points = interpolated_paths_pixels[name]
        global_xy_points = global_xy_paths[name]
        
        # Timestamps
        iso_stamps = [datetime.fromtimestamp(t, tz=timezone.utc).isoformat() 
                      for t in timestamps]
        ros_sec = np.floor(timestamps).astype(np.int64)
        ros_nanosec = ((timestamps - ros_sec) * 1e9).astype(np.int64)
        
        # Coordinates
        global_x = global_xy_points[:, 0]
        global_y = global_xy_points[:, 1]
        pixel_x = pixel_points[:, 0]
        pixel_y = pixel_points[:, 1]

        # Local X, Y (Translation only)
        start_point_m = global_xy_points[0, :]
        local_xy_points = global_xy_points - start_point_m
        local_x = local_xy_points[:, 0]
        local_y = local_xy_points[:, 1]
        local_z = np.zeros_like(timestamps)

        # Heading (relative to +X axis)
        dx = np.diff(global_x)
        dy = np.diff(global_y)
        headings_rad = np.arctan2(dy, dx) # 0 rad = +X (Right), +pi/2 rad = +Y (Up)
        
        if headings_rad.size > 0:
            headings = np.concatenate(([headings_rad[0]], headings_rad))
        else:
            headings = np.zeros_like(timestamps)

        df_data = {
            'iso_timestamp': iso_stamps, 'ros_sec': ros_sec,
            'ros_nanosec': ros_nanosec, 'heading': headings,
            'global_meter_x': global_x, 'global_meter_y': global_y,
            'local_x': local_x, 'local_y': local_y, 'local_z': local_z,
            'pixel_x': pixel_x, 'pixel_y': pixel_y
        }
        
        df = pd.DataFrame(df_data, columns=csv_columns)
        
        safe_name = make_safe_filename(name)
        file_name = os.path.join(csv_dir, f"{safe_name}.csv")
        
        df.to_csv(file_name, index=False, float_format='%.9f')
        print(f"  - Saved sequence '{name}' to {file_name}")

    # --- 5. Plot "together" graph (Global Coordinates) ---
    print(f"\nPlotting combined graph to {combined_plot_file}...")
    
    plt.figure(figsize=(10, 8))
    num_paths = len(global_xy_paths)
    colors = plt.colormaps['tab10'](np.linspace(0, 1, num_paths))
    
    for (name, xy_points), color in zip(global_xy_paths.items(), colors):
        x = xy_points[:, 0]
        y = xy_points[:, 1]
        
        diffs = np.diff(xy_points, axis=0)
        step_distances = np.hypot(diffs[:, 0], diffs[:, 1])
        total_length_m = np.sum(step_distances)
        legend_label = f"{name} ({total_length_m:.1f} m)"
        
        plt.plot(x, y, label=legend_label, color=color, alpha=0.9)
        # Mark start (green circle) and end (red 'X')
        plt.plot(x[0], y[0], 'o', color='lime', markersize=8, 
                 markeredgecolor='black', zorder=10, label=f'_start_{name}')
        plt.plot(x[-1], y[-1], 'X', color='red', markersize=10, 
                 markeredgecolor='black', zorder=10, label=f'_end_{name}')
    
    plt.title("Indoor Sequences in Global Coordinates (+X Right, +Y Up)")
    plt.xlabel("Global X (meters)")
    plt.ylabel("Global Y (meters)")
    
    # Filter out internal-use labels (like '_start_...') from the legend
    handles, labels = plt.gca().get_legend_handles_labels()
    filtered_handles = [h for h, l in zip(handles, labels) if not l.startswith('_')]
    filtered_labels = [l for l in labels if not l.startswith('_')]
    plt.legend(filtered_handles, filtered_labels)
    plt.grid(True)
    plt.axis('equal')
    plt.savefig(combined_plot_file, dpi=300, bbox_inches='tight')
    plt.close()
    print(f"  - Saved combined plot to {combined_plot_file}")

    # --- 6. Plot "separately" (Normalized) graphs ---
    print("\nPlotting normalized paths to individual files...")
    
    if not os.path.exists(plot_dir):
        os.makedirs(plot_dir)
        print(f"  - Created directory '{plot_dir}' for output images.")

    for name, xy_points in global_xy_paths.items():
        normalized_xy = normalize_path(xy_points) 
        x = normalized_xy[:, 0]
        y = normalized_xy[:, 1]

        plt.figure(figsize=(10, 8))
        plt.plot(x, y, label=name, color='blue')
        plt.plot(x[0], y[0], 'o', color='lime', markersize=10, 
                 markeredgecolor='black', label='Start (0, 0)', zorder=10)
        plt.plot(x[-1], y[-1], 'X', color='red', markersize=12, 
                 markeredgecolor='black', label='End', zorder=10)
        
        # Get plot range to draw a consistent heading arrow
        plot_range_x = np.max(x) - np.min(x)
        plot_range_y = np.max(y) - np.min(y)
        plot_range = max(1.0, plot_range_x, plot_range_y)

        plt.arrow(0, 0, plot_range * 0.1, 0, 
                  color='black', width=plot_range * 0.005, 
                  head_width=plot_range * 0.02, length_includes_head=True,
                  label='+X (Initial Heading)', zorder=5)

        plt.title(f"Normalized Path: {name}")
        plt.xlabel("Local X (meters) - Aligned to Heading")
        plt.ylabel("Local Y (meters)")
        plt.legend()
        plt.grid(True)
        plt.axis('equal')
        
        safe_name = make_safe_filename(name)
        file_name = os.path.join(plot_dir, f"{safe_name}_normalized.png")
        
        plt.savefig(file_name, dpi=300, bbox_inches='tight')
        plt.close()
        print(f"  - Saved plot for '{name}' to {file_name}")
        
    print("\nAll tasks complete.")


if __name__ == "__main__":
    missing_deps = []
    for dep in ['numpy', 'matplotlib', 'scipy', 'pandas']:
        try:
            __import__(dep)
        except ImportError:
            missing_deps.append(dep)

    if missing_deps:
        print("Error: Missing required Python libraries.")
        print(f"Please install them by running: pip install {' '.join(missing_deps)}")
        sys.exit(1)
        
    main()

