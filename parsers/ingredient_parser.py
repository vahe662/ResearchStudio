import re

from analysis.ingredient_database import INGREDIENTS
from analysis.ingredient_learning import IngredientLearning


class IngredientParser:
    _compiled_patterns = None

    def __init__(self):
        self.learning = IngredientLearning()
        if IngredientParser._compiled_patterns is None:
            self._precompile_patterns()

    def _precompile_patterns(self):
        patterns = []
        for display_name, info in INGREDIENTS.items():
            aliases = info.get("aliases", [])
            for alias in aliases:
                alias = alias.lower().strip()
                if not alias:
                    continue
                pattern = re.compile(r"\b" + re.escape(alias) + r"\b")
                patterns.append((display_name, pattern))
        IngredientParser._compiled_patterns = patterns

    # =====================================================

    def extract(self, description, materials):

        found = []

        # ---------------------------------------------
        # Materials
        # ---------------------------------------------

        if materials:

            if isinstance(materials, list):
                material_text = ", ".join(materials)
            else:
                material_text = str(materials)

            found.extend(
                self._find_known_ingredients(
                    material_text
                )
            )

        # ---------------------------------------------
        # Description
        # ---------------------------------------------

        if description:

            sections = self._extract_sections(description)
            # If no ingredient section was found,
            # fall back to the entire description.
            if not sections:
                sections = [description]

            for section in sections:

                found.extend(
                    self._find_known_ingredients(section)
                )

                self.learn_unknowns(section)



        # ---------------------------------------------
        # Remove duplicates
        # ---------------------------------------------

        unique = []
        seen = set()

        for ingredient in found:

            key = ingredient.lower()

            if key in seen:
                continue

            seen.add(key)
            unique.append(ingredient)

        return sorted(unique)

    # =====================================================
    # =====================================================
    

    def _extract_sections(self, text):

        """
        Extract all ingredient sections from a product description.
        """

        if not text:
            return []

        pattern = re.compile(
            r"(?:ingredients?|contains|made with|key ingredients?)\s*:?\s*(.*?)(?=\n\s*\n|\n[A-Z][^\n]{0,80}\n|$)",
            re.IGNORECASE | re.DOTALL,
        )

        sections = []

        for match in pattern.finditer(text):
            section = match.group(1).strip()

            if len(section) > 5:
                sections.append(section)

        return sections

    def _find_known_ingredients(self, text):
        results = []

        if not text:
            return results

        text = text.lower()
        text = text.replace("\n", ",")
        text = text.replace(";", ",")
        text = text.replace("|", ",")

        match = re.search(
            r"(ingredients?|contains)\s*:?\s*(.+)",
            text,
            re.IGNORECASE | re.DOTALL
        )

        if match:
            text = match.group(2)

        for display_name, pattern in IngredientParser._compiled_patterns:
            if pattern.search(text):
                if display_name not in results:
                    results.append(display_name)
        
        return sorted(results)

    # =====================================================

    def learn_unknowns(self, description):

        if not description:
            return

        candidates = re.findall(
            r"[A-Z][A-Za-z0-9\-\(\)\/&, ]{2,60}",
            description
        )

        known = set()

        for display_name, info in INGREDIENTS.items():

            known.add(display_name.lower())

            for alias in info.get("aliases", []):

                known.add(alias.lower())

        ignore = {

            "soap",
            "shampoo",
            "conditioner",
            "hair",
            "skin",
            "body",
            "natural",
            "organic",
            "handmade",
            "gift",
            "customer",
            "shipping",
            "return",
            "policy",
            "beautiful",
            "made",
            "free",
            "eco",
            "friendly",
            "plastic",
            "cruelty",
            "vegan",
            "ingredients",
            "contains",
            "directions",
            "warning",
            "warnings",
            "usage"

        }

        endings = (

            " oil",
            " butter",
            " wax",
            " acid",
            " alcohol",
            " extract",
            " protein",
            " peptide",
            " powder",
            " clay",
            " salt",
            " sulfate",
            " sulfonate",
            " sulfosuccinate",
            " isethionate",
            " taurate",
            " sarcosinate",
            " betaine",
            " glucoside",
            " hydroxide",
            " oxide",
            " citrate",
            " lactate",
            " benzoate",
            " sorbate",
            " fragrance",
            " parfum"

        )

        for item in candidates:

            text = item.strip(" ,.;:-")

            if len(text) < 3:
                continue

            lower = text.lower()

            if lower in known:
                continue

            if lower in ignore:
                continue

            if len(text.split()) > 6:
                continue

            looks_like = (

                any(lower.endswith(x) for x in endings)

                or "-" in text

                or any(ch.isdigit() for ch in text)

            )

            if looks_like:

                self.learning.add_candidate(text)

        self.learning.save()


