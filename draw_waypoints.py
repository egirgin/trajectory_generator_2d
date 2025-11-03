"""
Indoor Ground Truth Pipeline: Step 3 - Draw Waypoints

This script loads the corrected floor plan and provides an interactive
tool to draw paths (sequences of waypoints).

Workflow:
1. Run the script. The corrected floor plan will open.
2. Left-click to add waypoints in sequence.
3. Click and drag a point to move it.
4. When a path is complete, press 's' to save.
5. The script calculates coordinates and asks for confirmation in the
   terminal.
6. Type 'y' to save. The script saves both a .txt file with the
   coordinate data and a .png image of the drawn path.
7. The path is saved to the directory specified in `config_indoor.py`
   (e.g., 'waypoints/waypoints_0.txt', 'waypoints/waypoints_0.png').
8. The script automatically increments the file number (e.g., to
   'waypoints_1.txt') and clears the canvas, ready for the next path.

Controls:
- Left-click: Add a new waypoint.
- Click & Drag: Move an existing waypoint.
- 'r': Remove the *last* waypoint added.
- 'c': Clear *all* waypoints on the screen.
- 's': Save the current path (prompts for confirmation in terminal).
- 'q': Quit the application.
"""

import cv2
import numpy as np
import sys
import os
import glob
import re

try:
    import config_indoor
except ImportError:
    print("Error: Configuration file 'config_indoor.py' not found.")
    print("Please create it before running this script.")
    sys.exit(1)

# --- Global State Variables ---
waypoints_pixels = []
path_counter = 0  # This will be set by get_next_path_counter()
dragging_point_index = None
# ------------------------------

def get_next_path_counter(output_dir, basename):
    """
    Checks the output directory for existing files and finds the next
    available counter number.
    """
    if not os.path.exists(output_dir):
        print(f"Creating output directory: {output_dir}")
        os.makedirs(output_dir)
        return 0 # Start from 0 if directory is new
        
    search_pattern = os.path.join(output_dir, f"{basename}_*.txt")
    existing_files = glob.glob(search_pattern)
    
    if not existing_files:
        return 0 # Start from 0 if no matching files

    max_num = -1
    # Regex to find the number in 'basename_NUMBER.txt'
    num_regex = re.compile(f"{re.escape(basename)}_(\\d+).txt")
    
    for f in existing_files:
        match = num_regex.search(os.path.basename(f))
        if match:
            num = int(match.group(1))
            if num > max_num:
                max_num = num
                
    return max_num + 1

def draw_path(image, points_list, dragged_index=None):
    """
    Draws the current waypoints and path onto a copy of the image.
    """
    img_copy = image.copy()
    
    if not points_list:
        return img_copy

    # Draw lines
    if len(points_list) > 1:
        pts_np = np.array(points_list, dtype=np.int32)
        cv2.polylines(img_copy, [pts_np], isClosed=False, 
                      color=config_indoor.PATH_COLOR_BGR, thickness=2)

    # Draw points
    for i, point in enumerate(points_list):
        # Highlight the point being dragged
        color = config_indoor.DRAG_COLOR_BGR if i == dragged_index else config_indoor.POINT_COLOR_BGR
        cv2.circle(img_copy, point, 7, color, -1)
        
        label = f"P{i}"
        if i == 0:
            label = "START (P0)"
            
        cv2.putText(img_copy, label, 
                    (point[0] + 10, point[1] + 5), 
                    cv2.FONT_HERSHEY_SIMPLEX, 
                    0.6, (255, 0, 0), 2)
    return img_copy

def find_point_to_drag(x, y, points_list, radius):
    """
    Checks if the click (x, y) is within the radius of any existing point.
    """
    for i, point in enumerate(points_list):
        distance = np.sqrt((x - point[0])**2 + (y - point[1])**2)
        if distance < radius:
            return i
    return None

def mouse_event_handler(event, x, y, flags, params):
    """
    Handles all mouse events for adding and dragging points.
    """
    global waypoints_pixels, dragging_point_index

    if event == cv2.EVENT_LBUTTONDOWN:
        # Check if we are clicking an existing point to drag it
        index_to_drag = find_point_to_drag(
            x, y, waypoints_pixels, config_indoor.DRAG_RADIUS_PX
        )
        if index_to_drag is not None:
            dragging_point_index = index_to_drag
        else:
            # Not dragging, so add a new point
            waypoints_pixels.append((x, y))

    elif event == cv2.EVENT_MOUSEMOVE:
        # If we are dragging a point, update its position
        if dragging_point_index is not None:
            waypoints_pixels[dragging_point_index] = (x, y)

    elif event == cv2.EVENT_LBUTTONUP:
        # Stop dragging
        dragging_point_index = None

def calculate_and_save_waypoints(points_list, scale, current_display_image):
    """
    Calculates meter coordinates, asks for confirmation, and saves
    both the .txt file and .png image to the output directory.
    
    Returns True if save was successful, False otherwise.
    """
    global path_counter
    if not points_list:
        print("No waypoints selected. Nothing to save.")
        return False
    
    # Get paths from config
    output_dir = config_indoor.WAYPOINT_OUTPUT_DIR
    basename = config_indoor.WAYPOINT_BASENAME
    
    base_filename = f"{basename}_{path_counter}"
    txt_filename = os.path.join(output_dir, f"{base_filename}.txt")
    png_filename = os.path.join(output_dir, f"{base_filename}.png")
    
    print("\n" + "="*30)
    print("--- Confirm Waypoint Save ---")
    
    origin_x_pix, origin_y_pix = points_list[0]
    print(f"Origin (P0) set at pixel: ({origin_x_pix}, {origin_y_pix})")
    
    waypoints_to_save = []
    print("Calculated coordinates:")
    print("  # : (Pix_X, Pix_Y) -> (Meter_X, Meter_Y)")
    for i, (px, py) in enumerate(points_list):
        delta_x_pix = px - origin_x_pix
        delta_y_pix = py - origin_y_pix
        
        # Apply coordinate system transform:
        # +X_meter is +X_pixel (right)
        # +Y_meter is -Y_pixel (up)
        meter_x = delta_x_pix * scale
        meter_y = -delta_y_pix * scale 
        
        waypoints_to_save.append((px, py, meter_x, meter_y))
        print(f"  P{i}: ({px:4d}, {py:4d}) -> ({meter_x:8.3f} m, {meter_y:8.3f} m)")
    
    print("="*30)
    
    try:
        confirm = input(f"Save {len(waypoints_to_save)} points to:\n  {txt_filename}\n  {png_filename}\n(y/n): ").strip().lower()
    except EOFError:
        print("\nSave cancelled.")
        return False

    if confirm == 'y':
        try:
            # Save TXT file
            with open(txt_filename, 'w') as f:
                f.write(f"# Waypoint data for path {path_counter}\n")
                f.write(f"# Scale used: {scale} meters/pixel\n")
                f.write(f"# Origin (P0) pixel coordinate (x,y): {origin_x_pix},{origin_y_pix}\n")
                f.write(f"# Local meter coordinate system: P0 is (0,0), +X is right, +Y is up.\n")
                f.write("# Data Format (pix_x,pix_y,meter_x,meter_y)\n")
                
                for (px_val, py_val, mx_val, my_val) in waypoints_to_save:
                    f.write(f"{px_val},{py_val},{mx_val},{my_val}\n")
            print(f"Successfully saved data to '{txt_filename}'.")
            
            # Save PNG file
            cv2.imwrite(png_filename, current_display_image)
            print(f"Successfully saved image to '{png_filename}'.")
            
            path_counter += 1 # Increment for the next save
            return True
        except (IOError, cv2.error) as e:
            print(f"Error: Could not write file. {e}")
            return False
    else:
        print("Save cancelled.")
        return False

def main():
    """
    Main function to load the image, get user clicks,
    and manage the waypoint selection process.
    """
    global waypoints_pixels, path_counter
    
    image_path = config_indoor.CORRECTED_IMAGE_PATH
    if not os.path.exists(image_path):
        print(f"Error: Corrected image not found at '{image_path}'.")
        print("Please run 'correct_plan.py' first.")
        return

    base_img = cv2.imread(image_path)
    if base_img is None:
        print(f"Error: Could not load image from {image_path}")
        return

    # Set path counter based on existing files
    path_counter = get_next_path_counter(
        config_indoor.WAYPOINT_OUTPUT_DIR,
        config_indoor.WAYPOINT_BASENAME
    )

    cv2.namedWindow(config_indoor.WINDOW_NAME_DRAW)
    cv2.setMouseCallback(config_indoor.WINDOW_NAME_DRAW, mouse_event_handler)

    print("\n" + "="*30)
    print("--- 3. Waypoint Selector ---")
    print(f"Loading image: {image_path}")
    print(f"Saving files to: '{config_indoor.WAYPOINT_OUTPUT_DIR}'")
    print(f"Next path will be: '{config_indoor.WAYPOINT_BASENAME}_{path_counter}.*'")
    print(f"Using scale: {config_indoor.SCALE_METERS_PER_PIXEL} m/pix")
    print("="*30)
    print("  Left-click:   Add a new waypoint")
    print("  Click & Drag: Move an existing waypoint")
    print("  Key 'r':      Remove the *last* waypoint")
    print("  Key 'c':      Clear *all* waypoints")
    print("  Key 's':      Save waypoints (and clear path)")
    print("  Key 'q':      Quit")
    print("="*30 + "\n")

    while True:
        # Store the drawn image for saving
        display_img = draw_path(base_img, waypoints_pixels, dragging_point_index)
        cv2.imshow(config_indoor.WINDOW_NAME_DRAW, display_img)
        
        key = cv2.waitKey(1) & 0xFF

        if key == ord('q'):
            print("Exiting.")
            break
        
        # Prevent actions while dragging
        if dragging_point_index is not None:
            if key in [ord('r'), ord('c'), ord('s')]:
                print("Cannot perform action while dragging a point. Release mouse first.")
            continue
        
        # Handle key presses
        if key == ord('r'):
            if waypoints_pixels:
                waypoints_pixels.pop()
                print("Removed last waypoint.")
            else:
                print("No points to remove.")
                
        elif key == ord('c'):
            if waypoints_pixels:
                waypoints_pixels.clear()
                print("All waypoints cleared.")
            else:
                print("No points to clear.")
                
        elif key == ord('s'):
            saved_successfully = calculate_and_save_waypoints(
                waypoints_pixels, 
                config_indoor.SCALE_METERS_PER_PIXEL,
                display_img
            )
            if saved_successfully:
                waypoints_pixels.clear()
                print(f"Path saved. Ready for new path '{config_indoor.WAYPOINT_BASENAME}_{path_counter}.*'")

    cv2.destroyAllWindows()

if __name__ == "__main__":
    if 'cv2' not in sys.modules:
        print("Error: OpenCV (cv2) is not installed.")
        print("Please install it by running: pip install opencv-python")
        sys.exit(1)
    if 'numpy' not in sys.modules:
        print("Error: NumPy is not installed.")
        print("Please install it by running: pip install numpy")
        sys.exit(1)
        
    main()

