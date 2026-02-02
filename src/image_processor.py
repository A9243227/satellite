import cv2
import numpy as np
import rasterio

def read_tiff(path):
    """
    Reads a 4-band GeoTIFF (Red, NIR, Green, Blue).
    Returns the image data as a numpy array [Height, Width, Bands].
    """
    with rasterio.open(path) as src:
        # Read all bands
        # rasterio reads as [Bands, Height, Width]
        # Transpose to [Height, Width, Bands] for OpenCV compatibility
        data = src.read()
        data = np.transpose(data, (1, 2, 0))
        return data

def align_images(im1_path, im2_path):
    """
    Aligns im2 to match im1 using OpenCV ORB feature matching.
    Returns the aligned im2.
    """
    # Read images
    im1 = read_tiff(im1_path)
    im2 = read_tiff(im2_path)
    
    # Check if images are valid
    if im1 is None or im2 is None:
        print("Error reading images for alignment.")
        return None

    # Convert to grayscale for feature detection (using Green band - index 2)
    # Assuming bands: Red, NIR, Green, Blue
    # Normalizing to 8-bit for OpenCV
    def to_8bit(band):
        norm = cv2.normalize(band, None, 0, 255, cv2.NORM_MINMAX)
        return norm.astype('uint8')

    im1_gray = to_8bit(im1[:, :, 2])
    im2_gray = to_8bit(im2[:, :, 2])

    # Detect ORB features and compute descriptors
    orb = cv2.ORB_create(5000)
    keypoints1, descriptors1 = orb.detectAndCompute(im1_gray, None)
    keypoints2, descriptors2 = orb.detectAndCompute(im2_gray, None)

    # Match features
    matcher = cv2.DESCRIPTOR_MATCHER_BRUTEFORCE_HAMMING
    bf = cv2.BFMatcher(matcher, crossCheck=True)
    matches = bf.match(descriptors1, descriptors2)
    
    # Sort matches by score
    matches = sorted(matches, key=lambda x: x.distance)

    # Keep top 15% matches
    num_good_matches = int(len(matches) * 0.15)
    matches = matches[:num_good_matches]

    # Extract location of good matches
    points1 = np.zeros((len(matches), 2), dtype=np.float32)
    points2 = np.zeros((len(matches), 2), dtype=np.float32)

    for i, match in enumerate(matches):
        points1[i, :] = keypoints1[match.queryIdx].pt
        points2[i, :] = keypoints2[match.trainIdx].pt

    # Find homography
    h, mask = cv2.findHomography(points2, points1, cv2.RANSAC)

    # Warp im2 to align with im1
    height, width, channels = im1.shape
    im2_aligned = cv2.warpPerspective(im2, h, (width, height))

    return im1, im2_aligned

def calculate_ndvi(image):
    """
    Calculates NDVI from a 4-band image (Red, NIR, Green, Blue).
    NDVI = (NIR - Red) / (NIR + Red)
    """
    # Assuming bands: 0:Red, 1:NIR
    red = image[:, :, 0].astype(float)
    nir = image[:, :, 1].astype(float)

    # Avoid division by zero
    denominator = nir + red
    denominator[denominator == 0] = 0.0001 # prevent div by zero

    ndvi = (nir - red) / denominator
    return ndvi

def detect_changes(ndvi_old, ndvi_new, threshold=0.2):
    """
    Detects areas where NDVI has decreased significantly.
    Returns a binary mask (255 for change, 0 for no change).
    """
    # Calculate difference: Old - New > Threshold means vegetation loss
    diff = ndvi_old - ndvi_new
    
    # Create mask
    mask = np.zeros_like(diff, dtype=np.uint8)
    mask[diff > threshold] = 255
    
    # Remove noise using morphological operations
    kernel = cv2.getStructuringElement(cv2.MORPH_RECT, (3, 3))
    mask = cv2.morphologyEx(mask, cv2.MORPH_OPEN, kernel)
    
    return mask

def get_change_contours(mask, min_area=50):
    """
    Finds contours of changed areas.
    """
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    significant_contours = [cnt for cnt in contours if cv2.contourArea(cnt) > min_area]
    return significant_contours
