import re
from typing import List
from ai_engine.keyword.keyword_extractor import extract_keywords

def generate_daily_summary(text: str, max_sentences: int = 2) -> str:
    """
    Generate a simple extractive summary of a diary entry using a heuristic
    that scores sentences based on presence of keywords.
    """
    if not text or len(text.strip()) == 0:
        return ""

    # Split text into sentences using simple regex
    sentences = re.split(r'(?<=[.!?])\s+', text.strip())
    sentences = [s for s in sentences if len(s.strip()) > 5]
    
    if len(sentences) <= max_sentences:
        return " ".join(sentences)

    # Score sentences based on keywords
    keywords = set(extract_keywords(text, top_n=8))
    scored_sentences = []
    
    for idx, sentence in enumerate(sentences):
        # Count keyword overlap
        words = re.findall(r'\b\w{3,}\b', sentence.lower())
        overlap = sum(1 for w in words if w in keywords)
        
        # Heuristic score: heavily weight the first sentence
        position_bonus = 3.0 if idx == 0 else 1.5 if idx == 1 else 0.0
        score = overlap + position_bonus
        
        scored_sentences.append((idx, sentence, score))

    # Sort by score descending and take the top sentences
    scored_sentences.sort(key=lambda x: x[2], reverse=True)
    top_sentences = scored_sentences[:max_sentences]
    
    # Sort selected sentences back to their chronological order in the text
    top_sentences.sort(key=lambda x: x[0])
    
    return " ".join([s[1] for s in top_sentences])
