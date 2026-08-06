import logging
import time
import traceback
import urllib.parse

import requests

from config import SCRAPE_DO_TOKEN
from ui.debug.debug_manager import DebugManager

logger = logging.getLogger(__name__)

class ScrapeDoProvider:

    BASE_URL = "https://api.scrape.do/"

    def __init__(self):
        self.health_status = "Unknown"
        self.last_error = None
        self.credits = "N/A"
        self.session_active = False

    def get_health(self):
        return self.health_status

    def get(self, target_url, headers=None, session_id=None):
        logger.info(f"DEBUG: Entering ScrapeDoProvider.get(url={target_url})")
        
        http_tracker = DebugManager.instance().http()
        req_id = f"GET_{time.time()}_{target_url[:50]}"
        http_tracker.request_started(req_id, target_url, method="GET")
        
        # Session validation
        if session_id and not self.session_active:
             # If we intended to have an active session but don't, we should ideally check it
             pass

        try:
            encoded = urllib.parse.quote(target_url, safe="")
            request_url = (
                f"{self.BASE_URL}"
                f"?token={SCRAPE_DO_TOKEN}"
                f"&url={encoded}"
                f"&super=true"
            )
            if headers:
                request_url += "&customHeaders=true"
                
            if session_id:
                request_url += f"&session={session_id}"
                
            logger.info(f"DEBUG: Before requests.get('{request_url}')")
            response = requests.get(request_url, headers=headers, timeout=60)
            http_tracker.request_finished(req_id, response.status_code)
            
            # Update health and credits
            self.health_status = "Healthy" if response.status_code == 200 else f"Error {response.status_code}"
            if "x-scrape-do-remaining-credits" in response.headers:
                self.credits = response.headers["x-scrape-do-remaining-credits"]

            logger.info(f"DEBUG: After requests.get. Status: {response.status_code}")
            print("HTTP Status:", response.status_code)
            return response.text
        except Exception as e:
            http_tracker.request_finished(req_id, "Error")
            self.health_status = "Unhealthy"
            self.last_error = str(e)
            logger.error(f"DEBUG: Exception in ScrapeDoProvider.get: {e}")
            logger.error(traceback.format_exc())
            raise

    def post(self, target_url, json_data, headers=None, session_id=None):
        logger.info(f"DEBUG: Entering ScrapeDoProvider.post(url={target_url})")
        
        http_tracker = DebugManager.instance().http()
        req_id = f"POST_{time.time()}_{target_url[:50]}"
        http_tracker.request_started(req_id, target_url, method="POST")
        
        try:
            encoded = urllib.parse.quote(target_url, safe="")
            request_url = (
                f"{self.BASE_URL}"
                f"?token={SCRAPE_DO_TOKEN}"
                f"&url={encoded}"
                f"&super=true"
                f"&customHeaders=true"
            )
            if session_id:
                request_url += f"&session={session_id}"
            
            # Scrape.do requires custom headers to be passed in the request headers
            # if customHeaders=true is set.
            final_headers = headers or {}
            
            logger.info(f"DEBUG: Before requests.post('{request_url}')")
            response = requests.post(request_url, json=json_data, headers=final_headers, timeout=60)
            http_tracker.request_finished(req_id, response.status_code)
            logger.info(f"DEBUG: After requests.post. Status: {response.status_code}")
            print("POST HTTP Status:", response.status_code)
            
            if response.status_code == 200:
                try:
                    logger.debug("Parsing JSON response")
                    res = response.json()
                    logger.debug("JSON parsed successfully")
                    return res
                except Exception as e:
                    logger.error(f"DEBUG: Failed to parse JSON response: {e}")
                    print(f"Failed to parse JSON response: {e}")
                    print(f"Response text: {response.text[:500]}")
                    return None
            else:
                logger.warning(f"DEBUG: Error Response Status: {response.status_code}")
                print(f"Error Response: {response.text[:500]}")
            return None
        except Exception as e:
            http_tracker.request_finished(req_id, "Error")
            logger.error(f"DEBUG: Exception in ScrapeDoProvider.post: {e}")
            logger.error(traceback.format_exc())
            raise

       # response = requests.get(request_url, timeout=60)

        #print("HTTP Status:", response.status_code)

        #return response.text
