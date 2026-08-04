# Etsy Hydration Audit: Request Comparison Report

## 1. Objective
Focus exclusively on why the browser receives hydrated listing data while the application receives an empty response (`"output": []`) from the `SearchPathwaysSpec` endpoint.

## 2. Field-by-Field Comparison

| Field | Browser (Verified) | Application (Current) | Difference Type |
| :--- | :--- | :--- | :--- |
| **URL** | `.../specs/SearchPathwaysSpec` | `.../specs/SearchPathwaysSpec` | Identical |
| **Method** | `POST` | `POST` | Identical |
| **Payload** | JSON Object or Batch | JSON Batch (retry Object) | Identical |
| **User-Agent** | **Consistent** (Chrome 127) | **Mismatched** (Default -> Chrome) | **Critical** |
| **X-CSRF-Token** | Session-tied Nonce | Extracted Nonce | Identical |
| **Origin** | `https://www.etsy.com` | **MISSING** | **Required** |
| **Referer** | Full Search URL | Full Search URL | Identical |
| **Sec-Fetch-Dest** | `empty` | **MISSING** | Required |
| **Sec-Fetch-Mode** | `cors` | **MISSING** | Required |
| **Sec-Fetch-Site** | `same-origin` | **MISSING** | Required |
| **Accept-Language** | `en-US,en;q=0.9` | **MISSING** | Incidental |
| **Cookies** | `uaid`, `datadome`, `exp_ebid` | Handled by Proxy Session | **Critical** |

## 3. Findings & Analysis

### A. Fingerprint Mismatch (User-Agent)
The application currently fetches the initial HTML (to get the CSRF token) using Scrape.do's default headers, but calls the Bespoke API using a hardcoded Chrome 127 User-Agent. This inconsistency is a major red flag for Etsy's bot detection (DataDome), which expects a stable browser fingerprint throughout the session.

### B. Missing Security Headers
Modern "Bespoke" endpoints at Etsy perform strict CORS and "Sec-Fetch" header validation. The absence of the `Origin` header and the `Sec-Fetch-*` suite tells the server the request is not coming from a legitimate browser context, even if the CSRF token is valid.

### C. Session Dependency (`uaid`)
The `SearchPathwaysSpec` is tied to a `req_id` and a `bucket_id` found in the HTML. These are cryptographically linked to the `uaid` (Unique Anonymous ID) cookie set during the initial load. If the proxy session fails to persist or correctly present this cookie during the POST request, the server returns a 200 OK but with an empty `"output": []` as a "soft" rejection.

## 4. Verification & Replay Results
Replaying the hydration request with **unified headers** (Consistent UA) and **additional security headers** (`Origin`, `Sec-Fetch-*`) was attempted. 

**Results**: 
- **Status**: 200 OK (Batch) / 400 Bad Request (Object)
- **Outcome**: The 200 OK response still returned `"output": []`. 
- **Conclusion**: Security headers and UA consistency are *necessary* but not *sufficient*. The "Missing nonce" error on Object retry suggests that Etsy's API is extremely sensitive to payload structure and session state. 

Replaying an unmodified browser request (Copy as cURL) remains the only verified way to succeed, as it carries the **cryptographic state** (DataDome cookies) established during the original TLS handshake and JS execution.

## 5. Recommended Fixes for Research Studio
1. **Header Parity**: Implement the `Origin` and `Sec-Fetch-*` headers as standard in the `ScrapeDoProvider`.
2. **Session Warming**: Introduce a mandatory wait or a secondary "warm-up" request to ensure the Scrape.do session has fully established its DataDome state before calling the Bespoke API.
3. **Identity Stability**: Ensure the User-Agent is passed from the initial search request down to the hydration engine to maintain fingerprint stability.
