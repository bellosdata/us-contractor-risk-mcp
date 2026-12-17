"""Official USAspending.gov REST API client (100% public, ZERO API key required)."""

import httpx

from us_contractor_risk_mcp.models import FederalRecipientSummary


class UsaSpendingClient:
    def __init__(self, base_url: str = "https://api.usaspending.gov/api/v2", timeout: float = 20.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=timeout,
            headers={"User-Agent": "BellosData-US-Contractor-Risk-MCP/0.1.0"},
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    async def search_recipients(self, keyword: str, limit: int = 5) -> list[FederalRecipientSummary]:
        payload = {"keyword": keyword.strip(), "limit": max(1, min(limit, 25))}
        resp = await self._client.post("/recipient/", json=payload)
        resp.raise_for_status()
        data = resp.json()
        results = data.get("results") or []
        out: list[FederalRecipientSummary] = []
        for row in results:
            try:
                amount = float(row.get("amount") or 0.0)
            except (TypeError, ValueError):
                amount = 0.0
            out.append(
                FederalRecipientSummary(
                    recipient_name=str(row.get("name") or "").strip(),
                    uei=row.get("uei") or None,
                    duns=row.get("duns") or None,
                    recipient_level=row.get("recipient_level") or None,
                    total_award_amount_usd=round(amount, 2),
                )
            )
        return out
