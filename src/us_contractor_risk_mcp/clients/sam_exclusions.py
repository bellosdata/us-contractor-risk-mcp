"""Official SAM.gov Federal Exclusions API v4 client (requires free SAM_API_KEY)."""

import httpx

from us_contractor_risk_mcp.models import SamExclusionSummary


class SamExclusionsClient:
    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://api.sam.gov/entity-information/v4",
        timeout: float = 20.0,
    ) -> None:
        self.api_key = api_key.strip()
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=timeout,
            headers={"User-Agent": "BellosData-US-Contractor-Risk-MCP/0.1.0"},
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    @property
    def is_configured(self) -> bool:
        return bool(self.api_key)

    async def search_active_exclusions(
        self,
        *,
        name: str,
        uei: str | None = None,
    ) -> list[SamExclusionSummary]:
        if not self.api_key:
            return []
        params: dict[str, str] = {
            "api_key": self.api_key,
            "q": uei.strip() if uei else name.strip(),
            "includeSections": "exclusionIdentification,exclusionDetails",
        }
        resp = await self._client.get("/exclusions", params=params)
        resp.raise_for_status()
        data = resp.json()
        rows = data.get("results") or []
        out: list[SamExclusionSummary] = []
        for row in rows[:10]:
            ident = row.get("exclusionIdentification") or {}
            details = row.get("exclusionDetails") or {}
            term = str(details.get("terminationDate") or "").strip()
            out.append(
                SamExclusionSummary(
                    name=str(ident.get("name") or row.get("name") or name).strip(),
                    uei=ident.get("ueiSAM") or uei,
                    exclusion_type=details.get("exclusionType") or row.get("exclusionType"),
                    excluding_agency=details.get("excludingAgencyName") or row.get("excludingAgencyName"),
                    active_date=details.get("activeDate") or row.get("activeDate"),
                    termination_date=term or None,
                )
            )
        return out
