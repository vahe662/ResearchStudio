### Scraper Monitor
#### Purpose
Provides real-time telemetry during the Etsy crawling process.

#### Metrics
- **Success Rate**: Percentage of successful downloads.
- **Requests Per Minute (RPM)**: Speed of the crawler.
- **Remaining Queue**: How many listings are left to process.

#### Interpretation
Low 'Success Rate' might indicate that Etsy is blocking requests or the network is unstable.

#### Practical Examples
Check 'Elapsed Time' and 'Average Download Time' to estimate when a crawl will finish.

#### Business Tips
Adjust your crawl frequency if you see high failure rates during peak hours.

#### Common Mistakes
Closing the application while a crawl is active, which can lead to database locks.
