from etsy_models.listing import Listing


class MockProvider:

    def search(self, keyword):

        return [

            Listing(
                listing_id="1001",
                title="Goat Milk Soap",
                price=6.00,
                shop="TheSamuelStore",
                rating=4.9,
                review_count=521,
                image_url="",
                listing_url="https://etsy.com/listing/1001"
            ),

            Listing(
                listing_id="1002",
                title="Grass Fed Tallow Soap",
                price=8.95,
                shop="AuntieMamas",
                rating=4.8,
                review_count=318,
                image_url="",
                listing_url="https://etsy.com/listing/1002"
            ),

            Listing(
                listing_id="1003",
                title="Lavender Handmade Soap",
                price=7.25,
                shop="SoapStudio",
                rating=4.7,
                review_count=210,
                image_url="",
                listing_url="https://etsy.com/listing/1003"
            ),


            Listing(
                listing_id="1004",
                title="Silicone Soap Mold",
                price=18.99,
                shop="SoapSupplyStore",
                rating=4.9,
                review_count=150,
                image_url="",
                listing_url="https://etsy.com/listing/1004"
            ),


        ]


