# Etsy Hydration Engine: Minimal Request Experiment Results

## Summary
The experiment successfully replayed the browser's `SearchPathwaysSpec` (specifically the `listingCards` spec) request and identified the absolute minimum requirements for a successful response.

## Results
- **Baseline Response Size**: 1,074,157 bytes (Full HTML fragments for all requested listings).
- **Minimum Requirements (Success Status)**: Only 3 fields are strictly required for the API to return a 200 OK.
- **Minimum Requirements (Full Content)**: Several headers and cookies are required to avoid "content thinning" (where Etsy returns a partial response).

### 1. Mandatory Fields (Status 400 if missing)
| Field | Type | Importance |
|-------|------|------------|
| `content-type: application/json` | Header | Required for parsing POST body |
| `x-csrf-token` | Header | Security validation |
| `uaid` | Cookie | Session identification |

### 2. Content-Critical Fields (Response size drops if missing)
If these are removed, the response still returns 200 OK, but the size drops from ~1.07MB to ~0.72MB, indicating missing listing data or simplified fragments.

| Field | Type | Impact of Removal |
|-------|------|-------------------|
| `user-agent` | Header | Size drops to 723KB |
| `x-requested-with: XMLHttpRequest` | Header | Size drops to 723KB |
| `datadome` | Cookie | Essential for bot-detection bypass |

### 3. Optional Fields (No impact on size/status)
Most other headers and cookies captured by the browser were found to be optional for this specific endpoint:
- **Optional Headers**: `accept`, `accept-language`, `dnt`, `sec-ch-ua-*`, `sec-fetch-*`, `x-page-guid`, etc.
- **Optional Cookies**: `_ga`, `_fbp`, `user_prefs`, `search_history_v2`, `cg_newness`, etc.

## Final Minimal Recommended Request
To ensure full data extraction in the application, the following minimal set should be used:

### Headers
```json
{
  "content-type": "application/json",
  "user-agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
  "x-csrf-token": "[CAPTURED_TOKEN]",
  "x-requested-with": "XMLHttpRequest",
  "origin": "https://www.etsy.com",
  "referer": "https://www.etsy.com/search?q=[QUERY]"
}
```

### Cookies
```json
{
  "uaid": "[CAPTURED_UAID]",
  "datadome": "[CAPTURED_DATADOME]"
}
```

## Conclusion
The application's previous failures were likely caused by a missing or invalid `uaid` cookie or an incorrect `x-csrf-token`. Replaying the exact browser session works perfectly, proving that TLS fingerprinting (at least for a few requests) is not the primary blocker; rather, it is the consistency of the session state across cookies and headers.
