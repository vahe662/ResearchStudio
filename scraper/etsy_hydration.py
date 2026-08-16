import json
import logging
import re

logger = logging.getLogger(__name__)

class EtsyHydrationScraper:
    # Verified Minimal Headers from verify_minimal_hydration.py
    MINIMAL_HEADERS = {
        "content-type": "application/json",
        "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/150.0.0.0 Safari/537.36 Edg/150.0.0.0",
        "x-requested-with": "XMLHttpRequest",
        "origin": "https://www.etsy.com",
    }

    def __init__(self, provider):
        self.provider = provider
        self.stats = {
            "attempts": 0,
            "successes": 0,
            "failures": 0,
            "retries": 0,
            "session_errors": 0
        }

    def _validate_session(self, html, session_id):
        """Verify that we have a valid session and required tokens."""
        if not html:
            return False, "Empty HTML"
            
        csrf_match = re.search(r'name="csrf_nonce" content="([^"]+)"', html)
        csrf = csrf_match.group(1) if csrf_match else ""
        
        if not csrf:
            return False, "Missing CSRF token"
            
        # Check for common Etsy session indicators if possible
        if "sign-in" in html.lower() and "sign-out" not in html.lower() and False: # Example logic
             pass
             
        return True, csrf

    def hydrate_search_results(self, html, referer_url, session_id=None):
        """
        Extracts SearchPathwaysSpec from search page HTML and fetches hydrated listings
        using the verified listingCards endpoint and payload format.
        Includes session validation, adaptive retries, and statistics.
        """
        self.stats["attempts"] += 1
        
        # 1. Session & CSRF Validation
        is_valid, csrf_or_error = self._validate_session(html, session_id)
        if not is_valid:
            self.stats["session_errors"] += 1
            logger.error(f"Hydration Aborted: Session validation failed - {csrf_or_error}")
            return None
            
        csrf = csrf_or_error

        # 2. Extract Spec Data
        from bs4 import BeautifulSoup
        soup = BeautifulSoup(html, "html.parser")
        spec_data = None
        
        # Try finding in neu-spec-placeholder scripts (usual location)
        scripts = soup.find_all("script", attrs={"data-neu-spec-placeholder-data": "1"})
        for script in scripts:
            content = script.get_text().strip()
            if "SearchPathwaysSpec" in content:
                try:
                    if content.startswith('{') and content.endswith('}'):
                        spec_data = json.loads(content)
                    else:
                        match = re.search(r'({.*SearchPathwaysSpec.*})', content, re.DOTALL)
                        if match:
                            spec_data = json.loads(match.group(1))
                    
                    if spec_data:
                        break
                except (json.JSONDecodeError, Exception):
                    continue
        
        if not spec_data:
            # Fallback to non-greedy regex for unexpected structures
            spec_match = re.search(r'<script[^>]*>({.*?SearchPathwaysSpec.*?})</script>', html, re.DOTALL)
            if spec_match:
                try:
                    spec_data = json.loads(spec_match.group(1))
                except json.JSONDecodeError:
                    pass
            
        if not spec_data:
            self.stats["failures"] += 1
            logger.warning("Could not find SearchPathwaysSpec placeholder data in HTML")
            return None
        
        try:
            full_spec = spec_data
            args = full_spec.get("args", {})
        except Exception:
            self.stats["failures"] += 1
            logger.error("Failed to decode SearchPathwaysSpec JSON")
            return None

        # 3. Construct Verified Payload (listingCards format)
        api_url = "https://www.etsy.com/api/v3/ajax/bespoke/member/neu/specs/listingCards"
        
        params = args.get("params", {})
        search_request_params = {
            "detected_locale": params.get("detected_locale"),
            "locale": params.get("locale"),
            "name_map": params.get("name_map"),
            "parameters": params.get("parameters"),
            "user_id": params.get("user_id")
        }

        listing_ids = args.get("listing_ids", [])
        lc_args = {
            "listing_ids": listing_ids,
            "ad_ids": args.get("ad_ids", []),
            "ads_logging_keys": args.get("ads_logging_keys", []),
            "organic_logging_keys": args.get("organic_logging_keys", []),
            "search_request_params": search_request_params,
            "is_mobile": args.get("is_mobile", False),
            "organic_listings_count": args.get("organic_listings_count", 0),
            "user_favorite_shop_ids": args.get("user_favorite_shop_ids", []),
            "customizable_ads_listing_ids": args.get("customizable_ads_listing_ids", []),
            "customizable_organic_listing_ids": args.get("customizable_organic_listing_ids", []),
            "customizable_ads_logging_keys": args.get("customizable_ads_logging_keys", []),
            "ads_organic_positions": args.get("ads_organic_positions", []),
            "lazy_loaded_dynamic_aspect_ratio": args.get("lazy_loaded_dynamic_aspect_ratio"),
            "req_id": args.get("req_id", full_spec.get("req_id")),
            "seller_handmade_module_data": args.get("seller_handmade_module_data", []),
            "sync_listing_card_count": args.get("sync_listing_card_count", len(listing_ids) or 48)
        }

        post_payload = {
            "log_performance_metrics": True,
            "specs": {
                "listingCards": [
                    "Search2_ApiSpecs_LazyListingCards",
                    lc_args
                ]
            },
            "view_data_event_name": "search_lazy_loaded_cards_specview_rendered",
            "runtime_analysis": False
        }

        # 4. Prepare Headers
        headers = self.MINIMAL_HEADERS.copy()
        headers.update({
            "x-csrf-token": csrf,
            "referer": referer_url
        })

        # 5. Execute via provider with Adaptive Retries
        logger.info(
            f"Executing verified hydration request for "
            f"{len(lc_args['listing_ids'])} listings"
        )
        self._capture_request(api_url, post_payload, headers)

        import time
        max_retries = 3
        try:
            for retry in range(max_retries + 1):
                try:
                    if retry > 0:
                        self.stats["retries"] += 1
                        wait = 2 ** retry
                        logger.info(
                            f"Retrying hydration ({retry}/{max_retries}) "
                            f"after {wait}s..."
                        )
                        time.sleep(wait)

                    response = self.provider.post(
                        api_url,
                        post_payload,
                        headers=headers,
                        session_id=session_id
                    )

                    if response:
                        self.stats["successes"] += 1
                        return response
                    else:
                        logger.warning(
                            f"Empty response from hydration API (Retry {retry})"
                        )

                except Exception as e:
                    logger.error(
                        f"Hydration request error (Retry {retry}): {e}"
                    )

        except Exception:
            raise

        self.stats["failures"] += 1
        return None
    def _capture_request(self, url, body, headers, suffix=""):
        try:
            import os
            capture_data = {
                "url": url,
                "method": "POST",
                "headers": headers,
                "body": body
            }
            os.makedirs("debug", exist_ok=True)
            filename = f"debug/last_app_request{suffix}.json"
            with open(filename, "w", encoding="utf-8") as f:
                json.dump(capture_data, f, indent=2)
            logger.info(f"Captured last app request to {filename}")
        except Exception as e:
            logger.warning(f"Failed to capture request: {e}")
