---
name: us-contractor-risk-check
description: Vet any US subcontractor or federal contractor across EPA ECHO environmental compliance, USAspending.gov federal awards, SAM.gov debarments, and DOL OSHA inspections into a deterministic 0-100 risk verdict.
---

# US Subcontractor & Federal Contractor Risk Check

1. Call `vet_us_contractor` with the company's legal/trading name (plus 2-letter US `state` code or `uei` if known).
2. Never recalculate the risk score in prose — always cite the server's deterministic `risk_score` (`0-100`), `risk_band`, `trigger_flags`, and `checked_at_utc`.
3. Present an executive summary highlighting:
   - **Verdict & Risk Score** (`LOW` / `MODERATE` / `HIGH` / `CRITICAL`)
   - **Federal Standing:** UEI, federal award volume (USAspending.gov), and any active SAM.gov debarments
   - **EPA Environmental History:** Significant Non-Compliance (SNC) facilities, formal actions, and 5-year USD penalties
   - **OSHA Safety History:** Serious/willful workplace safety violations and penalties
   - **Caveats:** Surface any `warnings` verbatim (e.g., if optional SAM or DOL keys were omitted).
