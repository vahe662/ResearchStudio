# Technical Investigation: Etsy Search Hydration and API Endpoints

## 1. Executive Summary
The investigation confirms that Etsy search results employ a hybrid rendering strategy. While the first ~11 listings are delivered as fully rendered HTML within the initial HTTP response, the remaining listings (up to 48 per page) are initially present only as a list of IDs. These IDs are then hydrated asynchronously by a client-side JavaScript process that fetches HTML fragments from a specialized internal API.

---

## 2. Identified Hydration Source
The roadmap for hydration is embedded directly in the raw HTML search page.

- **Component Spec**: `Etsy\\Modules\\Search\\Pathways\\ApiSpecs\\SearchPathwaysSpec`
- **Container**: Found within a `<script type="text/json" data-neu-spec-placeholder-data="1">` tag.
- **Data Extracted**:
    - **Listing IDs**: A JSON array of 38 identifiers (in the analyzed sample).
    - **Request ID**: `req_id` (e.g., `5051fe55-6c52-47e3-a2a1-9386ec6337f3`).
    - **Search Parameters**: Query, pagination, and locale settings used to generate the results.

The 11 server-rendered listings are subsets of this ID list. The remaining 27 listings exist in the DOM as "Skeletons" until hydrated.

---

## 3. The Hydration API (Bespoke API)
The "missing" products are requested via Etsy's **Bespoke API** once the browser's App Shell is active.

### Request Details:
- **URL**: `https://www.etsy.com/api/v3/ajax/bespoke/member/neu/specs/SearchPathwaysSpec` (or a batch endpoint at `/specs/`)
- **Method**: `POST`
- **Content-Type**: `application/x-www-form-urlencoded; charset=UTF-8`
- **Security**:
    - **CSRF**: Requires `X-CSRF-Token` header (extracted from `<meta name="csrf_nonce">`).
    - **Headers**: Requires `X-Requested-With: XMLHttpRequest`.
- **Payload**: Contains the `spec_name` and the `args` found in the HTML's JSON block.
- **Response Format**: `application/json` containing a dictionary of component IDs and their corresponding rendered HTML strings.

---

## 4. Other Observed Endpoints
- **GraphQL**: Not utilized for the primary search result hydration on desktop; however, it is used for user session metadata and recommendations.
- **XHR Search Suggestions**: `/search/suggestions` (Used for the search bar).
- **Batch Metadata**: `/api/v3/ajax/bespoke/member/neu/specs/Search2_ActiveFilters_ApiSpec` (Used for filter updates).

---

## 5. Summary Table

| Feature | Details |
| :--- | :--- |
| **Primary Hydration Endpoint** | `/api/v3/ajax/bespoke/member/neu/specs/` |
| **Request Method** | `POST` |
| **Response Type** | `application/json` (HTML Fragments) |
| **Listing Count** | Hydrates all remaining 27-37 listings for the current page. |
| **Authentication** | Cookie-based Session + CSRF Nonce. |
| **Pagination** | Controlled via `page` parameter in Bespoke `args`. |

---

## 6. Recommendation for Research Studio
Instead of attempting to mimic the complex Bespoke API (which is highly protected by DataDome and requires valid CSRF/Session state), **Research Studio should implement the following "Shadow Parsing" strategy**:

1. **Extract SearchPathwaysSpec**: Parse the `listing_ids` array from the raw HTML `<script>` tag.
2. **Result**: This provides **100% Listing ID coverage** for the current search page with zero additional network requests.
3. **Data Retrieval**: Continue using the existing background worker to fetch full product details (descriptions, ingredients) for each ID found in the list.

This approach is significantly more robust than HTML parsing or API emulation, as it relies on the same source of truth Etsy's own client-side JavaScript uses.
