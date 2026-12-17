"""Official MCP 2.x Stateless Streamable HTTP Server + FastAPI wrapper for US Contractor Risk."""

from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import PlainTextResponse
from mcp.server import MCPServer
from mcp.server.transport_security import TransportSecuritySettings

from us_contractor_risk_mcp import __version__
from us_contractor_risk_mcp.config import get_settings
from us_contractor_risk_mcp.service import UsContractorRiskService


def create_mcp_server(service: UsContractorRiskService | None = None) -> MCPServer:
    svc = service or UsContractorRiskService()
    mcp = MCPServer(
        name="us-contractor-risk-mcp",
        title="BellosData US Contractor Safety, Environmental & Federal Risk MCP",
        version=__version__,
        instructions=(
            "Cross-joined US subcontractor and federal contractor risk intelligence uniting "
            "EPA ECHO environmental compliance, USAspending.gov federal awards, SAM.gov debarment exclusions, "
            "and DOL OSHA safety inspections into a deterministic 0-100 risk score."
        ),
    )

    @mcp.tool()
    async def vet_us_contractor(
        contractor_name: str,
        state: str | None = None,
        uei: str | None = None,
    ) -> dict[str, Any]:
        """Vet a US contractor across EPA ECHO, USAspending.gov, SAM.gov exclusions, and DOL OSHA.

        Returns a deterministic 0-100 risk score, risk band (LOW/MODERATE/HIGH/CRITICAL), trigger flags,
        federal award standing, and regulatory penalties.
        """
        dossier = await svc.vet_us_contractor(contractor_name=contractor_name, state=state, uei=uei)
        return dossier.model_dump()

    @mcp.tool()
    async def scan_epa_compliance_triggers(
        state: str,
        city: str | None = None,
        zip_code: str | None = None,
        facility_name: str | None = None,
        limit: int = 15,
    ) -> dict[str, Any]:
        """Scan US facilities in EPA Significant Non-Compliance (SNC) for EHS, insurance, and credit triggers."""
        res = await svc.scan_epa_compliance_triggers(
            state=state, city=city, zip_code=zip_code, facility_name=facility_name, limit=limit
        )
        return res.model_dump()

    @mcp.tool()
    async def scan_federal_award_contractors(
        keyword: str,
        state: str | None = None,
        limit: int = 5,
    ) -> dict[str, Any]:
        """Search USAspending.gov federal contractors by keyword and cross-join EPA/SAM/OSHA risk scores."""
        res = await svc.scan_federal_award_contractors(keyword=keyword, state=state, limit=limit)
        return res.model_dump()

    @mcp.tool()
    async def batch_vet_us_contractors(
        contractor_names: list[str],
        state: str | None = None,
    ) -> dict[str, Any]:
        """Concurrently vet up to 20 US contractors in one call, ranked highest regulatory risk first."""
        res = await svc.batch_vet_us_contractors(contractor_names=contractor_names, state=state)
        return res.model_dump()

    return mcp


def create_asgi_app(service: UsContractorRiskService | None = None) -> FastAPI:
    svc = service or UsContractorRiskService()
    mcp = create_mcp_server(service=svc)

    mcp_subapp = mcp.streamable_http_app(
        streamable_http_path="/",
        stateless_http=True,
        json_response=True,
        host="0.0.0.0",
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        async with mcp.session_manager.run():
            try:
                yield
            finally:
                await svc.aclose()

    app = FastAPI(
        title="BellosData US Contractor Safety, Environmental & Federal Risk MCP",
        version=__version__,
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[
            "https://bellosdata.co.uk",
            "https://www.bellosdata.co.uk",
            "https://bellosdata.web.app",
            "https://bellosdata.firebaseapp.com",
        ],
        allow_credentials=False,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    @app.get("/")
    async def root_status():
        return {
            "status": "ready",
            "service": "us-contractor-risk-mcp",
            "version": __version__,
            "mcp_endpoint": "/mcp/",
            "tools": [
                "vet_us_contractor",
                "scan_epa_compliance_triggers",
                "scan_federal_award_contractors",
                "batch_vet_us_contractors",
            ],
        }

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    @app.get("/llms.txt", response_class=PlainTextResponse)
    async def llms_txt():
        base = get_settings().public_base_url.rstrip("/")
        return (
            "# BellosData US Contractor Safety, Environmental & Federal Risk MCP\n\n"
            f"- MCP Endpoint: {base}/mcp/\n"
            "- Tools: vet_us_contractor, scan_epa_compliance_triggers, scan_federal_award_contractors, batch_vet_us_contractors\n"
            "- Official Data Sources: US EPA ECHO, USAspending.gov, SAM.gov Exclusions, DOL OSHA Enforcement\n"
        )

    app.mount("/mcp", mcp_subapp)
    return app
