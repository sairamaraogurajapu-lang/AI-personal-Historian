import logging
from typing import Dict, Any

logger = logging.getLogger("app.ai_engine.image.metadata")

try:
    from PIL import Image
    from PIL.ExifTags import TAGS
except ImportError:
    Image = None
    TAGS = None

def extract_image_metadata(file_path: str) -> Dict[str, Any]:
    """
    Extract width, height, format, and EXIF metadata from an image.
    """
    metadata = {
        "width": 0,
        "height": 0,
        "format": "unknown",
        "exif": {}
    }
    
    if Image is None:
        logger.warning("Pillow (PIL) is not installed. Skipping image metadata extraction.")
        metadata["error"] = "Pillow (PIL) is not installed."
        return metadata
        
    try:
        with Image.open(file_path) as img:
            metadata["width"] = img.width
            metadata["height"] = img.height
            metadata["format"] = img.format or "unknown"
            
            # Extract basic EXIF tags if they exist
            info = img.getexif()
            if info:
                exif_dict = {}
                for tag, value in info.items():
                    decoded = TAGS.get(tag, tag)
                    # Convert non-serializable types to strings
                    if isinstance(value, bytes):
                        try:
                            value = value.decode(errors="replace")
                        except Exception:
                            value = str(value)
                    elif not isinstance(value, (str, int, float, bool, type(None))):
                        value = str(value)
                    
                    exif_dict[str(decoded)] = value
                metadata["exif"] = exif_dict
    except Exception as e:
        logger.warning(f"Failed to read image EXIF metadata from {file_path}: {e}")
        metadata["error"] = str(e)
        
    return metadata
