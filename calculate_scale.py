import cv2
import numpy as np
import sys

# --- Configuration ---
# Default image path (use the output from the previous script)
DEFAULT_IMAGE_PATH = 'corrected_plan.jpg'
WINDOW_NAME = 'Click 2 points with a known distance'
# ---------------------

# Global list to store the clicked points
clicked_points = []
# Global variable for the image
img_display = None

def calculate_pixel_distance(p1, p2):
    """Calculates the Euclidean distance between two (x, y) points."""
    return np.sqrt((p2[0] - p1[0])**2 + (p2[1] - p1[1])**2)

def click_event(event, x, y, flags, params):
    """
    Mouse click callback function.
    Stores the coordinates of the user's two clicks.
    """
    global clicked_points, img_display
    
    # Check for left mouse button click
    if event == cv2.EVENT_LBUTTONDOWN:
        if len(clicked_points) < 2:
            # Add the clicked point to our list
            clicked_points.append((x, y))
            
            # Draw a circle on the image to show feedback
            img_display = params['image'].copy()
            color = (0, 255, 0) # Green for first point
            if len(clicked_points) == 2:
                color = (0, 0, 255) # Red for second point
                # Draw line between points
                cv2.line(img_display, clicked_points[0], clicked_points[1], (255, 0, 0), 2)

            # Draw circles on all points
            for i, point in enumerate(clicked_points):
                pt_color = (0, 255, 0) if i == 0 else (0, 0, 255)
                cv2.circle(img_display, point, 7, pt_color, -1)
            
            cv2.imshow(WINDOW_NAME, img_display)
            print(f"Point {len(clicked_points)} added: ({x}, {y})")

def get_user_input_for_scale():
    """
    Prompts the user in the console to get the real-world distance and units.
    Includes basic validation.
    """
    real_distance_str = input("Enter the real-world distance between these two points: ")
    try:
        real_distance = float(real_distance_str)
        if real_distance <= 0:
            print("Error: Distance must be a positive number.")
            return None, None
    except ValueError:
        print("Error: Invalid input. Please enter a number (e.g., 10.5).")
        return None, None
        
    units = input("Enter the units for this distance (e.g., meters, feet, inches): ")
    if not units:
        print("Warning: No units entered. Using 'units'.")
        units = "units"
        
    return real_distance, units

def main():
    """
    Main function to load the image, get user clicks,
    and calculate the scale.
    """
    global clicked_points, img_display
    
    # Get image path from user
    image_path = input(f"Enter image path (press Enter for '{DEFAULT_IMAGE_PATH}'): ")
    if not image_path:
        image_path = DEFAULT_IMAGE_PATH

    # Load the image
    img = cv2.imread(image_path)
    if img is None:
        print(f"Error: Could not load image from {image_path}")
        print("Please ensure the file exists and you have run the correction script first.")
        return

    img_display = img.copy()

    # Create a window and set the mouse callback
    cv2.namedWindow(WINDOW_NAME)
    cv2.setMouseCallback(WINDOW_NAME, click_event, {'image': img})

    # Display instructions
    print("\n" + "="*30)
    print("--- Map Scale Calculator ---")
    print(f"A window named '{WINDOW_NAME}' has opened.")
    print("1. Find two points on the map for which you know the real-life distance.")
    print("   (e.g., the two ends of a known hallway or doorway).")
    print("2. Click on the first point.")
    print("3. Click on the second point.")
    print("4. Come back to this terminal to enter the real-world distance.")
    print("\nControls:")
    print("  'r' - Reset points and click again.")
    print("  'q' - Quit the program.")
    print("="*30 + "\n")

    while True:
        # Display the image and wait for a key press
        cv2.imshow(WINDOW_NAME, img_display)
        key = cv2.waitKey(1) & 0xFF

        # If 2 points have been clicked, perform the calculation
        if len(clicked_points) == 2:
            print("\nTwo points selected. Please provide the real-world distance.")
            
            # 1. Get real-world distance from user
            real_distance, units = get_user_input_for_scale()
            
            if real_distance is not None:
                # 2. Calculate pixel distance
                pixel_dist = calculate_pixel_distance(clicked_points[0], clicked_points[1])
                
                # 3. Calculate scale
                if pixel_dist > 0:
                    scale = real_distance / pixel_dist
                    print("\n" + "*"*30)
                    print("Calculation Complete:")
                    print(f"  Pixel distance: {pixel_dist:.2f} pixels")
                    print(f"  Real distance:  {real_distance} {units}")
                    print(f"  Calculated Scale: {scale:.4f} {units}/pixel")
                    print("*"*30 + "\n")
                else:
                    print("Error: Pixel distance is zero. Please click two different points.")
            
            # Reset points for another try
            print("Resetting points. You can now select two new points.")
            clicked_points = []
            img_display = img.copy()


        # 'r' key to reset
        elif key == ord('r'):
            clicked_points = []
            img_display = img.copy()
            print("Points reset. Please click 2 points again.")

        # 'q' key to quit
        elif key == ord('q'):
            print("Exiting.")
            break

    # Clean up
    cv2.destroyAllWindows()

if __name__ == "__main__":
    # Check for required packages
    if 'cv2' not in sys.modules:
        print("Error: OpenCV (cv2) is not installed.")
        print("Please install it by running: pip install opencv-python")
        sys.exit()
    if 'numpy' not in sys.modules:
        print("Error: NumPy is not installed.")
        print("Please install it by running: pip install numpy")
        sys.exit()
        
    main()

