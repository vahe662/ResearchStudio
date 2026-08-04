import re
import logging
from typing import List, Set
from analysis.ingredient_database import INGREDIENTS

LOGGER = logging.getLogger(__name__)

class IngredientExtractor:
    """Extracts and normalizes cosmetic ingredients from text descriptions."""

    _compiled_patterns = None

    def __init__(self):
        self.ignore_list = [
            "packaging", "bottle", "container", "shipping", "dimensions",
            "weight", "ounces", "grams", "html", "css", "div", "span", "br",
            "plastic", "pet", "pvc", "eva", "pp", "reusable", "recyclable",
            "shipping", "delivery", "box", "wrap", "envelope"
        ]
        if IngredientExtractor._compiled_patterns is None:
            self._precompile_patterns()

    def _precompile_patterns(self):
        patterns = []
        # We sort by length descending to match "Sodium Cocoyl Isethionate" before "Sodium"
        sorted_ingredients = sorted(INGREDIENTS.items(), key=lambda x: len(x[0]), reverse=True)
        
        for name, data in sorted_ingredients:
            # Main name pattern
            main_pattern = re.compile(r'\b' + re.escape(name.lower()) + r'\b')
            
            # Alias patterns
            alias_patterns = []
            aliases = sorted(data.get('aliases', []), key=len, reverse=True)
            for alias in aliases:
                alias_patterns.append(re.compile(r'\b' + re.escape(alias.lower()) + r'\b'))
            
            patterns.append({
                "name": name,
                "main": main_pattern,
                "aliases": alias_patterns
            })
        IngredientExtractor._compiled_patterns = patterns

    def extract(self, text: str) -> List[str]:
        """Parse text to find and normalize known ingredients."""
        if not text:
            return []

        # 1. Clean HTML and noise
        clean_text = self._clean(text)

        # 2. Find ingredient sections
        sections = self._find_sections(clean_text)
        
        # 3. Extract candidates
        candidates = []
        if not sections:
            # Fallback to scanning the whole description if no clear section
            candidates = self._scan_text(clean_text)
        else:
            for section in sections:
                candidates.extend(self._scan_text(section))

        # 4. Filter and return unique sorted list
        results = []
        seen = set()
        for c in candidates:
            if c not in seen:
                # Basic noise check
                if not any(ignore in c.lower() for ignore in self.ignore_list):
                    results.append(c)
                    seen.add(c)
        
        return sorted(results)

    def _clean(self, text: str) -> str:
        # Remove HTML tags
        text = re.sub(r'<[^>]+>', ' ', text)
        # Remove dimensions/weights like "8 oz", "250g"
        text = re.sub(r'\d+\s*(?:oz|g|ml|lb|inches|cm|mm)\b', ' ', text, flags=re.IGNORECASE)
        # Remove SKU patterns
        text = re.sub(r'sku[:\s]+[a-z0-9-]+', ' ', text, flags=re.IGNORECASE)
        # Remove URLs
        text = re.sub(r'http\S+', ' ', text)
        return text

    def _find_sections(self, text: str) -> List[str]:
        """Look for keywords indicating an ingredient list."""
        patterns = [
            r"(?i)ingredients?[:\s]+(.*?)(?:\n\n|\r\n\r\n|\.\s|[A-Z]{2,}|Shop|Follow|Ships)",
            r"(?i)contains[:\s]+(.*?)(?:\n\n|\r\n\r\n|\.\s|[A-Z]{2,})",
            r"(?i)made with[:\s]+(.*?)(?:\n\n|\r\n\r\n|\.\s|[A-Z]{2,})",
            r"(?i)key ingredients?[:\s]+(.*?)(?:\n\n|\r\n\r\n|\.\s|[A-Z]{2,})"
        ]
        sections = []
        for p in patterns:
            matches = re.finditer(p, text, re.DOTALL)
            for match in matches:
                m = match.group(1).strip()
                if 5 < len(m) < 1000:
                    sections.append(m)
        return sections

    def _scan_text(self, text: str) -> List[str]:
        """Scan text for any known ingredient or alias."""
        found = []
        text_lower = text.lower()
        
        for entry in IngredientExtractor._compiled_patterns:
            name = entry["name"]
            
            # Check main name
            if entry["main"].search(text_lower):
                found.append(name)
                continue
                
            # Check aliases
            for pattern in entry["aliases"]:
                if pattern.search(text_lower):
                    found.append(name)
                    break
        return found
