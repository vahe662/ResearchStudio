import json
import os


class IngredientLearning:

    FILE = "ingredient_learning.json"

    def __init__(self):

        if os.path.exists(self.FILE):

            with open(self.FILE, "r", encoding="utf-8") as f:
                self.data = json.load(f)

        else:

            self.data = {}

    def add_candidate(self, text):

        text = text.strip()

        if len(text) < 4:
            return

        key = text.lower()

        if key not in self.data:

            self.data[key] = {
                "name": text,
                "count": 1,
                "approved": False,
                "ignored": False
            }

        else:

            self.data[key]["count"] += 1

    def approve(self, text):

        key = text.lower()

        if key in self.data:
            self.data[key]["approved"] = True

    def ignore(self, text):

        key = text.lower()

        if key in self.data:
            self.data[key]["ignored"] = True

    def get_candidates(self, minimum=5):

        return sorted(

            [

                item

                for item in self.data.values()

                if not item["approved"]
                and not item["ignored"]
                and item["count"] >= minimum

            ],

            key=lambda x: x["count"],
            reverse=True

        )

    def save(self):

        with open(self.FILE, "w", encoding="utf-8") as f:

            json.dump(
                self.data,
                f,
                indent=4,
                ensure_ascii=False
            )
