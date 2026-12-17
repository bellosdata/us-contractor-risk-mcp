"""Core service orchestrating EPA ECHO, USAspending.gov, SAM.gov Exclusions, and DOL OSHA."""

import asyncio
from datetime import datetime, timezone

from us_contractor_risk_mcp.clients.epa_echo import EpaEchoClient
from us_contractor_risk_mcp.clients.osha import DolOshaClient
from us_contractor_risk_mcp.clients.sam_exclusions import SamExclusionsClient
from us_contractor_risk_mcp.clients.usaspending import UsaSpendingClient
from us_contractor_risk_mcp.config import Settings, get_settings
from us_contractor_risk_mcp.models import (
    BatchUsContractorResponse,
    EpaComplianceScanResponse,
    FederalAwardScanResponse,
    UsContractorRiskDossier,
)
from us_contractor_risk_mcp.risk_engine import compute_us_contractor_risk


def _utc_now() -> str:
    return datetime.now(timezone.utc).replace(microsecond=0).isoformat()


class UsContractorRiskService:
    def __init__(
        self,
        *,
        settings: Settings | None = None,
        epa_client: EpaEchoClient | None = None,
        usaspending_client: UsaSpendingClient | None = None,
        sam_client: SamExclusionsClient | None = None,
        osha_client: DolOshaClient | None = None,
    ) -> None:
        self.settings = settings or get_settings()
        self.epa = epa_client or EpaEchoClient(
            base_url=self.settings.epa_echo_base_url,
            timeout=self.settings.http_timeout_seconds,
        )
        self.usaspending = usaspending_client or UsaSpendingClient(
            base_url=self.settings.usaspending_base_url,
            timeout=self.settings.http_timeout_seconds,
        )
        self.sam = sam_client or SamExclusionsClient(
            api_key=self.settings.sam_api_key,
            base_url=self.settings.sam_exclusions_base_url,
            timeout=self.settings.http_timeout_seconds,
        )
        self.osha = osha_client or DolOshaClient(
            api_key=self.settings.dol_api_key,
            base_url=self.settings.dol_osha_base_url,
            timeout=self.settings.http_timeout_seconds,
        )

    async def aclose(self) -> None:
        await asyncio.gather(
            self.epa.aclose(),
            self.usaspending.aclose(),
            self.sam.aclose(),
            self.osha.aclose(),
            return_exceptions=True,
        )

    async def vet_us_contractor(
        self,
        *,
        contractor_name: str,
        state: str | None = None,
        uei: str | None = None,
    ) -> UsContractorRiskDossier:
        clean_name = contractor_name.strip()
        clean_state = state.strip().upper()[:2] if state else None
        warnings: list[str] = []
        sources: list[str] = ["EPA_ECHO", "USASPENDING_GOV"]

        epa_task = self.epa.search_facilities(facility_name=clean_name, state=clean_state, limit=10)
        usa_task = self.usaspending.search_recipients(keyword=clean_name, limit=3)

        if self.sam.is_configured:
            sources.append("SAM_GOV_EXCLUSIONS")
            sam_task = self.sam.search_active_exclusions(name=clean_name, uei=uei)
        else:
            warnings.append("SAM_API_KEY not configured — SAM.gov debarment feed skipped (free key at sam.gov).")
            sam_task = asyncio.sleep(0, result=[])

        if self.osha.is_configured:
            sources.append("DOL_OSHA_ENFORCEMENT")
            osha_task = self.osha.search_inspections(establishment_name=clean_name, state=clean_state, limit=10)
        else:
            warnings.append("DOL_API_KEY not configured — DOL OSHA inspection feed skipped (free key at dataportal.dol.gov).")
            osha_task = asyncio.sleep(0, result=[])

        epa_res, usa_res, sam_res, osha_res = await asyncio.gather(
            epa_task, usa_task, sam_task, osha_task, return_exceptions=True
        )

        epa_facilities = []
        if isinstance(epa_res, Exception):
            warnings.append(f"EPA ECHO lookup failed: {epa_res}")
        else:
            epa_facilities = epa_res

        federal_recipient = None
        if isinstance(usa_res, Exception):
            warnings.append(f"USAspending lookup failed: {usa_res}")
        elif usa_res:
            federal_recipient = usa_res[0]

        sam_exclusions = []
        if isinstance(sam_res, Exception):
            warnings.append(f"SAM.gov exclusions lookup failed: {sam_res}")
        else:
            sam_exclusions = sam_res

        osha_inspections = []
        if isinstance(osha_res, Exception):
            warnings.append(f"DOL OSHA lookup failed: {osha_res}")
        else:
            osha_inspections = osha_res

        score, band, flags, verdict = compute_us_contractor_risk(
            epa_facilities=epa_facilities,
            sam_exclusions=sam_exclusions,
            osha_inspections=osha_inspections,
        )

        high_risk_epa = sorted(
            epa_facilities,
            key=lambda f: (f.significant_noncompliance, f.total_penalties_usd, f.quarters_in_noncompliance),
            reverse=True,
        )[:5]

        return UsContractorRiskDossier(
            contractor_query=clean_name,
            state_filter=clean_state,
            risk_score=score,
            risk_band=band,
            trigger_flags=flags,
            verdict=verdict,
            federal_recipient=federal_recipient,
            epa_facilities_matched=len(epa_facilities),
            epa_high_risk_facilities=high_risk_epa,
            epa_total_penalties_usd=round(sum(f.total_penalties_usd for f in epa_facilities), 2),
            sam_active_exclusions=sam_exclusions[:5],
            osha_recent_inspections=osha_inspections[:5],
            osha_total_penalties_usd=round(sum(i.total_current_penalty_usd for i in osha_inspections), 2),
            checked_at_utc=_utc_now(),
            sources_consulted=sources,
            warnings=warnings,
        )

    async def scan_epa_compliance_triggers(
        self,
        *,
        state: str,
        city: str | None = None,
        zip_code: str | None = None,
        facility_name: str | None = None,
        limit: int = 15,
    ) -> EpaComplianceScanResponse:
        warnings: list[str] = []
        facilities = await self.epa.search_facilities(
            facility_name=facility_name,
            state=state,
            city=city,
            zip_code=zip_code,
            only_significant_noncompliance=True,
            limit=max(1, min(limit, 25)),
        )
        ranked = sorted(
            facilities,
            key=lambda f: (f.total_penalties_usd, f.quarters_in_noncompliance, f.formal_enforcement_actions),
            reverse=True,
        )
        return EpaComplianceScanResponse(
            state=state.strip().upper()[:2],
            city=city,
            total_returned=len(ranked),
            facilities=ranked,
            checked_at_utc=_utc_now(),
            warnings=warnings,
        )

    async def scan_federal_award_contractors(
        self,
        *,
        keyword: str,
        state: str | None = None,
        limit: int = 5,
    ) -> FederalAwardScanResponse:
        recipients = await self.usaspending.search_recipients(keyword=keyword, limit=max(1, min(limit, 10)))
        dossiers = await asyncio.gather(
            *(
                self.vet_us_contractor(contractor_name=r.recipient_name, state=state, uei=r.uei)
                for r in recipients
            )
        )
        ranked = sorted(dossiers, key=lambda d: d.risk_score, reverse=True)
        return FederalAwardScanResponse(
            keyword=keyword.strip(),
            state_filter=state.strip().upper()[:2] if state else None,
            total_returned=len(ranked),
            contractors=ranked,
            checked_at_utc=_utc_now(),
        )

    async def batch_vet_us_contractors(
        self,
        *,
        contractor_names: list[str],
        state: str | None = None,
    ) -> BatchUsContractorResponse:
        capped = [n.strip() for n in contractor_names if n and n.strip()][:20]
        warnings: list[str] = []
        if len(contractor_names) > 20:
            warnings.append("Batch capped at 20 contractors per call.")
        dossiers = await asyncio.gather(
            *(self.vet_us_contractor(contractor_name=name, state=state) for name in capped)
        )
        ranked = sorted(dossiers, key=lambda d: d.risk_score, reverse=True)
        return BatchUsContractorResponse(
            requested_count=len(contractor_names),
            vetted_count=len(ranked),
            results=ranked,
            checked_at_utc=_utc_now(),
            warnings=warnings,
        )
