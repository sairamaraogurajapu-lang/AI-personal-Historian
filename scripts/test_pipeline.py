import os
import sys
from datetime import datetime

# Dynamically add app folders to Python search path
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "backend")))
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..")))

from app.config.database import SessionLocal
from app.models.upload import Upload
from app.models.user import User
from ai_engine.pipeline.orchestrator import AIOrchestrator

def main():
    db = SessionLocal()
    try:
        # 1. Fetch or create a test user
        user = db.query(User).first()
        if not user:
            print("Registering temporary testing user...")
            user = User(
                email="pipeline_test_user@example.com",
                hashed_password="hashedpassword123",
                full_name="AI Pipeline Tester"
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            
        print(f"Testing environment initialized for user: {user.email} (ID: {user.id})")
        
        # 2. Setup testing directories
        test_dir = os.path.abspath(os.path.join(os.path.dirname(__file__), "test_files"))
        os.makedirs(test_dir, exist_ok=True)
        print(f"Creating sample test files in: {test_dir}\n")
        
        # A. Create a sample Image file using Pillow
        from PIL import Image
        img_path = os.path.join(test_dir, "test_photo.png")
        img = Image.new("RGB", (300, 200), color="blue")
        img.save(img_path)
        print(f"[+] Created Image: {os.path.basename(img_path)}")
        
        # B. Create a sample PDF file
        pdf_path = os.path.join(test_dir, "test_document.pdf")
        with open(pdf_path, "wb") as f:
            # Minimal structurally valid PDF byte signature
            f.write(b"%PDF-1.4\n1 0 obj\n<< /Type /Catalog /Pages 2 0 R >>\nendobj\n2 0 obj\n<< /Type /Pages /Kids [3 0 R] /Count 1 >>\nendobj\n3 0 obj\n<< /Type /Page /Parent 2 0 R /Resources << >> /MediaBox [0 0 612 792] /Contents 4 0 R >>\nendobj\n4 0 obj\n<< /Length 50 >>\nstream\nBT\n/F1 12 Tf\n72 712 Td\n(Family picnic with Dr. John Smith in Chicago on 2026-06-15) Tj\nET\nendstream\nendobj\nxref\n0 5\n0000000000 65535 f\n0000000009 00000 n\n0000000062 00000 n\n0000000123 00000 n\n0000000236 00000 n\ntrailer\n<< /Size 5 /Root 1 0 R >>\nstartxref\n355\n%%EOF\n")
        print(f"[+] Created PDF: {os.path.basename(pdf_path)}")
        
        # C. Create a sample WAV audio log (44-byte binary wave header + empty data subchunk)
        wav_path = os.path.join(test_dir, "test_audio.wav")
        with open(wav_path, "wb") as f:
            f.write(b'RIFF')
            f.write(b'\x24\x08\x00\x00')
            f.write(b'WAVE')
            f.write(b'fmt ')
            f.write(b'\x10\x00\x00\x00')
            f.write(b'\x01\x00')  # PCM
            f.write(b'\x01\x00')  # Mono
            f.write(b'\x44\xac\x00\x00')  # 44.1 kHz sample rate
            f.write(b'\x88\x58\x01\x00')  # Byte rate
            f.write(b'\x02\x00')
            f.write(b'\x10\x00')  # 16-bit
            f.write(b'data')
            f.write(b'\x00\x08\x00\x00')  # 2048 bytes of audio data
            f.write(b'\x00' * 2048)
        print(f"[+] Created Audio: {os.path.basename(wav_path)}")
        
        # D. Create a sample Text note
        note_path = os.path.join(test_dir, "test_note.txt")
        with open(note_path, "w", encoding="utf-8") as f:
            f.write("Family Journal Entry.\nUncle Bob visited us in New York. We went to Central Park on 2026-07-10.")
        print(f"[+] Created Note: {os.path.basename(note_path)}")
        
        # E. Create a sample Video file (.mp4)
        video_path = os.path.join(test_dir, "test_video.mp4")
        with open(video_path, "w") as f:
            f.write("DUMMY_MP4_DATA_FOR_FALLBACK_TESTS")
        print(f"[+] Created Video: {os.path.basename(video_path)}")
        
        # 3. Queue files and run processing
        test_files = [
            ("test_photo.png", "image", "image/png", img_path),
            ("test_document.pdf", "pdf", "application/pdf", pdf_path),
            ("test_audio.wav", "audio", "audio/wav", wav_path),
            ("test_note.txt", "note", "text/plain", note_path),
            ("test_video.mp4", "video", "video/mp4", video_path)
        ]
        
        for name, file_type, mime, path in test_files:
            print(f"\n==========================================")
            print(f"Registering database entry for {name}...")
            upload = Upload(
                user_id=user.id,
                original_filename=name,
                stored_filename=name,
                file_type=file_type,
                mime_type=mime,
                file_size=os.path.getsize(path),
                storage_path=path,
                processing_status="Pending"
            )
            db.add(upload)
            db.commit()
            db.refresh(upload)
            
            print(f"Triggering AI pipeline for upload ID: {upload.id}")
            success = AIOrchestrator.trigger_processing(db, upload.id)
            print(f"Pipeline Execution Success: {success}")
            
            db.refresh(upload)
            print(f"\n--- AI EXTRACTED METADATA FOR {name.upper()} ---")
            print(f"Processing Status: {upload.processing_status}")
            print(f"OCR Text Output:   {upload.ocr_text}")
            print(f"Speech Transcript: {upload.transcript}")
            print(f"Image Metadata:    {upload.image_metadata}")
            print(f"Video Metadata:    {upload.video_metadata}")
            print(f"Keywords Found:    {upload.keywords}")
            print(f"Entities Extracted: {upload.named_entities}")
            print(f"Thumbnail Location: {upload.thumbnail_path}")
            print(f"Timestamp:         {upload.processing_timestamp}")
            
    except Exception as err:
        print(f"\n[-] Testing script crashed: {err}")
    finally:
        db.close()

if __name__ == "__main__":
    main()
