"""Official US Department of Labor (DOL) OSHA Enforcement API v4 client (requires free DOL_API_KEY)."""

import httpx

from us_contractor_risk_mcp.models import OshaInspectionSummary


class DolOshaClient:
    def __init__(
        self,
        api_key: str = "",
        base_url: str = "https://apiprod.dol.gov/v4/get/OSHA",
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

    async def search_inspections(
        self,
        *,
        establishment_name: str,
        state: str | None = None,
        limit: int = 10,
    ) -> list[OshaInspectionSummary]:
        if not self.api_key:
            return []
        safe_name = establishment_name.strip().upper().replace("'", "")
        filter_expr = f"substringof('{safe_name}',toupper(estab_name))"
        if state:
            filter_expr += f" and site_state eq '{state.strip().upper()}'"
        params = {
            "X-API-KEY": self.api_key,
            "limit": str(max(1, min(limit, 25))),
            "filter_object": filter_expr,
        }
        resp = await self._client.get("/inspection/json", params=params)
        resp.raise_for_status()
        payload = resp.json()
        rows = payload.get("data") if isinstance(payload, dict) else payload
        if not isinstance(rows, list):
            return []
        out: list[OshaInspectionSummary] = []
        for row in rows[:limit]:
            try:
                pen = float(row.get("total_current_penalty") or 0.0)
            except (TypeError, ValueError):
                pen = 0.0
            out.append(
                OshaInspectionSummary(
                    activity_nr=str(row.get("activity_nr") or ""),
                    establishment_name=str(row.get("estab_name") or establishment_name).strip(),
                    site_city=row.get("site_city") or None,
                    site_state=row.get("site_state") or None,
                    open_date=row.get("open_date") or None,
                    inspection_type=row.get("insp_type") or None,
                    total_current_penalty_usd=round(pen, 2),
                    serious_violations=int(row.get("nr_serious") or 0),
                    willful_violations=int(row.get("nr_willful") or 0),
                )
            )
        return out
