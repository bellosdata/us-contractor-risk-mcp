"""Deterministic, zero-hallucination 0-100 US Contractor Risk Scoring Engine."""

from us_contractor_risk_mcp.models import (
    EpaFacilitySummary,
    OshaInspectionSummary,
    RiskBand,
    SamExclusionSummary,
)


def compute_us_contractor_risk(
    *,
    epa_facilities: list[EpaFacilitySummary],
    sam_exclusions: list[SamExclusionSummary],
    osha_inspections: list[OshaInspectionSummary],
) -> tuple[int, RiskBand, list[str], str]:
    """Compute auditable deterministic 0-100 risk score, band, flags, and executive verdict."""
    score = 0
    flags: list[str] = []

    # 1. Federal Debarment / SAM.gov Active Exclusion (+65 — immediate disqualifier for federal/sub work)
    if sam_exclusions:
        score += 65
        flags.append("SAM_FEDERAL_EXCLUSION_ACTIVE")

    # 2. EPA ECHO Environmental Non-Compliance & Enforcement
    has_snc = any(f.significant_noncompliance for f in epa_facilities)
    has_curr_vio = any(f.current_violation for f in epa_facilities)
    max_qtrs_nc = max((f.quarters_in_noncompliance for f in epa_facilities), default=0)
    total_formal_actions = sum(f.formal_enforcement_actions for f in epa_facilities)
    total_epa_penalties = sum(f.total_penalties_usd for f in epa_facilities)

    if has_snc:
        score += 35
        flags.append("EPA_SIGNIFICANT_NONCOMPLIANCE")
    elif has_curr_vio:
        score += 18
        flags.append("EPA_ACTIVE_VIOLATION")

    if max_qtrs_nc >= 4:
        score += 15
        flags.append("EPA_CHRONIC_NONCOMPLIANCE_4PLUS_QTRS")

    if total_formal_actions >= 1:
        score += 15
        flags.append("EPA_FORMAL_ENFORCEMENT_ACTION")

    if total_epa_penalties >= 50_000:
        score += 20
        flags.append("EPA_PENALTIES_OVER_50K")
    elif total_epa_penalties > 0:
        score += 10
        flags.append("EPA_PENALTIES_RECORDED")

    # 3. DOL OSHA Workplace Safety Enforcement
    total_willful = sum(i.willful_violations for i in osha_inspections)
    total_serious = sum(i.serious_violations for i in osha_inspections)
    total_osha_penalties = sum(i.total_current_penalty_usd for i in osha_inspections)

    if total_willful > 0:
        score += 45
        flags.append("OSHA_WILLFUL_VIOLATION")
    elif total_serious >= 3:
        score += 25
        flags.append("OSHA_MULTIPLE_SERIOUS_VIOLATIONS")
    elif total_serious >= 1:
        score += 12
        flags.append("OSHA_SERIOUS_VIOLATION")

    if total_osha_penalties >= 25_000:
        score += 15
        flags.append("OSHA_PENALTIES_OVER_25K")

    score = min(100, score)

    if score >= 75:
        band: RiskBand = "CRITICAL"
        verdict = "DO NOT AWARD / ESCALATE IMMEDIATELY — severe debarment, willful safety, or multi-penalty environmental risk."
    elif score >= 50:
        band = "HIGH"
        verdict = "HIGH RISK — require EHS/compliance remediation proof, surety bond, or legal sign-off before contracting."
    elif score >= 25:
        band = "MODERATE"
        verdict = "CAUTION — active regulatory findings detected; review facility/inspection history before onboarding."
    else:
        band = "LOW"
        verdict = "LOW OBSERVED REGULATORY RISK — no severe environmental, safety, or debarment triggers detected across queried feeds."

    return score, band, flags, verdict
