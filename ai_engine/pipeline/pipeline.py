import os
import logging
from datetime import datetime
from sqlalchemy.orm import Session
from app.models.upload import Upload

# Import sub-processors
from ai_engine.image.metadata import extract_image_metadata
from ai_engine.image.caption import generate_image_caption
from ai_engine.ocr.tesseract import run_tesseract_ocr
from ai_engine.ocr.document_processor import process_document
from ai_engine.speech.whisper import transcribe_audio
from ai_engine.video.thumbnail import extract_video_metadata, generate_video_thumbnail
from ai_engine.video.keyframes import extract_video_keyframes
from ai_engine.video.captions import generate_video_captions
from ai_engine.keyword.keyword_extractor import extract_keywords
from ai_engine.ner.entity_extraction import extract_entities
from ai_engine.embeddings.embedding_service import embedding_service
from vector_db.vector_store import get_vector_store
from app.models.diary import DiaryEntry
from ai_engine.summarization.daily import generate_daily_summary

logger = logging.getLogger("app.ai_engine.pipeline.pipeline")

# Use same relative path structure for uploading/thumbnails
UPLOAD_DIR = os.getenv("UPLOAD_DIR", "../uploads")

def run_ai_pipeline(db: Session, upload_id: int) -> bool:
    """
    Main AI pipeline orchestrator. Runs sequentially through file analysis, 
    metadata harvesting, keyword and NER extraction, saving output to database.
    """
    # 1. Retrieve the upload record
    upload = db.query(Upload).filter(Upload.id == upload_id).first()
    if not upload:
        logger.error(f"AI Pipeline: Upload record with ID {upload_id} not found in database.")
        return False
        
    logger.info(f"AI Pipeline: Starting pipeline run for file '{upload.original_filename}' (ID: {upload.id}, Type: {upload.file_type})")
    
    # 2. Set status to Processing
    try:
        upload.processing_status = "Processing"
        db.commit()
    except Exception as e:
        logger.error(f"AI Pipeline: Failed to update status to Processing for ID {upload.id}: {e}")
        return False
        
    file_path = upload.storage_path
    if not os.path.exists(file_path):
        logger.error(f"AI Pipeline: Physical file not found at path: {file_path}")
        try:
            upload.processing_status = "Failed"
            db.commit()
        except Exception:
            pass
        return False
        
    try:
        compiled_text = ""
        
        # 3. Process file based on its classified type
        if upload.file_type == "image":
            logger.info("AI Pipeline: Routing to Image Processors")
            # Image size & EXIF extraction
            img_meta = extract_image_metadata(file_path)
            upload.image_metadata = img_meta
            
            # Simple description/captioning
            caption = generate_image_caption(file_path)
            
            # Image text OCR (Tesseract)
            ocr_text = run_tesseract_ocr(file_path)
            upload.ocr_text = ocr_text
            
            compiled_text = f"{caption}\n{ocr_text}".strip()
            
        elif upload.file_type in ("pdf", "note"):
            logger.info("AI Pipeline: Routing to Document & Text Processors")
            # Text/PDF content parser
            doc_result = process_document(file_path)
            
            upload.ocr_text = doc_result["text"]
            upload.image_metadata = {
                "title": doc_result["title"],
                **doc_result["metadata"]
            }
            
            compiled_text = doc_result["text"]
            
        elif upload.file_type == "audio":
            logger.info("AI Pipeline: Routing to Audio Processors")
            # Whisper transcription & duration analysis
            speech_result = transcribe_audio(file_path)
            
            upload.transcript = speech_result["text"]
            upload.image_metadata = {
                "duration": speech_result["duration"],
                "language": speech_result["language"]
            }
            
            compiled_text = speech_result["text"]
            
        elif upload.file_type == "video":
            logger.info("AI Pipeline: Routing to Video Processors")
            # Extract video length & size metadata
            video_meta = extract_video_metadata(file_path)
            
            # Save thumbnail
            thumb_dir = os.path.abspath(os.path.join(UPLOAD_DIR, "thumbnails"))
            thumb_path = generate_video_thumbnail(file_path, thumb_dir)
            if thumb_path:
                upload.thumbnail_path = thumb_path
                
            # Extract multiple keyframe frame paths
            keyframes_dir = os.path.abspath(os.path.join(UPLOAD_DIR, "keyframes"))
            keyframes = extract_video_keyframes(file_path, keyframes_dir)
            video_meta["keyframes"] = keyframes
            
            # Generate placeholder description
            video_desc = generate_video_captions(file_path)
            video_meta["description"] = video_desc
            
            upload.video_metadata = video_meta
            upload.ocr_text = video_desc
            
            compiled_text = video_desc
            
        else:
            logger.warning(f"AI Pipeline: Unmapped file type '{upload.file_type}' for file {upload.original_filename}")
            compiled_text = f"Uploaded file {upload.original_filename}"

        # 4. Extract Keywords & Named Entities (NER) from text output
        if compiled_text:
            logger.info("AI Pipeline: Running NLP Extractors")
            keywords = extract_keywords(compiled_text)
            entities = extract_entities(compiled_text)
            
            upload.keywords = keywords
            upload.named_entities = entities
            
            # Generate embedding & index in Vector Database
            try:
                logger.info("AI Pipeline: Generating embedding vector for upload")
                embedding = embedding_service.get_embedding(compiled_text)
                
                store = get_vector_store()
                store.add_memory(
                    memory_id=f"upload_{upload.id}",
                    vector=embedding,
                    text=compiled_text,
                    metadata={
                        "user_id": upload.user_id,
                        "type": "upload",
                        "item_id": upload.id,
                        "file_type": upload.file_type,
                        "original_filename": upload.original_filename
                    }
                )
                logger.info(f"AI Pipeline: Successfully indexed upload {upload.id} in Vector DB")
            except Exception as v_err:
                logger.error(f"AI Pipeline: Failed to index upload {upload.id} in Vector DB: {v_err}")
            
        # 5. Save and complete record
        upload.processing_status = "Completed"
        upload.processing_timestamp = datetime.utcnow()
        db.commit()
        
        logger.info(f"AI Pipeline: Successfully completed processing for upload ID {upload.id}")
        return True
        
    except Exception as e:
        logger.error(f"AI Pipeline failed for upload ID {upload_id}: {e}", exc_info=True)
        try:
            upload.processing_status = "Failed"
            db.commit()
        except Exception as db_err:
            logger.error(f"AI Pipeline: Failed to write Failed status: {db_err}")
        return False

def run_diary_pipeline(db: Session, entry_id: int) -> bool:
    """
    AI pipeline processing for diary entries. Extracts keywords,
    named entities, generates sentence embeddings, and saves metadata.
    """
    logger.info(f"AI Pipeline: Starting pipeline run for diary entry ID {entry_id}")
    entry = db.query(DiaryEntry).filter(DiaryEntry.id == entry_id).first()
    if not entry:
        logger.error(f"AI Pipeline: Diary entry record with ID {entry_id} not found in database.")
        return False

    try:
        entry.processing_status = "Processing"
        db.commit()
    except Exception as e:
        logger.error(f"AI Pipeline: Failed to update status to Processing for diary ID {entry_id}: {e}")
        return False

    try:
        # 1. Extract keywords & named entities
        if entry.content:
            logger.info("AI Pipeline: Extracting NLP keywords and entities for diary entry")
            keywords = extract_keywords(entry.content)
            entities = extract_entities(entry.content)
            entry.keywords = keywords
            entry.named_entities = entities

            # 2. Generate summary
            logger.info("AI Pipeline: Generating daily summary for diary entry")
            entry.summary = generate_daily_summary(entry.content)

            # 3. Generate embeddings & index in Vector Database
            logger.info("AI Pipeline: Generating embedding vector for diary entry")
            embedding = embedding_service.get_embedding(entry.content)
            entry.embedding = embedding
            
            try:
                store = get_vector_store()
                store.add_memory(
                    memory_id=f"diary_{entry.id}",
                    vector=embedding,
                    text=entry.content,
                    metadata={
                        "user_id": entry.user_id,
                        "type": "diary",
                        "item_id": entry.id,
                        "date": str(entry.date)
                    }
                )
                logger.info(f"AI Pipeline: Successfully indexed diary entry {entry.id} in Vector DB")
            except Exception as v_err:
                logger.error(f"AI Pipeline: Failed to index diary entry {entry.id} in Vector DB: {v_err}")

        entry.processing_status = "Completed"
        entry.processing_timestamp = datetime.utcnow()
        db.commit()
        logger.info(f"AI Pipeline: Successfully completed processing for diary entry ID {entry.id}")
        return True
    except Exception as e:
        logger.error(f"AI Pipeline failed for diary entry ID {entry_id}: {e}", exc_info=True)
        try:
            entry.processing_status = "Failed"
            db.commit()
        except Exception as db_err:
            logger.error(f"AI Pipeline: Failed to write Failed status for diary entry: {db_err}")
        return False

