import logging

logger = logging.getLogger("app.ai_engine.ocr.tesseract")

try:
    import pytesseract
except ImportError:
    pytesseract = None

try:
    from PIL import Image
except ImportError:
    Image = None

def run_tesseract_ocr(image_path: str) -> str:
    """
    Extract text from an image using Tesseract OCR.
    """
    if pytesseract is None or Image is None:
        logger.warning("pytesseract or Pillow library is not installed. Skipping local Tesseract OCR.")
        return ""
    
    try:
        # Load image and perform OCR
        with Image.open(image_path) as img:
            text = pytesseract.image_to_string(img)
            return text.strip()
    except Exception as e:
        logger.warning(f"Tesseract OCR failed to execute: {e}. If Tesseract binary is not installed, install it or use fallback.")
        return ""
