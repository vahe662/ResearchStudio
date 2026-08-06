import difflib
import logging
import re

logger = logging.getLogger(__name__)

class QueryPreprocessor:
    """Handles spelling correction, fuzzy matching, synonym expansion, and product normalization."""
    
    SYNONYMS = {
        "soap": ["handmade soap", "cold process soap"],
        "shampoo bar": ["solid shampoo"],
        "deodorant": ["natural deodorant", "deodorant stick"],
        "body butter": ["whipped body butter", "shea body butter"],
        "beeswax candle": ["natural beeswax candle", "hand poured candle"]
    }
    
    # Normalization maps common variants to a standard form
    NORMALIZATION = {
        "soaps": "soap",
        "shampoo bars": "shampoo bar",
        "deodorants": "deodorant",
        "candles": "candle",
        "body butters": "body butter"
    }

    # Common search terms for fuzzy matching
    KNOWN_TERMS = [
        "handmade soap", "cold process soap", "shampoo bar", "solid shampoo",
        "deodorant", "natural deodorant", "deodorant stick", "body butter",
        "beeswax candle", "hand poured candle", "essential oil", "fragrance oil",
        "shea butter", "cocoa butter", "coconut oil", "olive oil"
    ]

    def preprocess(self, query: str) -> str:
        if not query:
            return ""
            
        original_query = query
        
        # 1. Normalization (Basic)
        query = query.lower().strip()
        for variant, standard in self.NORMALIZATION.items():
            query = re.sub(rf'\b{variant}\b', standard, query)
            
        # 2. Spelling Correction / Fuzzy Matching
        words = query.split()
        corrected_words = []
        for word in words:
            if len(word) < 4:
                corrected_words.append(word)
                continue
            
            matches = difflib.get_close_matches(word, self.KNOWN_TERMS, n=1, cutoff=0.8)
            if matches:
                corrected_words.append(matches[0])
            else:
                corrected_words.append(word)
        
        query = " ".join(corrected_words)
        
        # 3. Synonym Expansion
        expanded_terms = set(query.split())
        for term, synonyms in self.SYNONYMS.items():
            if term in query:
                for syn in synonyms:
                    for syn_word in syn.split():
                        expanded_terms.add(syn_word)
        
        processed_query = " ".join(sorted(list(expanded_terms), key=lambda x: query.find(x) if x in query else 999))
        
        logger.info(f"AI Query Preprocessing: '{original_query}' -> '{processed_query}'")
        return processed_query

    def get_debug_info(self, original: str, processed: str) -> str:
        return f"[AI Query Interpreter] Original: '{original}' | Interpreted: '{processed}'"
