import logging

from database.database import DATABASE
from database.shop_repository import ShopRepository
from parsers.shop_page_parser import EtsyShopPageParser
from providers.scrapedo import ScrapeDoProvider


logger = logging.getLogger(__name__)


class ShopIntelligenceService:
    """
    Controlled updater for Etsy shop-level intelligence.

    One call updates one shop. A later UI layer can decide which
    shops to send here and how many to process in a batch.
    """

    def __init__(
        self,
        repository=None,
        provider=None,
        parser=None,
    ):
        self.repository = (
            repository
            or ShopRepository(DATABASE)
        )

        self.provider = (
            provider
            or ScrapeDoProvider()
        )

        self.parser = (
            parser
            or EtsyShopPageParser()
        )

    def update_shop(
        self,
        shop_url: str,
    ) -> dict:
        """
        Fetch, parse, and save one Etsy shop.

        Returns a dictionary containing:
            shop
            previous
            signals
        """

        shop_url = str(
            shop_url or ""
        ).strip()

        if not shop_url:
            raise ValueError(
                "update_shop(): shop_url is required"
            )

        if "/shop/" not in shop_url:
            raise ValueError(
                f"Not an Etsy shop URL: {shop_url}"
            )

        logger.info(
            "Shop intelligence update START: %s",
            shop_url,
        )

        # ---------------------------------------------------------
        # Get previous record before updating.
        # ---------------------------------------------------------
        from urllib.parse import urlparse

        parsed = urlparse(shop_url)
        path_parts = [
            part
            for part in parsed.path.split("/")
            if part
        ]

        shop_name_hint = (
            path_parts[1]
            if len(path_parts) >= 2
            and path_parts[0].lower() == "shop"
            else ""
        )

        previous = None

        if shop_name_hint:
            previous = self.repository.get_shop_by_name(
                shop_name_hint
            )

        # ---------------------------------------------------------
        # Fetch shop page through ScrapeDo.
        # ---------------------------------------------------------
        html = self.provider.get(
            shop_url,
            headers={
                "User-Agent": (
                    "Mozilla/5.0 "
                    "(Windows NT 10.0; Win64; x64) "
                    "AppleWebKit/537.36 "
                    "(KHTML, like Gecko) "
                    "Chrome/151.0 Safari/537.36"
                ),
                "Accept-Language": (
                    "en-US,en;q=0.9"
                ),
            },
            session_id="shop_intelligence",
        )

        if not html:
            raise RuntimeError(
                "ScrapeDo returned no HTML "
                f"for {shop_url}"
            )

        # ---------------------------------------------------------
        # Parse verified shop-level fields.
        # ---------------------------------------------------------
        shop_data = self.parser.parse(html)

        if not shop_data:
            raise RuntimeError(
                f"Shop parser returned no data: {shop_url}"
            )

        # Always preserve the actual URL requested.
        if not shop_data.get("shop_url"):
            shop_data["shop_url"] = shop_url

        logger.info(
            "Parsed shop: %s | reviews=%s | rating=%s | "
            "sales=%s | listings=%s",
            shop_data.get("shop_name"),
            shop_data.get("shop_review_count"),
            shop_data.get("shop_rating"),
            shop_data.get("sales_count"),
            shop_data.get("listings_total_count"),
        )

        # ---------------------------------------------------------
        # Save current state + historical observation.
        # ---------------------------------------------------------
        self.repository.save_shop_snapshot(
            shop_data
        )

        # ---------------------------------------------------------
        # Read the saved current record and calculate signals.
        # ---------------------------------------------------------
        shop_id = shop_data.get("shop_id")

        current = None
        signals = {
            "direction": "insufficient_data",
            "current": {},
            "periods": {},
        }

        if shop_id:
            current = self.repository.get_shop(
                str(shop_id)
            )

            signals = self.repository.get_shop_signals(
                str(shop_id)
            )

        logger.info(
            "Shop intelligence update END: %s | direction=%s",
            shop_data.get("shop_name"),
            signals.get("direction"),
        )

        return {
            "shop": current,
            "previous": previous,
            "signals": signals,
        }

    def update_shop_by_name(
        self,
        shop_name: str,
    ) -> dict:
        """
        Update a shop already stored in the shops table.
        """

        shop = self.repository.get_shop_by_name(
            shop_name
        )

        if shop is None:
            raise ValueError(
                f"Shop is not being tracked yet: {shop_name}"
            )

        shop_url = shop["shop_url"]

        if not shop_url:
            raise ValueError(
                f"Shop has no stored URL: {shop_name}"
            )

        return self.update_shop(
            shop_url
        )