from sqlalchemy.orm import Session
from ai_engine.vector_index.faiss import VectorIndex
from app.models.upload import Upload
from typing import List, Dict, Any

class MemoryChat:
    @staticmethod
    def generate_chat_response(db: Session, user_id: int, message: str) -> Dict[str, Any]:
        """
        Generate a contextual conversational response referencing the user's
        diary memories and uploaded media files based on the message.
        """
        # 1. Fetch relevant diary entries semantically
        diary_hits = VectorIndex.search_diary(db, message, user_id, limit=3)
        
        # 2. Fetch relevant uploads by keyword
        search_words = [w.lower() for w in message.split() if len(w) > 3]
        upload_hits = []
        if search_words:
            # Match files matching any key words
            query_filter = Upload.user_id == user_id
            word_filters = []
            for word in search_words[:3]:
                search_pat = f"%{word}%"
                word_filters.append(
                    Upload.original_filename.ilike(search_pat) |
                    Upload.ocr_text.ilike(search_pat) |
                    Upload.transcript.ilike(search_pat)
                )
            if word_filters:
                from sqlalchemy import or_
                upload_hits = db.query(Upload).filter(query_filter, or_(*word_filters)).limit(3).all()

        # 3. Formulate context
        referenced_memories = []
        context_snippets = []
        
        for entry, score in diary_hits:
            if score > 0.15:  # Similarity threshold
                referenced_memories.append({
                    "id": f"diary_{entry.id}",
                    "type": "diary",
                    "title": entry.title,
                    "date": entry.date.isoformat(),
                    "content": entry.content,
                    "score": float(score)
                })
                context_snippets.append(
                    f"Diary Entry on {entry.date} titled '{entry.title}': \"{entry.content}\""
                )
                
        for upload in upload_hits:
            text = upload.ocr_text or upload.transcript or "File uploaded"
            referenced_memories.append({
                "id": f"upload_{upload.id}",
                "type": "upload",
                "title": upload.original_filename,
                "date": upload.upload_timestamp.date().isoformat(),
                "content": text[:200]
            })
            context_snippets.append(
                f"Uploaded File '{upload.original_filename}' ({upload.file_type}) on {upload.upload_timestamp.date()}: \"{text[:300]}\""
            )

        # 4. Generate conversational response based on referenced context
        if context_snippets:
            # Let's craft a helpful and detailed reply referencing the memories
            response_text = "Here's what I found in your personal history:\n\n"
            
            for item in referenced_memories:
                date_str = item["date"]
                title = item["title"]
                m_type = "diary entry" if item["type"] == "diary" else f"uploaded {item.get('file_type', 'file')}"
                
                response_text += f"📅 **{date_str}** - from your {m_type} *\"{title}\"*:\n"
                # Summarise or clean text
                content_preview = item["content"].strip()
                if len(content_preview) > 300:
                    content_preview = content_preview[:297] + "..."
                response_text += f"> {content_preview}\n\n"
                
            response_text += "Is there anything specific you would like to know or update about these events?"
        else:
            response_text = (
                "I searched your journal and files, but couldn't find any memories matching your query. "
                "Could you provide more context, or try search keywords like people, places, or dates?"
            )
            
        return {
            "response": response_text,
            "references": referenced_memories
        }
