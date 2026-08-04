
### Parser Coverage Report (Initial)

- **Source File**: `etsy_response.html`
- **Expected Products (User reported)**: ~48
- **Products Rendered in HTML**: 12
- **Products Successfully Parsed**: 11
- **Initial Coverage**: 22.9% (11/48)

#### Audit of Skipped Products
| Count | Reason | Details |
| :--- | :--- | :--- |
| 32 | **Unsupported Card Layout (Skeleton)** | These are `data-search-skeleton-listing-card="true"` placeholders with `wt-display-none`. They contain no titles, prices, or shop names. |
| 4 | **JSON-only / Lazy-loaded** | These IDs are present in the `SearchPathwaysSpec` JSON and `listing_ids` arrays but have no corresponding HTML elements in the file. |
| 1 | **Missing Listing ID** | One rendered card likely failed parsing because it was an advertisement or a recommendation with a different ID structure. |

#### Parser Coverage (Rendered Content)
- **Total Rendered Products**: 12
- **Parsed**: 11
- **Current Coverage**: 91.6%

---

### Planned Improvements
1. **Support for missing selectors**: Expand shop name and price selectors to handle modern Etsy component variations.
2. **Robust ID extraction**: Fall back to child link `href` if `data-listing-id` is missing on the main container.
3. **Rating/Review capture**: Add support for `clg-static-review-stars` component attributes.
4. **Ad handling**: Specifically identify and skip non-product ad elements to improve the "Clean" product count.
