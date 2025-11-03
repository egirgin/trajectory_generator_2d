"""
Outdoor Ground Truth Pipeline: Process KML Paths

This script reads a KML file containing paths (e.g., from Google Earth),
interpolates them based on user-defined start/end times and frequencies,
and saves the processed data into timestamped CSV files.

Workflow:
1. Create your paths in Google Earth (or similar) and export as a KML file.
   Place it in the root directory.
2. Edit 'config_outdoor.py' and:
   - Set `KML_FILE_PATH` to the name of your KML file.
   - Fill in the `PATH_CONFIGS` dictionary with the path names from
     your KML file, and their desired start/end times and frequencies.
     (Note: Path names in the KML must match the keys in `PATH_CONFIGS`).
3. Run this script.
4. The script will:
   - Read and parse the KML file.
   - Look up each path in `PATH_CONFIGS`.
   - Interpolate the (lon, lat) path based on Haversine distance.
   - Generate timestamps for each interpolated point.
   - Convert (lon, lat) to a local (x, y) meter coordinate system.
   - Calculate the heading (relative to +X axis).
   - Save the final data to a .csv file in the directory specified
     in `config_outdoor.CSV_OUTPUT_DIR`.
   - Generate plots of all paths together and each path separately.
"""

import xml.etree.ElementTree as ET
import numpy as np
import matplotlib.pyplot as plt
from scipy.interpolate import interp1d
import os
import pandas as pd
from datetime import datetime, timezone
import sys

try:
    import config_outdoor
except ImportError:
    print("Error: Configuration file 'config_outdoor.py' not found.")
    print("Please create it before running this script.")
    sys.exit(1)

# --- Helper Functions ---

def parse_kml_paths(kml_content_string, path_aliases):
    """
    Parses the KML string and extracts path names and coordinates.
    Returns a dictionary: {path_name: np.array([[lon, lat], ...])}
    
    Args:
        kml_content_string (str): The full text content of the KML file.
        path_aliases (dict): A dict to map KML names to config keys,
                             e.g., {"coas short": "coasShort"}.
    """
    paths = {}
    # Define the KML namespace
    ns = {'kml': 'http://www.opengis.net/kml/2.2'}
    
    try:
        root = ET.fromstring(kml_content_string)
        
        for placemark in root.findall('.//kml:Placemark', ns):
            name_tag = placemark.find('kml:name', ns)
            coords_tag = placemark.find('.//kml:coordinates', ns)
            
            if name_tag is not None and coords_tag is not None:
                path_name_kml = name_tag.text.strip()
                
                # Use the alias if one exists, otherwise use the KML name
                path_name = path_aliases.get(path_name_kml, path_name_kml)
                
                coords_str = coords_tag.text.strip()
                
                points = []
                for point_str in coords_str.split():
                    try:
                        parts = point_str.split(',')
                        if len(parts) >= 2:
                            lon = float(parts[0])
                            lat = float(parts[1])
                            points.append([lon, lat])
                    except (ValueError, IndexError):
                        continue
                
                if points:
                    paths[path_name] = np.array(points)
    
    except ET.ParseError as e:
        print(f"Error: Failed to parse KML. {e}")
        if hasattr(e, 'position'):
            line_number = e.position[0]
            lines = kml_content_string.splitlines()
            if 0 < line_number <= len(lines):
                print(f"Error near line {line_number}: {lines[line_number-1]}")
                
    return paths

def haversine_distance(lon1, lat1, lon2, lat2):
    """
    Calculate the great-circle distance in meters between two points
    on the Earth (specified in decimal degrees).
    """
    lon1, lat1, lon2, lat2 = map(np.radians, [lon1, lat1, lon2, lat2])

    dlon = lon2 - lon1
    dlat = lat2 - lat1
    a = np.sin(dlat/2)**2 + np.cos(lat1) * np.cos(lat2) * np.sin(dlon/2)**2
    c = 2 * np.arcsin(np.sqrt(a))
    r_earth = 6371000  # Radius of Earth in meters
    return c * r_earth

def interpolate_path(original_path_points, start_time, end_time, frequency_hz):
    """
    Interpolates a (lon, lat) path to match a new timestamp sequence.
    Returns a tuple: (timestamps, interpolated_points)
    """
    distances = [0]
    for i in range(1, len(original_path_points)):
        p1 = original_path_points[i-1]
        p2 = original_path_points[i]
        dist = haversine_distance(p1[0], p1[1], p2[0], p2[1])
        distances.append(dist)
    
    cumulative_dist = np.cumsum(distances)
    total_dist = cumulative_dist[-1]
    
    if end_time < start_time:
        print(f"  ! Warning: End time {end_time} is before start time {start_time}. Skipping.")
        return np.array([]), np.array([])
    
    num_new_points = int(np.floor((end_time - start_time) * frequency_hz)) + 1
    new_timestamps = np.linspace(start_time, end_time, num_new_points)

    if total_dist == 0 or len(original_path_points) < 2:
         interpolated_points = np.tile(original_path_points[0], (num_new_points, 1))
         return new_timestamps, interpolated_points

    original_progress = cumulative_dist / total_dist
    original_lons = original_path_points[:, 0]
    original_lats = original_path_points[:, 1]
    
    if not np.all(np.diff(original_progress) > 0):
        unique_indices = np.unique(original_progress, return_index=True)[1]
        original_progress = original_progress[unique_indices]
        original_lons = original_lons[unique_indices]
        original_lats = original_lats[unique_indices]
        if len(original_progress) < 2:
             interpolated_points = np.tile(original_path_points[0], (num_new_points, 1))
             return new_timestamps, interpolated_points

    f_lon = interp1d(original_progress, original_lons, kind='linear')
    f_lat = interp1d(original_progress, original_lats, kind='linear')
    
    new_progress = np.linspace(0, 1, num_new_points)
    
    interpolated_lons = f_lon(new_progress)
    interpolated_lats = f_lat(new_progress)
    interpolated_points = np.vstack((interpolated_lons, interpolated_lats)).T
    
    return new_timestamps, interpolated_points

def convert_to_local_xy(lon_lat_paths_dict, origin_lon, origin_lat):
    """
    Converts a dictionary of (lon, lat) paths to local (x, y) meters.
    Uses an equirectangular projection centered at the (origin_lon, origin_lat).
    
    Local Coordinate System:
    - +X: East
    - +Y: North
    """
    M_PER_DEG_LAT = 111132.954 # approx
    M_PER_DEG_LON = 111132.954 * np.cos(np.radians(origin_lat))
    
    xy_paths_dict = {}
    for name, points in lon_lat_paths_dict.items():
        lons = points[:, 0]
        lats = points[:, 1]
        
        x = (lons - origin_lon) * M_PER_DEG_LON
        y = (lats - origin_lat) * M_PER_DEG_LAT
        
        xy_paths_dict[name] = np.vstack((x, y)).T
        
    return xy_paths_dict

def normalize_path(xy_points):
    """
    Translates and rotates a path so it starts at (0,0)
    and its initial heading is along the +X axis.
    """
    start_point = xy_points[0, :]
    translated_points = xy_points - start_point
    
    heading_angle = 0.0
    for p in translated_points[1:]:
        if not np.allclose(p, [0, 0]):
            heading_angle = np.arctan2(p[1], p[0]) # atan2(y, x) -> angle from +X
            break
            
    rotation_angle = -heading_angle
    c = np.cos(rotation_angle)
    s = np.sin(rotation_angle)
    
    rotation_matrix = np.array([
        [c, -s],
        [s, c]
    ])
    
    normalized_points = translated_points @ rotation_matrix.T
    
    return normalized_points

def make_safe_filename(name):
    """Replaces spaces and slashes with underscores for safe filenames."""
    return name.replace(' ', '_').replace('/', '_').replace('\\', '_')

# --- Main Execution ---

def main():
    """
    Main function to parse, interpolate, convert, and plot KML paths.
    """
    
    # Load settings from config file
    kml_file_path = config_outdoor.KML_FILE_PATH
    path_configs = config_outdoor.PATH_CONFIGS
    path_aliases = config_outdoor.PATH_ALIASES
    csv_dir = config_outdoor.CSV_OUTPUT_DIR
    plot_dir = config_outdoor.PLOT_OUTPUT_DIR
    combined_plot_file = config_outdoor.COMBINED_PLOT_FILE
    
    print("--- Process Outdoor KML Paths ---")

    # Set plot styling
    plt.rcParams.update(config_outdoor.MATPLOTLIB_STYLE)
    
    try:
        with open(kml_file_path, 'r', encoding='utf-8') as f:
            kml_content = f.read()
        print(f"Successfully read KML file: {kml_file_path}")
    except FileNotFoundError:
        print(f"Error: KML file not found at path: {kml_file_path}")
        print("Please check 'KML_FILE_PATH' in 'config_outdoor.py'.")
        return
    except IOError as e:
        print(f"Error: Could not read KML file. {e}")
        return

    # 1. Parse the KML file content
    original_paths_lon_lat = parse_kml_paths(kml_content, path_aliases)
    if not original_paths_lon_lat:
        print("No paths were extracted from the KML. Exiting.")
        return

    print(f"Successfully parsed {len(original_paths_lon_lat)} paths:")
    for name in original_paths_lon_lat:
        print(f"  - {name} ({len(original_paths_lon_lat[name])} points)")
    
    # 2. Interpolate all paths
    interpolated_paths_lon_lat = {}
    all_timestamps = {}
    
    print("\nInterpolating paths based on 'config_outdoor.PATH_CONFIGS'...")
    for name, path_points in original_paths_lon_lat.items():
        if name not in path_configs:
            print(f"  ! Warning: No config found for path '{name}'. Skipping.")
            continue
        
        try:
            time_config = path_configs[name]
            start_sec, start_nsec, end_sec, end_nsec, freq = time_config
        except (ValueError, TypeError, IndexError):
            print(f"  ! Error: Config for '{name}' is in the wrong format.")
            continue
            
        start_t = start_sec + start_nsec * 1e-9
        end_t = end_sec + end_nsec * 1e-9
        
        print(f"  - Path '{name}':")
        
        timestamps, interp_points = interpolate_path(
            path_points, start_t, end_t, freq
        )
        
        if timestamps.size == 0 or interp_points.size == 0:
            print(f"  - '{name}': Interpolation failed or produced 0 points.")
            continue
        
        interpolated_paths_lon_lat[name] = interp_points
        all_timestamps[name] = timestamps
        
        print(f"    Interpolated to {len(interp_points)} points "
              f"({start_t:.3f}s to {end_t:.3f}s @ {freq}Hz)")

    # 3. Convert all interpolated paths to Local X, Y
    if not interpolated_paths_lon_lat:
        print("\nNo paths were interpolated (check path_configs). Exiting.")
        return
    
    # Use the mean of all points as the local map origin
    all_points = np.concatenate(list(interpolated_paths_lon_lat.values()))
    origin_lon, origin_lat = np.mean(all_points, axis=0)
    
    print(f"\nUsing map origin (Lon, Lat): ({origin_lon:.6f}, {origin_lat:.6f})")
    
    local_xy_paths = convert_to_local_xy(
        interpolated_paths_lon_lat, 
        origin_lon, 
        origin_lat
    )

    # --- 4. Save all sequences to CSV files ---
    print("\nSaving sequences to CSV files...")
    
    if not os.path.exists(csv_dir):
        os.makedirs(csv_dir)
        print(f"  - Created directory '{csv_dir}' for output CSVs.")

    csv_columns = [
        'iso_timestamp', 'ros_sec', 'ros_nanosec', 
        'heading',
        'lat', 'lon', 'elevation', 
        'local_x', 'local_y', 'local_z'
    ]

    for name in local_xy_paths.keys():
        timestamps = all_timestamps[name]
        lon_lat_points = interpolated_paths_lon_lat[name]
        local_xy_points = local_xy_paths[name]
        
        # Timestamps
        iso_stamps = [datetime.fromtimestamp(t, tz=timezone.utc).isoformat() 
                      for t in timestamps]
        ros_sec = np.floor(timestamps).astype(np.int64)
        ros_nanosec = ((timestamps - ros_sec) * 1e9).astype(np.int64)
        
        # Coordinates
        lats = lon_lat_points[:, 1]
        lons = lon_lat_points[:, 0]
        elevation = np.zeros_like(timestamps) # KML data was 2D
        
        local_x = local_xy_points[:, 0]
        local_y = local_xy_points[:, 1]
        local_z = np.zeros_like(timestamps)

        # Heading (relative to +X axis / East)
        dx = np.diff(local_x)
        dy = np.diff(local_y)
        headings_rad = np.arctan2(dy, dx) # 0 rad = +X (East), +pi/2 rad = +Y (North)
        
        if headings_rad.size > 0:
            headings = np.concatenate(([headings_rad[0]], headings_rad))
        else:
            headings = np.zeros_like(timestamps)

        df_data = {
            'iso_timestamp': iso_stamps, 'ros_sec': ros_sec,
            'ros_nanosec': ros_nanosec, 'heading': headings,
            'lat': lats, 'lon': lons, 'elevation': elevation,
            'local_x': local_x, 'local_y': local_y, 'local_z': local_z
        }
        
        df = pd.DataFrame(df_data, columns=csv_columns)
        
        safe_name = make_safe_filename(name)
        file_name = os.path.join(csv_dir, f"{safe_name}.csv")
        
        df.to_csv(file_name, index=False, float_format='%.9f')
        print(f"  - Saved sequence '{name}' to {file_name}")

    # --- 5. Plot "together" graph (Local Coordinates) ---
    print(f"\nPlotting combined graph to {combined_plot_file}...")
    
    plt.figure(figsize=(8, 7))
    num_paths = len(local_xy_paths)
    colors = plt.colormaps['tab10'](np.linspace(0, 1, num_paths))
    
    for (name, xy_points), color in zip(local_xy_paths.items(), colors):
        x = xy_points[:, 0]
        y = xy_points[:, 1]
        
        diffs = np.diff(xy_points, axis=0)
        step_distances = np.hypot(diffs[:, 0], diffs[:, 1])
        total_length_m = np.sum(step_distances)
        legend_label = f"{name} ({total_length_m:.1f} m)"
        
        plt.plot(x, y, label=legend_label, color=color, alpha=0.9)
        plt.plot(x[0], y[0], 'o', color='lime', markersize=8, 
                 markeredgecolor='black', zorder=10, label=f'_start_{name}')
        plt.plot(x[-1], y[-1], 'X', color='red', markersize=10, 
                 markeredgecolor='black', zorder=10, label=f'_end_{name}')
    
    plt.title("Outdoor Sequences in Local Coordinates (+X East, +Y North)")
    plt.xlabel("Local X (meters)")
    plt.ylabel("Local Y (meters)")
    
    handles, labels = plt.gca().get_legend_handles_labels()
    filtered_handles = [h for h, l in zip(handles, labels) if not l.startswith('_')]
    filtered_labels = [l for l in labels if not l.startswith('_')]
    plt.legend(filtered_handles, filtered_labels, loc='best')
    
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

    for name, xy_points in local_xy_paths.items():
        normalized_xy = normalize_path(xy_points)
        x = normalized_xy[:, 0]
        y = normalized_xy[:, 1]

        plt.figure(figsize=(10, 8))
        plt.plot(x, y, label=name, color='blue')
        plt.plot(x[0], y[0], 'o', color='lime', markersize=10, 
                 markeredgecolor='black', label='Start (0, 0)', zorder=10)
        plt.plot(x[-1], y[-1], 'X', color='red', markersize=12, 
                 markeredgecolor='black', label='End', zorder=10)
        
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

