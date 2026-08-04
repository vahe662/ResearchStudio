# Suppliers Help

## Purpose
The Suppliers page manages the external product sources supported by Research Studio. It allows you to define how the application interacts with various ingredient and material suppliers through generic extraction rules.

## General Settings
- **Supplier Name**: The display name of the supplier.
- **Search URL Template**: The URL used to perform searches on the supplier's website. Use `{query}` as a placeholder for the search term.
- **Product URL Pattern**: A regular expression or template to identify or construct direct product links.
- **Enabled**: Toggle whether this supplier should be included in automated crawls.

## Extraction Rules (Selectors)
These are CSS selectors used to identify data elements on the supplier's website:
- **Title Selector**: Locates the product name.
- **Price Selector**: Locates the selling price.
- **Description Selector**: Locates the product description.
- **Image Selector**: Locates the main product image.
- **SKU Selector**: Locates the unique stock keeping unit.
- **Ingredient Selector**: Locates specific ingredient/INCI information.
- **Pagination Selector**: Identifies the list of page links.
- **Next Page Selector**: Identifies the link to the next result page.

## How to Interpret Health Values
- **Status**: Indicates the overall reliability based on the last test.
- **Response Time**: How fast the supplier's server responds (lower is better).
- **Products Found**: How many items were discovered in the last test crawl.
- **Error Log**: Detailed breakdown of which selectors succeeded or failed.

## Tips for Success
- Use the **Tester** tab frequently when setting up a new supplier to ensure your CSS selectors are accurate.
- If a selector fails, inspect the website's source code in a browser to find a more specific CSS class or ID.
- Enable only the suppliers you actively use to keep your database focused and crawling fast.

## Common Mistakes
- **Incorrect URL Template**: Forgetting the `{query}` placeholder in the Search URL.
- **Vague Selectors**: Using selectors that match too many elements (e.g., `div` instead of `.product-title`).
- **Hardcoding Names**: Research Studio is designed to be generic; avoid naming extraction rules after specific site features if they might change.
