import ee
import os
import requests
import zipfile
import io
import numpy as np
try:
    from osgeo import gdal
except ImportError:
    import rasterio

def initialize_gee():
    """Initializes the Google Earth Engine API."""
    try:
        ee.Initialize()
        print("Google Earth Engine initialized successfully.")
    except ee.EEException:
        print("GEE Not initialized. Attempting authentication...")
        try:
            ee.Authenticate()
            ee.Initialize()
        except Exception as e:
            print(f"GEE Authentication failed: {e}")
            print("Please run 'earthengine authenticate' in your terminal.")
            raise

def get_sentinel_image(lat, lon, date_start, date_end, cloud_cover=10):
    """
    Retrieves the least cloudy Sentinel-2 image for a given location and date range.
    
    Args:
        lat (float): Latitude.
        lon (float): Longitude.
        date_start (str): Start date (YYYY-MM-DD).
        date_end (str): End date (YYYY-MM-DD).
        cloud_cover (int): Max cloud cover percentage.

    Returns:
        ee.Image: The retrieved Sentinel-2 image clipped to the ROI.
    """
    point = ee.Geometry.Point([lon, lat])
    # Create a 1km buffer around the point
    roi = point.buffer(1000).bounds()

    # Sentinel-2 Surface Reflectance
    # 'COPERNICUS/S2_SR_HARMONIZED' is often preferred now, but sticking to user's 'COPERNICUS/S2_SR'
    collection = (ee.ImageCollection("COPERNICUS/S2_SR")
                  .filterBounds(roi)
                  .filterDate(date_start, date_end)
                  .filter(ee.Filter.lt('CLOUDY_PIXEL_PERCENTAGE', cloud_cover))
                  .sort('CLOUDY_PIXEL_PERCENTAGE'))

    # Check if collection is empty
    count = collection.size().getInfo()
    if count == 0:
        print(f"No images found between {date_start} and {date_end} with <{cloud_cover}% clouds.")
        return None

    image = collection.first().clip(roi)
    return image

def download_image_to_tiff(ee_image, output_path, scale=10):
    """
    Downloads the ee.Image as a GeoTIFF file.
    """
    if ee_image is None:
        return False
        
    try:
        # Get download URL for the image
        # Select bands: B4(Red), B8(NIR), B3(Green), B2(Blue)
        # We need Red/NIR for NDVI, RGB for visualization/YOLO
        bands = ['B4', 'B8', 'B3', 'B2']
        image_selected = ee_image.select(bands)
        
        region = ee_image.geometry()
        
        url = image_selected.getDownloadURL({
            'scale': scale,
            'crs': 'EPSG:4326',
            'filePerBand': False,
            'region': region
        })
        
        print(f"Downloading image from: {url}")
        
        response = requests.get(url)
        
        if response.status_code == 200:
            # The response is a zip file containing the TIFF
            with zipfile.ZipFile(io.BytesIO(response.content)) as z:
                # Assuming single file in zip or we take the first tiff
                for filename in z.namelist():
                    if filename.endswith('.tif'):
                        with z.open(filename) as f:
                            with open(output_path, 'wb') as out:
                                out.write(f.read())
                        print(f"Image saved to {output_path}")
                        return True
        else:
            print(f"Failed to download. Status code: {response.status_code}")
            return False
            
    except Exception as e:
        print(f"Error downloading image: {e}")
        return False
