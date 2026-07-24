import os
import logging
from typing import Dict, Any

logger = logging.getLogger("app.ai_engine.ocr.document_processor")

try:
    import pypdf
except ImportError:
    pypdf = None

def process_document(file_path: str) -> Dict[str, Any]:
    """
    Process PDF, TXT, and MD files, extracting searchable text and metadata.
    """
    result = {
        "text": "",
        "title": "",
        "metadata": {}
    }
    
    ext = os.path.splitext(file_path)[1].lower()
    
    if ext in (".txt", ".md"):
        try:
            with open(file_path, "r", encoding="utf-8", errors="replace") as f:
                result["text"] = f.read()
                result["title"] = os.path.splitext(os.path.basename(file_path))[0]
        except Exception as e:
            logger.error(f"Failed to read text file {file_path}: {e}")
            result["text"] = f"Error reading file content: {e}"
            
    elif ext == ".pdf":
        if pypdf is None:
            logger.warning("pypdf is not installed. Skipping PDF document processing.")
            result["text"] = "[PDF processing skipped: pypdf library is not installed.]"
            return result
            
        try:
            reader = pypdf.PdfReader(file_path)
            
            # Extract basic PDF metadata
            info = reader.metadata
            if info:
                result["title"] = info.title or ""
                result["metadata"] = {str(k): str(v) for k, v in info.items() if v}
            
            # Extract embedded text page-by-page
            text_pages = []
            for i, page in enumerate(reader.pages):
                try:
                    page_text = page.extract_text()
                    if page_text:
                        text_pages.append(page_text)
                except Exception as page_err:
                    logger.warning(f"Failed to extract text from page {i} of PDF {file_path}: {page_err}")
            
            extracted_text = "\n".join(text_pages).strip()
            result["text"] = extracted_text
            
            if not extracted_text:
                logger.info(f"PDF {file_path} contains no extractable embedded text (likely a scanned PDF).")
                result["text"] = "[Scanned PDF document. Text extraction requires OCR pipeline.]"
        except Exception as e:
            logger.error(f"Failed to parse PDF document {file_path}: {e}")
            result["text"] = f"Error parsing PDF document: {e}"
            
    return result
