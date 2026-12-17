"""Official US EPA ECHO REST API client (100% public, ZERO API key required)."""

import re
from typing import Any

import httpx

from us_contractor_risk_mcp.models import EpaFacilitySummary

_CURRENCY_CLEAN = re.compile(r"[^0-9.\-]")


def _parse_money(value: Any) -> float:
    if value is None:
        return 0.0
    if isinstance(value, (int, float)):
        return float(value)
    cleaned = _CURRENCY_CLEAN.sub("", str(value))
    try:
        return round(float(cleaned), 2) if cleaned else 0.0
    except ValueError:
        return 0.0


def _parse_int(value: Any) -> int:
    if value is None or value == "":
        return 0
    try:
        return int(float(str(value).replace(",", "").strip()))
    except ValueError:
        return 0


def _parse_flag(value: Any) -> bool:
    return str(value or "").strip().upper() in {"Y", "YES", "TRUE", "1"}


class EpaEchoClient:
    """Two-step EPA ECHO REST client (`get_facilities` -> `get_qid`)."""

    def __init__(self, base_url: str = "https://echodata.epa.gov/echo", timeout: float = 20.0) -> None:
        self.base_url = base_url.rstrip("/")
        self._client = httpx.AsyncClient(
            base_url=self.base_url,
            timeout=timeout,
            headers={"User-Agent": "BellosData-US-Contractor-Risk-MCP/0.1.0"},
        )

    async def aclose(self) -> None:
        await self._client.aclose()

    def _parse_facility(self, row: dict[str, Any]) -> EpaFacilitySummary:
        snc = _parse_flag(row.get("FacSNCFlg") or row.get("CurrSncFlag") or row.get("SNCFlag"))
        curr_vio = _parse_flag(row.get("FacCurrVioFlag") or row.get("CurrVioFlag"))
        qtrs_nc = _parse_int(row.get("FacQtrsWithNC") or row.get("QtrsWithNC"))
        formal_actions = _parse_int(row.get("FacFormalActionCount") or row.get("FormalActionCount"))
        penalties = _parse_money(row.get("FacTotalPenalties") or row.get("TotalPenalties"))
        inspections = _parse_int(row.get("FacInspectionCount") or row.get("InspectionCount"))
        return EpaFacilitySummary(
            registry_id=str(row.get("RegistryID") or row.get("SourceID") or "").strip(),
            facility_name=str(row.get("FacName") or "").strip(),
            city=row.get("FacCity") or None,
            state=row.get("FacState") or None,
            zip_code=row.get("FacZip") or None,
            significant_noncompliance=snc,
            current_violation=curr_vio,
            quarters_in_noncompliance=qtrs_nc,
            formal_enforcement_actions=formal_actions,
            total_penalties_usd=penalties,
            inspection_count_5yr=inspections,
            last_inspection_date=row.get("FacDateLastInspection") or None,
        )

    async def search_facilities(
        self,
        *,
        facility_name: str | None = None,
        state: str | None = None,
        city: str | None = None,
        zip_code: str | None = None,
        only_significant_noncompliance: bool = False,
        limit: int = 10,
    ) -> list[EpaFacilitySummary]:
        params: dict[str, str] = {"output": "JSON", "responseset": str(max(1, min(limit, 25)))}
        if facility_name:
            params["p_fn"] = facility_name.strip()
        if state:
            params["p_st"] = state.strip().upper()[:2]
        if city:
            params["p_ct"] = city.strip()
        if zip_code:
            params["p_zip"] = zip_code.strip()[:5]
        if only_significant_noncompliance:
            params["p_snc"] = "Y"

        r1 = await self._client.get("/echo_rest_services.get_facilities", params=params)
        r1.raise_for_status()
        res1 = (r1.json() or {}).get("Results") or {}
        qid = res1.get("QueryID")
        rows_count = _parse_int(res1.get("QueryRows"))
        if not qid or rows_count == 0:
            return []

        r2 = await self._client.get(
            "/echo_rest_services.get_qid",
            params={"output": "JSON", "qid": str(qid), "responseset": str(max(1, min(limit, 25)))},
        )
        r2.raise_for_status()
        facilities_raw = ((r2.json() or {}).get("Results") or {}).get("Facilities") or []
        return [self._parse_facility(row) for row in facilities_raw[:limit]]
