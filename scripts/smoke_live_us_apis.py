"""Live zero-key smoke test against official US EPA ECHO & USAspending.gov APIs."""

import asyncio

from us_contractor_risk_mcp.service import UsContractorRiskService


async def main() -> None:
    svc = UsContractorRiskService()
    try:
        dossier = await svc.vet_us_contractor(contractor_name="BECHTEL", state="TX")
        uei = dossier.federal_recipient.uei if dossier.federal_recipient else None
        awards = dossier.federal_recipient.total_award_amount_usd if dossier.federal_recipient else 0.0
        print(
            f"LIVE_US_OK | query={dossier.contractor_query} | uei={uei} | "
            f"federal_awards_usd={awards:,.2f} | epa_facilities={dossier.epa_facilities_matched} | "
            f"risk={dossier.risk_score}/100 ({dossier.risk_band})"
        )
    finally:
        await svc.aclose()


if __name__ == "__main__":
    asyncio.run(main())
