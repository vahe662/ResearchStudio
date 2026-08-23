import json
import logging
import re
from bs4 import BeautifulSoup


logger = logging.getLogger(__name__)


class EtsyShopPageParser:
    """Parse shop-level information from an Etsy shop page."""

    def parse(self, html: str) -> dict | None:
        if not html:
            return None

        soup = BeautifulSoup(html, "html.parser")

        result = {
            "shop_id": None,
            "shop_name": "",
            "shop_url": "",

            "shop_review_count": 0,
            "shop_review_status": "missing",
            "shop_review_source": None,

            "shop_rating": 0.0,
            "shop_rating_status": "missing",
            "shop_rating_source": None,

            "sales_count": 0,
            "sales_status": "missing",
            "sales_source": None,

            "admirers_count": 0,
            "admirers_status": "missing",
            "admirers_source": None,

            "listings_total_count": 0,
            "listings_status": "missing",
            "listings_source": None,
        }

        # ---------------------------------------------------------
        # Track multiple observations so we can detect conflicts.
        # ---------------------------------------------------------
        review_sources = []
        rating_sources = []
        listings_sources = []
        sales_sources = []
        admirers_sources = []

        # ---------------------------------------------------------
        # 1. Schema.org Organization / AggregateRating
        # ---------------------------------------------------------
        for script in soup.select(
                'script[type="application/ld+json"]'
        ):
            raw = script.string or script.get_text()

            if not raw:
                continue

            try:
                data = json.loads(raw)
            except (json.JSONDecodeError, TypeError):
                continue

            items = data if isinstance(data, list) else [data]

            for item in items:
                if not isinstance(item, dict):
                    continue

                if item.get("@type") != "Organization":
                    continue

                result["shop_name"] = (
                        item.get("name")
                        or result["shop_name"]
                )

                result["shop_url"] = (
                        item.get("url")
                        or result["shop_url"]
                )

                aggregate = (
                        item.get("aggregateRating") or {}
                )

                # Rating
                try:
                    rating_value = float(
                        aggregate.get("ratingValue")
                    )

                    if rating_value > 0:
                        rating_sources.append(
                            ("organization", rating_value)
                        )

                except (TypeError, ValueError):
                    pass

                # Reviews
                try:
                    review_value = int(
                        aggregate.get("reviewCount")
                    )

                    if review_value >= 0:
                        review_sources.append(
                            (
                                "organization",
                                review_value,
                            )
                        )

                except (TypeError, ValueError):
                    pass

        # ---------------------------------------------------------
        # 2. Etsy.Context.data
        # ---------------------------------------------------------
        context_pattern = re.compile(
            r"Etsy\.Context\.data\s*=\s*assign"
            r"\([^,]+,\s*(\{.*?\})\);",
            re.DOTALL,
        )

        context_match = context_pattern.search(html)

        if context_match:
            context_text = context_match.group(1)

            try:
                context_data = json.loads(
                    context_text
                )

                shop_id = context_data.get(
                    "shop_id"
                )

                if shop_id is not None:
                    result["shop_id"] = int(
                        shop_id
                    )

                shop_name = context_data.get(
                    "shop_name"
                )

                if shop_name:
                    result["shop_name"] = (
                        shop_name
                    )

                listings_count = context_data.get(
                    "listings_total_count"
                )

                if listings_count is not None:
                    listings_value = int(
                        listings_count
                    )

                    listings_sources.append(
                        (
                            "context",
                            listings_value,
                        )
                    )

                shop_reviews = context_data.get(
                    "shop_reviews_count"
                )

                if shop_reviews is not None:
                    review_value = int(
                        shop_reviews
                    )

                    review_sources.append(
                        (
                            "context",
                            review_value,
                        )
                    )

            except (
                    json.JSONDecodeError,
                    TypeError,
                    ValueError,
            ) as exc:
                logger.warning(
                    "Could not parse Etsy.Context.data: %s",
                    exc,
                )

        # ---------------------------------------------------------
        # 3. Shop home HTML review section
        # ---------------------------------------------------------
        review_section = soup.select_one(
            '[data-appears-component-name='
            '"shop_home_reviews_section"]'
        )

        if review_section:
            event_data = review_section.get(
                "data-appears-event-data",
                "",
            )

            review_match = re.search(
                r'"shop_review_count"\s*:\s*(\d+)',
                event_data,
            )

            if review_match:
                review_value = int(
                    review_match.group(1)
                )

                review_sources.append(
                    (
                        "review_section",
                        review_value,
                    )
                )

            # Visible rating inside the review section.
            rating_tag = review_section.select_one(
                ".wt-text-title-large"
            )

            if rating_tag:
                rating_text = (
                    rating_tag.get_text(
                        " ",
                        strip=True,
                    )
                )

                try:
                    rating_value = float(
                        rating_text
                    )

                    if rating_value > 0:
                        rating_sources.append(
                            (
                                "review_section",
                                rating_value,
                            )
                        )

                except (TypeError, ValueError):
                    pass
         # ---------------------------------------------------------
        # 3b. Explicit "No reviews yet" state
        # ---------------------------------------------------------
        no_reviews_yet = False

        for element in soup.select(
                '[data-highlight="rating"]'
        ):
            text = " ".join(
                element.get_text(
                    " ",
                    strip=True
                ).split()
            )

            if text.lower() == "no reviews yet":
                no_reviews_yet = True
                break

        if no_reviews_yet:
            review_sources.append(
                (
                    "no_reviews_yet",
                    0,
                )
            )

            # A shop with no reviews does not have a rating yet.
            result["shop_rating"] = None
            result["shop_rating_status"] = (
                "not_applicable"
            )
            result["shop_rating_source"] = (
                "no_reviews_yet"
            )
        # ---------------------------------------------------------
        # 4. Visible shop statistics
        # ---------------------------------------------------------
        for link in soup.select(
                "a[href*='/sold']"
        ):
            text = " ".join(
                link.get_text(
                    " ",
                    strip=True,
                ).split()
            )

            match = re.search(
                r"([\d,]+)\s+Sales?",
                text,
                re.IGNORECASE,
            )

            if match:
                sales_value = int(
                    match.group(1).replace(
                        ",",
                        "",
                    )
                )

                sales_sources.append(
                    (
                        "sold_link",
                        sales_value,
                    )
                )

                break
        # ---------------------------------------------------------
        # Sales fallback: Etsy may expose the total sales as
        # plain visible shop text instead of an /sold link.
        # ---------------------------------------------------------
        if not sales_sources:
            for element in soup.select(
                    ".wt-text-body-small"
            ):
                text = " ".join(
                    element.get_text(
                        " ",
                        strip=True
                    ).split()
                )

                match = re.fullmatch(
                    r"([\d,]+)\s+Sales?",
                    text,
                    re.IGNORECASE,
                )

                if match:
                    sales_value = int(
                        match.group(1).replace(
                            ",",
                            "",
                        )
                    )

                    sales_sources.append(
                        (
                            "visible_sales_text",
                            sales_value,
                        )
                    )

                    break


        # ---------------------------------------------------------
        # 5. Resolve review count
        # ---------------------------------------------------------
        if review_sources:
            review_values = {
                value
                for _, value in review_sources
            }

            if len(review_values) == 1:
                source_names = ", ".join(
                    source
                    for source, _ in review_sources
                )

                result["shop_review_count"] = (
                    next(iter(review_values))
                )

                result["shop_review_status"] = (
                    "verified"
                )

                result["shop_review_source"] = (
                    source_names
                )

            else:
                result["shop_review_status"] = (
                    "conflict"
                )

                result["shop_review_source"] = (
                    ", ".join(
                        f"{source}={value}"
                        for source, value
                        in review_sources
                    )
                )

                logger.warning(
                    "Shop review count conflict: %s",
                    review_sources,
                )

        # ---------------------------------------------------------
        # 6. Resolve rating
        # ---------------------------------------------------------
        if rating_sources:
            rating_values = {
                round(value, 4)
                for _, value in rating_sources
            }

            if len(rating_values) == 1:
                source_names = ", ".join(
                    source
                    for source, _ in rating_sources
                )

                result["shop_rating"] = (
                    next(iter(rating_values))
                )

                result["shop_rating_status"] = (
                    "verified"
                )

                result["shop_rating_source"] = (
                    source_names
                )

            else:
                result["shop_rating_status"] = (
                    "conflict"
                )

                result["shop_rating_source"] = (
                    ", ".join(
                        f"{source}={value}"
                        for source, value
                        in rating_sources
                    )
                )

                logger.warning(
                    "Shop rating conflict: %s",
                    rating_sources,
                )

        # ---------------------------------------------------------
        # 7. Resolve listings
        # ---------------------------------------------------------
        if listings_sources:
            listing_values = {
                value
                for _, value in listings_sources
            }

            if len(listing_values) == 1:
                source_names = ", ".join(
                    source
                    for source, _ in listings_sources
                )

                result["listings_total_count"] = (
                    next(iter(listing_values))
                )

                result["listings_status"] = (
                    "verified"
                )

                result["listings_source"] = (
                    source_names
                )
            else:
                result["listings_status"] = (
                    "conflict"
                )

                result["listings_source"] = (
                    ", ".join(
                        f"{source}={value}"
                        for source, value
                        in listings_sources
                    )
                )

        # ---------------------------------------------------------
        # 8. Resolve sales
        # ---------------------------------------------------------
        if sales_sources:
            sales_values = {
                value
                for _, value in sales_sources
            }

            if len(sales_values) == 1:
                source_names = ", ".join(
                    source
                    for source, _ in sales_sources
                )

                result["sales_count"] = (
                    next(iter(sales_values))
                )

                result["sales_status"] = (
                    "verified"
                )

                result["sales_source"] = (
                    source_names
                )
            else:
                result["sales_status"] = (
                    "conflict"
                )

                result["sales_source"] = (
                    ", ".join(
                        f"{source}={value}"
                        for source, value
                        in sales_sources
                    )
                )

        # ---------------------------------------------------------
        # 9. Resolve admirers
        # ---------------------------------------------------------
        if admirers_sources:
            admirers_values = {
                value
                for _, value in admirers_sources
            }

            if len(admirers_values) == 1:
                source_names = ", ".join(
                    source
                    for source, _ in admirers_sources
                )

                result["admirers_count"] = (
                    next(iter(admirers_values))
                )

                result["admirers_status"] = (
                    "verified"
                )

                result["admirers_source"] = (
                    source_names
                )
            else:
                result["admirers_status"] = (
                    "conflict"
                )

                result["admirers_source"] = (
                    ", ".join(
                        f"{source}={value}"
                        for source, value
                        in admirers_sources
                    )
                )

        # ---------------------------------------------------------
        # 10. Final validation
        # ---------------------------------------------------------
        if not result["shop_name"]:
            logger.warning(
                "EtsyShopPageParser: "
                "shop name not found"
            )

        if result["shop_review_status"] == "missing":
            logger.warning(
                "EtsyShopPageParser: "
                "shop review count not found"
            )

        if result["shop_rating_status"] == "missing":
            logger.warning(
                "EtsyShopPageParser: "
                "shop rating not found"
            )

        if result["sales_status"] == "missing":
            logger.warning(
                "EtsyShopPageParser: "
                "sales count not found"
            )

        if result["listings_status"] == "missing":
            logger.warning(
                "EtsyShopPageParser: "
                "listings count not found"
            )

        logger.info(
            "Parsed shop %r: id=%r "
            "reviews=%r [%s] "
            "rating=%r [%s] "
            "sales=%r [%s] "
            "admirers=%r [%s] "
            "listings=%r [%s]",
            result["shop_name"],
            result["shop_id"],
            result["shop_review_count"],
            result["shop_review_status"],
            result["shop_rating"],
            result["shop_rating_status"],
            result["sales_count"],
            result["sales_status"],
            result["admirers_count"],
            result["admirers_status"],
            result["listings_total_count"],
            result["listings_status"],
        )

        return result