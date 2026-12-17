"""Entrypoint for local HTTP, Cloud Run, and stdio MCP execution."""

import sys

import uvicorn

from us_contractor_risk_mcp.config import get_settings
from us_contractor_risk_mcp.server import create_asgi_app, create_mcp_server


def main() -> None:
    if "--stdio" in sys.argv:
        mcp = create_mcp_server()
        mcp.run(transport="stdio")
        return

    cfg = get_settings()
    app = create_asgi_app()
    uvicorn.run(app, host=cfg.host, port=cfg.port)


if __name__ == "__main__":
    main()
