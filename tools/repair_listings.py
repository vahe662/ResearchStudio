import json
import logging
import os
import sys


BASE_DIR = os.path.dirname(
    os.path.dirname(
        os.path.abspath(__file__)
    )
)

if BASE_DIR not in sys.path:
    sys.path.append(BASE_DIR)


from database.database import DATABASE
from database.listing_repository import ListingRepository
from services.etsy_service import EtsyService
from workers.listing_loader import ListingLoader


logger = logging.getLogger(__name__)


FAILURE_FILE = os.path.join(
    BASE_DIR,
    "data",
    "listing_repair_failures.json",
)


class ListingRepairTool:
    """
    Rehydrate listings that clearly appear to be unhydrated.

    A listing is considered unhydrated when both title and shop are blank.
    A rating or review count of zero alone is valid Etsy data and does not
    make a listing incomplete.

    Failed listing IDs are recorded in a JSON file so repeated repair runs
    do not continually retry the same known failures.
    """

    def __init__(self, repository, service):
        self.repository = repository
        self.service = service

    def _load_failures(self):
        if not os.path.exists(FAILURE_FILE):
            return {}

        try:
            with open(
                FAILURE_FILE,
                "r",
                encoding="utf-8",
            ) as f:
                data = json.load(f)

            if not isinstance(data, dict):
                logger.warning(
                    "Failure file does not contain a JSON object. "
                    "Starting with an empty failure list."
                )
                return {}

            return data

        except Exception as e:
            logger.warning(
                "Could not read failure file %s: %s",
                FAILURE_FILE,
                e,
            )
            return {}

    def _save_failures(self, failures):
        temp_file = FAILURE_FILE + ".tmp"

        with open(
            temp_file,
            "w",
            encoding="utf-8",
        ) as f:
            json.dump(
                failures,
                f,
                indent=2,
                ensure_ascii=False,
            )

        os.replace(
            temp_file,
            FAILURE_FILE,
        )

    def _record_failure(
        self,
        listing_id,
        reason=None,
    ):
        failures = self._load_failures()

        listing_id = str(listing_id)

        existing = failures.get(
            listing_id,
            {},
        )

        failures[listing_id] = {
            "listing_id": listing_id,
            "reason": reason,
            "attempts": int(
                existing.get("attempts", 0)
            ) + 1,
        }

        self._save_failures(failures)

    def _get_failed_ids(self):
        failures = self._load_failures()
        return {
            str(listing_id)
            for listing_id in failures.keys()
        }

    def _get_incomplete_ids(
        self,
        limit=None,
    ):
        cursor = self.repository.connection.cursor()

        failed_ids = self._get_failed_ids()

        query = """
            SELECT listing_id
            FROM listings
            WHERE (
                    title IS NULL
                    OR trim(title) = ''
                  )
              AND (
                    shop IS NULL
                    OR trim(shop) = ''
                  )
        """

        parameters = []

        if failed_ids:
            placeholders = ",".join(
                "?" for _ in failed_ids
            )

            query += (
                f" AND listing_id NOT IN "
                f"({placeholders})"
            )

            parameters.extend(
                sorted(failed_ids)
            )

        query += """
            ORDER BY last_updated ASC
        """

        if limit is not None:
            query += " LIMIT ?"
            parameters.append(
                int(limit)
            )

        cursor.execute(
            query,
            parameters,
        )

        return [
            row[0]
            for row in cursor.fetchall()
        ]

    def repair_batch(
        self,
        batch_size=10,
    ):
        ids = self._get_incomplete_ids(
            limit=batch_size
        )

        if not ids:
            logger.info(
                "No unhydrated listings available "
                "for repair."
            )

            return {
                "processed": 0,
                "successful": 0,
                "failed": 0,
                "skipped_known_failures": len(
                    self._get_failed_ids()
                ),
            }

        listings = []

        for listing_id in ids:
            listing = (
                self.repository
                .get_by_listing_id(
                    listing_id
                )
            )

            if listing is None:
                logger.warning(
                    "Listing %s was not found.",
                    listing_id,
                )

                self._record_failure(
                    listing_id,
                    "Listing not found in database",
                )

                continue

            listings.append(listing)

        if not listings:
            return {
                "processed": 0,
                "successful": 0,
                "failed": 0,
                "skipped_known_failures": len(
                    self._get_failed_ids()
                ),
            }

        logger.info(
            "Starting repair batch with %d listings.",
            len(listings),
        )

        loader = ListingLoader(
            self.service,
            listings,
            keyword="repair",
            search_stats={},
        )

        loader.run()

        successful = loader.stats.get(
            "succeeded",
            0,
        )

        failed = loader.stats.get(
            "failed",
            0,
        )

        # Identify listings that are still unhydrated
        # after the loader finishes.
        newly_failed = []

        for listing in listings:
            current = (
                self.repository
                .get_by_listing_id(
                    listing.listing_id
                )
            )

            if (
                current is None
                or not current.title
                or not current.shop
            ):
                newly_failed.append(
                    str(listing.listing_id)
                )

        for listing_id in newly_failed:
            self._record_failure(
                listing_id,
                "Hydration did not produce title/shop",
            )

        logger.info(
            "Repair batch finished: "
            "processed=%d successful=%d failed=%d",
            len(listings),
            successful,
            failed,
        )

        return {
            "processed": len(listings),
            "successful": successful,
            "failed": failed,
            "skipped_known_failures": len(
                self._get_failed_ids()
            ),
        }


def main():
    logging.basicConfig(
        level=logging.INFO,
        format=(
            "%(asctime)s - "
            "%(name)s - "
            "%(levelname)s - "
            "%(message)s"
        ),
    )

    repository = ListingRepository(
        DATABASE
    )

    service = EtsyService()

    try:
        tool = ListingRepairTool(
            repository,
            service,
        )

        result = tool.repair_batch(
            batch_size=25,
        )

        print()
        print(
            "========== REPAIR BATCH COMPLETE =========="
        )

        print(
            "Processed:",
            result["processed"],
        )

        print(
            "Successful:",
            result["successful"],
        )

        print(
            "Failed:",
            result["failed"],
        )

        print(
            "Known failures skipped:",
            result["skipped_known_failures"],
        )

        print(
            "Failure file:",
            FAILURE_FILE,
        )

        print(
            "============================================"
        )

    finally:
        repository.close()


if __name__ == "__main__":
    main()