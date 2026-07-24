from typing import Dict, Any
from ai_engine.speech.whisper import transcribe_audio

def run_transcription(file_path: str) -> Dict[str, Any]:
    """
    Run audio speech-to-text transcription.
    """
    return transcribe_audio(file_path)
