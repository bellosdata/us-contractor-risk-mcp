"""Unit & MCP protocol tests for BellosData US Contractor Safety, Environmental & Federal Risk MCP."""

import json
from pathlib import Path

from fastapi.testclient import TestClient
import httpx
import pytest
import respx

from us_contractor_risk_mcp.clients.epa_echo import EpaEchoClient
from us_contractor_risk_mcp.clients.osha import DolOshaClient
from us_contractor_risk_mcp.clients.sam_exclusions import SamExclusionsClient
from us_contractor_risk_mcp.clients.usaspending import UsaSpendingClient
from us_contractor_risk_mcp.models import (
    EpaFacilitySummary,
    OshaInspectionSummary,
    SamExclusionSummary,
)
from us_contractor_risk_mcp.risk_engine import compute_us_contractor_risk
from us_contractor_risk_mcp.server import create_asgi_app, create_mcp_server
from us_contractor_risk_mcp.service import UsContractorRiskService

PROJECT_ROOT = Path(__file__).resolve().parents[1]


def test_plugin_manifest_and_skills_valid():
    manifest = json.loads((PROJECT_ROOT / "plugin.json").read_text(encoding="utf-8"))
    assert manifest["schema_version"] == "1.0"
    assert manifest["name"] == "bellosdata-us-contractor-risk"
    assert len(manifest["skills"]) == 2
    for skill in manifest["skills"]:
        skill_path = PROJECT_ROOT / skill["path"]
        assert skill_path.exists()
        assert skill_path.read_text(encoding="utf-8").startswith("---")


def test_deterministic_risk_scoring_bands():
    # Clean contractor -> LOW
    score, band, flags, _ = compute_us_contractor_risk(
        epa_facilities=[], sam_exclusions=[], osha_inspections=[]
    )
    assert score == 0 and band == "LOW" and flags == []

    # Active SAM exclusion + EPA SNC + large penalty -> CRITICAL (capped at 100)
    score2, band2, flags2, _ = compute_us_contractor_risk(
        epa_facilities=[
            EpaFacilitySummary(
                registry_id="110001",
                facility_name="ACME BUILDERS",
                significant_noncompliance=True,
                quarters_in_noncompliance=6,
                formal_enforcement_actions=2,
                total_penalties_usd=75000.0,
            )
        ],
        sam_exclusions=[SamExclusionSummary(name="ACME BUILDERS", exclusion_type="Ineligible")],
        osha_inspections=[
            OshaInspectionSummary(
                activity_nr="999",
                establishment_name="ACME BUILDERS",
                willful_violations=1,
                total_current_penalty_usd=50000.0,
            )
        ],
    )
    assert score2 == 100
    assert band2 == "CRITICAL"
    assert "SAM_FEDERAL_EXCLUSION_ACTIVE" in flags2
    assert "EPA_SIGNIFICANT_NONCOMPLIANCE" in flags2
    assert "OSHA_WILLFUL_VIOLATION" in flags2


@pytest.mark.asyncio
@respx.mock
async def test_service_cross_joins_epa_usaspending_sam_and_osha():
    respx.get("https://echodata.epa.gov/echo/echo_rest_services.get_facilities").mock(
        return_value=httpx.Response(200, json={"Results": {"QueryID": "42", "QueryRows": "1"}})
    )
    respx.get("https://echodata.epa.gov/echo/echo_rest_services.get_qid").mock(
        return_value=httpx.Response(
            200,
            json={
                "Results": {
                    "Facilities": [
                        {
                            "RegistryID": "110070348106",
                            "FacName": "BECHTEL CORP",
                            "FacCity": "BAYTOWN",
                            "FacState": "TX",
                            "FacZip": "77520",
                            "FacSNCFlg": "Y",
                            "FacQtrsWithNC": "4",
                            "FacFormalActionCount": "1",
                            "FacTotalPenalties": "$60,000",
                            "FacInspectionCount": "3",
                        }
                    ]
                }
            },
        )
    )
    respx.post("https://api.usaspending.gov/api/v2/recipient/").mock(
        return_value=httpx.Response(
            200,
            json={
                "results": [
                    {
                        "name": "BECHTEL GROUP, INC.",
                        "uei": "EMYFRLWRHV25",
                        "duns": "094878980",
                        "recipient_level": "P",
                        "amount": 1480092454.32,
                    }
                ]
            },
        )
    )
    respx.get("https://api.sam.gov/entity-information/v4/exclusions").mock(
        return_value=httpx.Response(200, json={"results": []})
    )
    respx.get("https://apiprod.dol.gov/v4/get/OSHA/inspection/json").mock(
        return_value=httpx.Response(
            200,
            json={
                "data": [
                    {
                        "activity_nr": "123456",
                        "estab_name": "BECHTEL CORP",
                        "site_state": "TX",
                        "total_current_penalty": 12000,
                        "nr_serious": 2,
                        "nr_willful": 0,
                    }
                ]
            },
        )
    )

    svc = UsContractorRiskService(
        epa_client=EpaEchoClient(),
        usaspending_client=UsaSpendingClient(),
        sam_client=SamExclusionsClient(api_key="test-sam-key"),
        osha_client=DolOshaClient(api_key="test-dol-key"),
    )
    try:
        dossier = await svc.vet_us_contractor(contractor_name="BECHTEL", state="TX")
        assert dossier.federal_recipient is not None
        assert dossier.federal_recipient.uei == "EMYFRLWRHV25"
        assert dossier.epa_facilities_matched == 1
        assert dossier.epa_total_penalties_usd == 60000.0
        assert dossier.osha_total_penalties_usd == 12000.0
        assert dossier.risk_band == "CRITICAL"
        assert dossier.risk_score >= 90
        assert dossier.warnings == []
    finally:
        await svc.aclose()


@pytest.mark.asyncio
async def test_mcp_registers_exact_four_us_tools():
    mcp = create_mcp_server()
    tools = await mcp.list_tools()
    assert {t.name for t in tools} == {
        "vet_us_contractor",
        "scan_epa_compliance_triggers",
        "scan_federal_award_contractors",
        "batch_vet_us_contractors",
    }


def test_stateless_http_mcp_tools_list_and_llms():
    app = create_asgi_app()
    with TestClient(app) as client:
        assert client.get("/health").status_code == 200
        assert "vet_us_contractor" in client.get("/llms.txt").text

        resp = client.post(
            "/mcp/",
            json={"jsonrpc": "2.0", "id": 1, "method": "tools/list", "params": {}},
            headers={"Accept": "application/json, text/event-stream"},
        )
        assert resp.status_code == 200
        names = {t["name"] for t in resp.json()["result"]["tools"]}
        assert "vet_us_contractor" in names
        assert "batch_vet_us_contractors" in names
