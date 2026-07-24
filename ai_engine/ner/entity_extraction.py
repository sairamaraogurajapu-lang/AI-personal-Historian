import re
import logging
from typing import Dict, List

logger = logging.getLogger("app.ai_engine.ner.entity_extraction")

try:
    import spacy
except ImportError:
    spacy = None

# Cache model instance to avoid reloading overhead
_nlp = None

def extract_entities(text: str) -> Dict[str, List[str]]:
    """
    Extract named entities (people, places, and dates) from a block of text.
    Tries spaCy model en_core_web_sm, with a regex-heuristic fallback.
    """
    global _nlp
    
    entities = {
        "people": [],
        "places": [],
        "dates": []
    }
    
    if not text:
        return entities
        
    # 1. Attempt spaCy NER
    if spacy is not None:
        try:
            if _nlp is None:
                _nlp = spacy.load("en_core_web_sm")
            doc = _nlp(text)
            for ent in doc.ents:
                val = ent.text.strip()
                if not val:
                    continue
                if ent.label_ == "PERSON":
                    if val not in entities["people"]:
                        entities["people"].append(val)
                elif ent.label_ in ("GPE", "LOC"):
                    if val not in entities["places"]:
                        entities["places"].append(val)
                elif ent.label_ == "DATE":
                    if val not in entities["dates"]:
                        entities["dates"].append(val)
            return entities
        except Exception as e:
            logger.warning(f"spaCy NER processing failed: {e}. Falling back to regex rule extraction.")
            
    # 2. Fallback Heuristic & Regex Extraction
    # Dates: YYYY-MM-DD, DD/MM/YYYY, Month DD, YYYY
    date_patterns = [
        r'\b\d{4}[-/]\d{1,2}[-/]\d{1,2}\b',
        r'\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b',
        r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2}(?:st|nd|rd|th)?,\s+\d{4}\b',
        r'\b(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)\s+\d{1,2},\s+\d{4}\b'
    ]
    for pattern in date_patterns:
        for match in re.findall(pattern, text, re.IGNORECASE):
            cleaned = match.strip()
            if cleaned not in entities["dates"]:
                entities["dates"].append(cleaned)
                
    # People: Captures names preceded by Dr., Mr., Aunt, Uncle, etc.
    people_patterns = r'\b(?:Mr\.|Mrs\.|Ms\.|Dr\.|Aunt|Uncle|Professor)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b'
    for match in re.findall(people_patterns, text):
        cleaned = match.strip()
        if cleaned not in entities["people"]:
            entities["people"].append(cleaned)
            
    # Places: Captures locations preceded by prepositions
    places_patterns = r'\b(?:in|at|to|from|near|inside|outside)\s+([A-Z][a-z]+(?:\s+[A-Z][a-z]+)?)\b'
    exclude_list = {"The", "This", "That", "It", "My", "Our", "Their", "We", "He", "She", "They", "You"}
    for match in re.findall(places_patterns, text):
        cleaned = match.strip()
        if cleaned not in exclude_list and cleaned not in entities["places"] and cleaned not in entities["people"]:
            entities["places"].append(cleaned)
            
    return entities
