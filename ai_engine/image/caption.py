import os

def generate_image_caption(file_path: str) -> str:
    """
    Generate a basic text caption for an image.
    Can be extended in the future to call a local or API-based Vision-Language Model.
    """
    filename = os.path.basename(file_path)
    return f"A photo archive file named '{filename}'."
