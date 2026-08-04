from database.ingredient_repository import IngredientRepository
from database.supplier_repository import SupplierRepository


class ProductImportService:

    def __init__(self):
        self.ingredients = IngredientRepository()
        self.suppliers = SupplierRepository()

    def import_product(self, product):

        print("=" * 60)
        print("IMPORT PRODUCT")
        print("=" * 60)

        print(product.name)

        # ----------------------------------------------------
        # 1. Make sure supplier exists
        # ----------------------------------------------------

        supplier = self.suppliers.get_supplier(product.supplier)

        if supplier is None:

            print("Creating supplier...")

            self.suppliers.add_supplier(product.supplier)

            supplier = self.suppliers.get_supplier(product.supplier)

        print("Supplier:", supplier)

        # ----------------------------------------------------
        # 2. Check ingredient
        # ----------------------------------------------------

        ingredient = self.ingredients.find_by_name(product.name)

        if ingredient is None:

            print("Creating ingredient...")

            self.ingredients.add_ingredient(
                name=product.name,
                inci_name=product.inci,
                description=product.description
            )

            ingredient = self.ingredients.find_by_name(product.name)

        print("Ingredient:", ingredient)

        print("=" * 60)

        return supplier, ingredient
