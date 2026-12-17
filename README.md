# BellosData US Contractor Safety, Environmental & Federal Debarment Risk MCP Server

Cross-joined US subcontractor and federal contractor due diligence for **Claude, ChatGPT, Gemini, and Cursor** — powered by official US federal open APIs (**EPA ECHO**, **USAspending.gov**, **SAM.gov Exclusions**, and **DOL OSHA Enforcement**) with a deterministic **0–100 Risk Score**.

## Works Out of the Box With Zero API Keys
- **EPA ECHO** & **USAspending.gov** work immediately with **zero API keys**.
- Add optional free official keys (`SAM_API_KEY` from `sam.gov`, `DOL_API_KEY` from `dataportal.dol.gov`) to unlock live federal debarment exclusions and OSHA workplace safety inspection feeds.

## Available MCP Tools
1. **`vet_us_contractor`** — Cross-joins EPA ECHO, USAspending.gov, SAM.gov Exclusions, and DOL OSHA for a single US contractor into a deterministic 0–100 risk score.
2. **`scan_epa_compliance_triggers`** — Scans US facilities in EPA Significant Non-Compliance (SNC) by state/city/ZIP, ranked by 5-year penalties and quarters in non-compliance.
3. **`scan_federal_award_contractors`** — Screens USAspending.gov federal award recipients by keyword + state and cross-joins environmental/debarment risk.
4. **`batch_vet_us_contractors`** — Concurrently vets up to 20 US contractors in one prompt, sorted highest-risk first.

## Local Testing
```powershell
pytest -v
```
