# SearchPathwaysSpec Data Analysis

## 1. Spec JSON Snippet
```json
{
  "spec_name": "Etsy\\Modules\\Search\\Pathways\\ApiSpecs\\SearchPathwaysSpec",
  "args": {
    "params": {
      "detected_locale": {
        "language": "en-US",
        "currency_code": "USD",
        "region": "US"
      },
      "locale": {
        "language": "en-US",
        "currency_code": "USD",
        "region": "US"
      },
      "name_map": {
        "query": "q",
        "query_type": "qt",
        "results_per_page": "result_count",
        "min_price": "min",
        "max_price": "max"
      },
      "parameters": {
        "q": "handmade shampoo bar",
        "ref": "pagination",
        "instant_download": "false",
        "facet": "",
        "redirect_url": "https://www.etsy.com/search?q=handmade+shampoo+bar&ref=pagination&instant_download=false",
        "placement": "wsg",
        "page_type": "search",
        "request_type": "initial",
        "referrer": null,
        "bucket_id": "jcmt1pPut_6cG0L_osnEHAldH-Xg",
        "user_id": null,
        "filter_distracting_content": true,
        "spell_correction_via_mmx": true,
        "should_pass_user_location_to_thrift": true,
        "result_count": 48
      },
      "user_id": null
    },
    "is_async": false,
    "listing_ids": [
      1340878594,
      1309897827,
      789973097,
      614679041,
      1495940021,
      942001710,
      1838863997,
      1758086285,
      1658623680,
      1886426482,
      1522007642,
      1239889886,
      1738044313,
      4466702317,
      4403875062,
      682102407,
      955934800,
      1105537277,
      1556900336,
      1486224104,
      128034362,
      808903035,
      1797928035,
      1340858050,
      682452427,
      1012857249,
      1739369085,
      748640136,
      1660758401,
      1821263735,
      1739908609,
      727810992,
      1201175028,
      1887800689,
      738691411,
      1406510170,
      736260705,
      1514184705
    ],
    "req_id": "5051fe55-6c52-47e3-a2a1-9386ec6337f3",
    "ranked_attribute_to_values": []
  }
}
```

## 2. Quantitative Data
- **Total Listing IDs**: 38
- **First 10 IDs**: 1340878594, 1309897827, 789973097, 614679041, 1495940021, 942001710, 1838863997, 1758086285, 1658623680, 1886426482
- **Last 10 IDs**: 1660758401, 1821263735, 1739908609, 727810992, 1201175028, 1887800689, 738691411, 1406510170, 736260705, 1514184705

## 3. Field Availability Matrix

| Field | Status | Notes |
| :--- | :--- | :--- |
| **Listing IDs** | **Available** | Complete list of IDs for the current search page. |
| **Position/Order** | **Available** | Implicitly defined by the array index. |
| **Shop IDs** | **Not Available** | No shop identifiers are present in this spec. |
| **Price** | **Not Available** | Only filter/sort parameters (`min_price`) are present. |
| **Rating** | **Not Available** | No quality or review data is provided. |
| **Title** | **Not Available** | No descriptive text for products is provided. |

## 4. Technical Findings
- **Data Gap**: The `SearchPathwaysSpec` acts as a "Hydration Map". It tells the client-side JavaScript exactly which products should occupy the grid, but it does not provide the product data itself.
- **Server vs. Client Rendering**: 
    - The first 11 IDs in the `listing_ids` array match the 11 products that are server-rendered as HTML in the initial response.
    - The remaining 27 IDs are used to fill "Skeleton" placeholders. These are hydrated via a `POST` request to the Bespoke API after the page loads.
- **Shadow Parsing Strategy**: Research Studio can extract the full set of 38 IDs from this spec with zero additional network overhead. This allows the system to acknowledge the existence of all 38 products immediately, even if it has to wait for the background worker to fetch full details for the "Shadow" 27.
