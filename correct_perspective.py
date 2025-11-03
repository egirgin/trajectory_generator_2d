"""
Indoor Ground Truth Pipeline: Step 1 - Perspective Correction

This script loads a source image of a floor plan (e.g., a tilted photo)
and provides an interactive OpenCV window for the user to correct its
perspective.

Workflow:
1. Run the script.
2. An image window will open.
3. Click on the four corners of the floor plan in the following order:
   - Top-Left
   - Top-Right
   - Bottom-Right
   - Bottom-Left
4. Upon clicking the fourth point, the script automatically calculates
   the perspective transform, warps the image, and saves the corrected
   top-down view to the path specified in `config_indoor.py`.

Controls:
- 'r': Reset the four clicked points and start over.
- 'q': Quit the application.
"""

import cv2
import numpy as np
import sys
import os

try:
    import config_indoor
except ImportError:
    print("Error: Configuration file 'config_indoor.py' not found.")
    print("Please create it before running this script.")
    sys.exit(1)

# --- Globals ---
clicked_points = []
WINDOW_NAME = 'Click 4 Corners (TL, TR, BR, BL) | r=Reset | q=Quit'
# ----------------

def order_points(pts):
    """
    Sorts the four clicked points into a consistent order:
    top-left, top-right, bottom-right, bottom-left.

    Args:
        pts (np.ndarray): A 4x2 array of (x, y) coordinates.

    Returns:
        np.ndarray: The 4x2 array sorted as (tl, tr, br, bl).
    """
    rect = np.zeros((4, 2), dtype="float32")

    s = pts.sum(axis=1)
    rect[0] = pts[np.argmin(s)]  # Top-left (smallest sum)
    rect[2] = pts[np.argmax(s)]  # Bottom-right (largest sum)

    diff = np.diff(pts, axis=1)
    rect[1] = pts[np.argmin(diff)] # Top-right (smallest difference)
    rect[3] = pts[np.argmax(diff)] # Bottom-left (largest difference)

    return rect

def click_event(event, x, y, flags, params):
    """
    Mouse click callback function.
    Stores the coordinates of the user's clicks.
    """
    global clicked_points
    
    img_display = params['image_display']
    
    if event == cv2.EVENT_LBUTTONDOWN:
        if len(clicked_points) < 4:
            clicked_points.append((x, y))
            
            # Draw a circle on the image to show feedback
            cv2.circle(img_display, (x, y), 7, (0, 255, 0), -1)
            cv2.imshow(WINDOW_NAME, img_display)
            print(f"Point {len(clicked_points)} added: ({x}, {y})")

def main():
    """
    Main function to load the image, get user clicks,
    and perform the perspective warp.
    """
    global clicked_points
    
    print("--- 1. Image Orientation Corrector ---")
    
    # Load the image from the path specified in the config
    img_path = config_indoor.SOURCE_IMAGE_PATH
    if not os.path.exists(img_path):
        print(f"Error: Source image not found at '{img_path}'.")
        print("Please check the 'SOURCE_IMAGE_PATH' in 'config_indoor.py'.")
        return

    img = cv2.imread(img_path)
    if img is None:
        print(f"Error: Could not load image from {img_path}")
        return

    img_clean = img.copy()
    img_display = img.copy()

    # Create a window and set the mouse callback
    cv2.namedWindow(WINDOW_NAME)
    cv2.setMouseCallback(WINDOW_NAME, click_event, {'image_display': img_display})

    print(f"Loading source image: {img_path}")
    print("Please click on the 4 corners of the floor plan:")
    print("Order: 1. Top-Left -> 2. Top-Right -> 3. Bottom-Right -> 4. Bottom-Left")
    print("Press 'r' to reset points. Press 'q' to quit.")

    while True:
        cv2.imshow(WINDOW_NAME, img_display)
        key = cv2.waitKey(1) & 0xFF

        if len(clicked_points) == 4:
            print("4 points collected. Processing...")
            
            pts1 = order_points(np.array(clicked_points, dtype="float32"))
            (tl, tr, br, bl) = pts1

            # Calculate the width of the new image
            widthA = np.sqrt(((br[0] - bl[0]) ** 2) + ((br[1] - bl[1]) ** 2))
            widthB = np.sqrt(((tr[0] - tl[0]) ** 2) + ((tr[1] - tl[1]) ** 2))
            maxWidth = max(int(widthA), int(widthB))

            # Calculate the height of the new image
            heightA = np.sqrt(((tr[0] - br[0]) ** 2) + ((tr[1] - br[1]) ** 2))
            heightB = np.sqrt(((tl[0] - bl[0]) ** 2) + ((tl[1] - bl[1]) ** 2))
            maxHeight = max(int(heightA), int(heightB))

            # Define the 4 destination points for the warped image
            pts2 = np.array([
                [0, 0],
                [maxWidth - 1, 0],
                [maxWidth - 1, maxHeight - 1],
                [0, maxHeight - 1]
            ], dtype="float32")

            # Get the perspective transformation matrix
            M = cv2.getPerspectiveTransform(pts1, pts2)
            
            # Apply the perspective warp
            warped_img = cv2.warpPerspective(img, M, (maxWidth, maxHeight))

            # Save the output image
            output_path = config_indoor.CORRECTED_IMAGE_PATH
            try:
                cv2.imwrite(output_path, warped_img)
                print(f"\nSuccessfully saved corrected image to: {output_path}")
            except (IOError, cv2.error) as e:
                print(f"\nError: Could not save image to {output_path}. {e}")
                
            # Display the result
            cv2.imshow("Warped (Corrected) Image", warped_img)
            print("Press 'q' in any image window to exit.")
            
            # Reset points
            clicked_points = []
            img_display = img_clean.copy()

        elif key == ord('r'):
            clicked_points = []
            img_display = img_clean.copy()
            print("Points reset. Please click 4 corners again.")

        elif key == ord('q'):
            print("Exiting.")
            break

    cv2.destroyAllWindows()

if __name__ == "__main__":
    # Check for required packages
    if 'cv2' not in sys.modules:
        print("Error: OpenCV (cv2) is not installed.")
        print("Please install it by running: pip install opencv-python")
        sys.exit(1)
    if 'numpy' not in sys.modules:
        print("Error: NumPy is not installed.")
        print("Please install it by running: pip install numpy")
        sys.exit(1)
        
    main()

