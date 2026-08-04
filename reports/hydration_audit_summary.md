
### Etsy Search Hydration Audit - Final Report

#### 1. JSON Structure of `debug/bespoke_response.json`
The complete JSON structure for a Bespoke API response (captured from `SearchPathwaysSpec`) follows this format:
```json
{
  "render_aborted": false,
  "abort_render_data": [],
  "output": [
    {
      "spec_name": "Etsy\\Modules\\Search\\Pathways\\ApiSpecs\\SearchPathwaysSpec",
      "html": "...", 
      "js_data": { ... }
    }
  ],
  "jsData": {
    "additional_perf_timings": []
  },
  "jsFiles": [],
  "cssFiles": [],
  "eventData": [],
  "jsFeatures": [],
  "abAttributes": {
    "xplat.runtime_config_service.ramp": ["on", "x", "b4354c"],
    "fastly.cdn_experiment_framework_aa": ["on", "m", "79b68d"],
    "persistent_experiment.q3_2026": ["on", "w", "aba8f0"],
    "builda_scss": ["sasquatch", "x", "96bd82"]
  }
}
```

#### 2. Hydrated HTML Fragments
The field that contains the hydrated HTML fragments is **`output`**. Inside this array, the object with `spec_name: "Etsy\\Modules\\Search\\Pathways\\ApiSpecs\\SearchPathwaysSpec"` contains an `html` property with the raw HTML for the listing cards.

#### 3. Listing Count and Extraction
- **Count**: The `SearchPathwaysSpec` in `page1_raw.html` identified **38 IDs** for hydration.
- **Example Extraction (ID 1002382693)**:
  - **Listing ID**: `1002382693`
  - **Title**: `Handmade Goats Milk Soap, Artisan Cold Process Soap...`
  - **Price**: `$13.29`
  - **Shop**: `DossierDesign`
  - **Rating**: `4.9` (Extracted from `aria-label`)
  - **Review Count**: `3,400+` (Extracted from rating span)
  - **Favorites**: Identified as an action item (`data-favorite-label="Add to Favorites"`) but the numeric count is typically not rendered in the search grid card.

#### 4. Comparison and Sufficiency
- **Initial HTML**: Contains **12 server-rendered listings** (IDs include 1406510170, 1522007642, etc.).
- **API Response**: Returns fragments for the **38 "shadow" listings** (totaling 50 listings, including ads).
- **Sufficiency**: The API response alone is **sufficient to reconstruct the listings themselves** (as it provides pre-rendered HTML), but **insufficient to reconstruct the full page** as it lacks the global layout (header, footer, filters) and the 12 listings provided in the initial HTML.

#### 5. Missing Listings and Subsequent Requests
- **Missing Listings**: After the initial HTML (12) and the `SearchPathwaysSpec` hydration (38), the standard 48-item grid is complete.
- **Additional Calls**: Some listings are categorized as **Ads** (`lazy_loaded_ad_ids`). These are often retrieved in the same Bespoke call or a parallel `SearchPathwaysAdsSpec` request. If a user continues to scroll, subsequent listings (Page 2, 3...) are retrieved via GraphQL or additional Bespoke requests as the pagination placeholders are reached.
