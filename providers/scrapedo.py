import requests
import urllib.parse

from config import SCRAPE_DO_TOKEN


class ScrapeDoProvider:

    BASE_URL = "https://api.scrape.do/"

    def get(self, target_url):

        encoded = urllib.parse.quote(target_url, safe="")

        request_url = (
            f"{self.BASE_URL}"
            f"?token={SCRAPE_DO_TOKEN}"
            f"&url={encoded}"
            f"&super=true"
        )
        response = requests.get(request_url, timeout=60)

        print("HTTP Status:", response.status_code)

        with open("etsy_response.html", "w", encoding="utf-8") as f:
            f.write(response.text)

        return response.text

       # response = requests.get(request_url, timeout=60)

        #print("HTTP Status:", response.status_code)

        #return response.text