from analysis.ingredient_database import INGREDIENTS
from database.database import create_database
from database.ingredient_repository import IngredientRepository


def main():

    print("=" * 60)
    print("Importing Ingredient Database")
    print("=" * 60)

    create_database()

    repo = IngredientRepository()

    imported = 0
    aliases = 0
    missing_categories = set()

    # Cache category IDs
    category_map = {}

    for category in repo.get_categories():
        category_map[category[1].lower()] = category[0]

    for display_name, info in INGREDIENTS.items():

        category_name = info.get("category", "Other")

        category_id = category_map.get(category_name.lower())

        if category_id is None:
            repo.add_category(category_name)
            category = repo.get_category(category_name)
            category_id = category[0]
            category_map[category_name.lower()] = category_id
            missing_categories.add(category_name)

        repo.add_ingredient(
            name=display_name,
            category_id=category_id,
            description=info.get("notes", "")
        )

        ingredient = repo.find_by_name(display_name)

        if ingredient:

            ingredient_id = ingredient[0]

            for alias in info.get("aliases", []):

                alias = alias.strip()

                if not alias:
                    continue

                repo.add_alias(
                    ingredient_id,
                    alias
                )

                aliases += 1

        imported += 1

    print()
    print(f"Imported Ingredients : {imported}")
    print(f"Imported Aliases     : {aliases}")

    if missing_categories:
        print()
        print("New Categories Created:")

        for category in sorted(missing_categories):
            print("  -", category)

    print()
    print("Done.")


if __name__ == "__main__":
    main()
