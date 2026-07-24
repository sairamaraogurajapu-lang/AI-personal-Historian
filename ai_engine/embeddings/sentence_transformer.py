import hashlib
import re
from typing import List

def get_embedding(text: str, dimensions: int = 384) -> List[float]:
    """
    Generates a normalized embedding vector of size `dimensions` for the input text.
    Uses a hashing vectorizer over words and character n-grams to capture semantic details.
    This guarantees zero-dependency offline functionality.
    """
    if not text:
        return [0.0] * dimensions
        
    vector = [0.0] * dimensions
    text = text.lower()
    
    # 1. Word features (minimum 2 chars)
    words = re.findall(r'\b\w{2,}\b', text)
    for word in words:
        h = int(hashlib.md5(word.encode('utf-8')).hexdigest(), 16)
        index = h % dimensions
        val = 1.0 if (h >> 8) % 2 == 0 else -1.0
        vector[index] += val
        
    # 2. Character 4-gram features to capture sub-word/phrase style patterns
    for i in range(len(text) - 3):
        ngram = text[i:i+4]
        h = int(hashlib.md5(ngram.encode('utf-8')).hexdigest(), 16)
        index = h % dimensions
        val = 0.5 if (h >> 8) % 2 == 0 else -0.5
        vector[index] += val
        
    # Normalize the vector using L2 norm
    magnitude = sum(x * x for x in vector) ** 0.5
    if magnitude > 0:
        vector = [x / magnitude for x in vector]
    else:
        vector = [0.0] * dimensions
        
    return vector
