"""Compact, LLM-friendly Pydantic schemas for US Contractor Safety, Environmental & Federal Risk."""

from typing import Literal

from pydantic import BaseModel, Field

RiskBand = Literal["LOW", "MODERATE", "HIGH", "CRITICAL"]


class EpaFacilitySummary(BaseModel):
    registry_id: str
    facility_name: str
    city: str | None = None
    state: str | None = None
    zip_code: str | None = None
    significant_noncompliance: bool = False
    current_violation: bool = False
    quarters_in_noncompliance: int = 0
    formal_enforcement_actions: int = 0
    total_penalties_usd: float = 0.0
    inspection_count_5yr: int = 0
    last_inspection_date: str | None = None


class FederalRecipientSummary(BaseModel):
    recipient_name: str
    uei: str | None = None
    duns: str | None = None
    recipient_level: str | None = None
    total_award_amount_usd: float = 0.0


class SamExclusionSummary(BaseModel):
    name: str
    uei: str | None = None
    exclusion_type: str | None = None
    excluding_agency: str | None = None
    active_date: str | None = None
    termination_date: str | None = None


class OshaInspectionSummary(BaseModel):
    activity_nr: str
    establishment_name: str
    site_city: str | None = None
    site_state: str | None = None
    open_date: str | None = None
    inspection_type: str | None = None
    total_current_penalty_usd: float = 0.0
    serious_violations: int = 0
    willful_violations: int = 0


class UsContractorRiskDossier(BaseModel):
    contractor_query: str
    state_filter: str | None = None
    risk_score: int = Field(ge=0, le=100)
    risk_band: RiskBand
    trigger_flags: list[str] = Field(default_factory=list)
    verdict: str
    federal_recipient: FederalRecipientSummary | None = None
    epa_facilities_matched: int = 0
    epa_high_risk_facilities: list[EpaFacilitySummary] = Field(default_factory=list)
    epa_total_penalties_usd: float = 0.0
    sam_active_exclusions: list[SamExclusionSummary] = Field(default_factory=list)
    osha_recent_inspections: list[OshaInspectionSummary] = Field(default_factory=list)
    osha_total_penalties_usd: float = 0.0
    checked_at_utc: str
    sources_consulted: list[str] = Field(default_factory=list)
    warnings: list[str] = Field(default_factory=list)


class EpaComplianceScanResponse(BaseModel):
    state: str
    city: str | None = None
    total_returned: int
    facilities: list[EpaFacilitySummary] = Field(default_factory=list)
    checked_at_utc: str
    warnings: list[str] = Field(default_factory=list)


class FederalAwardScanResponse(BaseModel):
    keyword: str
    state_filter: str | None = None
    total_returned: int
    contractors: list[UsContractorRiskDossier] = Field(default_factory=list)
    checked_at_utc: str
    warnings: list[str] = Field(default_factory=list)


class BatchUsContractorResponse(BaseModel):
    requested_count: int
    vetted_count: int
    results: list[UsContractorRiskDossier] = Field(default_factory=list)
    checked_at_utc: str
    warnings: list[str] = Field(default_factory=list)
