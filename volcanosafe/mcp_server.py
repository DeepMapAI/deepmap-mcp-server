#!/usr/bin/env python3
"""
DeepMap AI MCP Server
=====================
Wraps the full DeepMap AI API (30 curated tools covering geophysical risk,
insurance, climate, weather, parametric triggers, and PDO cross-correlation
products) as a Model Context
Protocol server for native integration with Claude Desktop, Cursor, and
other MCP-compatible clients.

Install:
    pip install mcp httpx

Run (stdio, for Claude Desktop):
    python -m volcanosafe.mcp_server

Configure in claude_desktop_config.json:
    {
      "mcpServers": {
        "deepmap": {
          "command": "python",
          "args": ["-m", "volcanosafe.mcp_server"],
          "env": {
            "DEEPMAP_API_URL": "https://www.deepmapai.com",
            "DEEPMAP_API_KEY": "dm_live_..."
          }
        }
      }
    }

Author: DeepMap AI
March 2026
"""

from __future__ import annotations

import json
import os
import logging

logger = logging.getLogger(__name__)

# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------

DEEPMAP_BASE = os.environ.get(
    "DEEPMAP_API_URL",
    os.environ.get("VOLCANOSAFE_BASE_URL", "https://www.deepmapai.com"),
)
API_KEY = os.environ.get(
    "DEEPMAP_API_KEY",
    os.environ.get("VOLCANOSAFE_API_KEY", ""),
)


def _headers() -> dict:
    """Build request headers with optional API key."""
    h = {"Accept": "application/json", "Content-Type": "application/json"}
    if API_KEY:
        h["X-API-Key"] = API_KEY
    return h


def create_mcp_server(
    base_url: str | None = None,
    api_key: str | None = None,
):
    """Create and configure the DeepMap AI MCP Server instance.

    Returns a low-level ``mcp.server.Server`` with 30 tools registered.
    Can be used with any transport (stdio, Streamable HTTP, SSE).

    Parameters
    ----------
    base_url : str, optional
        DeepMap API base URL.  Falls back to DEEPMAP_API_URL env var,
        then ``https://www.deepmapai.com``.
    api_key : str, optional
        API key.  Falls back to DEEPMAP_API_KEY env var.
    """
    from mcp.server import Server
    from mcp.types import Tool, TextContent
    import httpx

    _base = base_url or DEEPMAP_BASE
    _key = api_key or API_KEY

    def _auth_headers() -> dict:
        h = {"Accept": "application/json", "Content-Type": "application/json"}
        if _key:
            h["X-API-Key"] = _key
        return h

    server = Server("deepmap-ai")

    # ------------------------------------------------------------------
    # Tool definitions -- 30 curated tools matching ai_agent_tools.py
    # ------------------------------------------------------------------

    @server.list_tools()
    async def list_tools():
        return [
            # ==========================================================
            # Core Risk Scoring
            # ==========================================================
            Tool(
                name="georisk_score",
                description=(
                    "Get a composite multi-hazard risk score (0-100) for any location. "
                    "Combines 8 hazard models: earthquake, volcano, tsunami, seismic site, "
                    "sinkhole, weather, flood, landslide. Returns risk level, dominant hazard, "
                    "and component breakdown."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude (-90 to 90)"},
                        "lon": {"type": "number", "description": "Longitude (-180 to 180)"},
                        "radius_km": {"type": "number", "description": "Search radius in km (default 100)"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="earthquake_risk",
                description=(
                    "ML earthquake risk prediction. Returns risk score (0-100), "
                    "probability of M4+ within 30 days, historical seismicity, "
                    "and nearest fault distance. 51 features including dv/v."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                        "radius_km": {"type": "number", "description": "Search radius (default 200)"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="volcano_risk",
                description=(
                    "Volcano eruption risk. Returns alert level "
                    "(NORMAL/ADVISORY/WATCH/WARNING), risk score, nearest volcano."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="tsunami_risk",
                description=(
                    "Tsunami exposure risk for coastal locations. Returns risk score, "
                    "nearest source zone, travel time, and evacuation recommendation."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="sinkhole_risk",
                description=(
                    "Sinkhole risk via Ghost Network. 7 physics precursors + 5 weather "
                    "triggers. 93.8% accuracy on real Florida events."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="landslide_risk",
                description=(
                    "Landslide susceptibility from LiDAR slope analysis, "
                    "soil moisture, precipitation, and geology."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="wildfire_risk",
                description=(
                    "Wildfire risk combining vegetation, drought, wind, "
                    "fire history, and WUI proximity."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            # ==========================================================
            # Weather & Environmental
            # ==========================================================
            Tool(
                name="weather_context",
                description=(
                    "Current weather + severe weather risk from 5 sources: "
                    "Open-Meteo, NWS alerts, SWDI tornado/hail, GloFAS flood, soil moisture."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="flood_forecast",
                description=(
                    "Flood risk and river stage forecasts from NOAA NWPS, "
                    "GloFAS, and FEMA flood zones."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="weather_historical",
                description=(
                    "Historical weather from ERA5 reanalysis (1940-present). "
                    "Temperature, precipitation, wind, soil moisture trends."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                        "start_year": {"type": "integer", "description": "Start year (default 2000)"},
                        "end_year": {"type": "integer", "description": "End year (default 2025)"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            # ==========================================================
            # Insurance & Financial Products
            # ==========================================================
            Tool(
                name="insurance_property_score",
                description=(
                    "P&C insurance property risk scoring with NAIC peril codes, "
                    "vulnerability curves, and premium adjustment factors."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                        "property_type": {"type": "string", "description": "residential, commercial, or industrial"},
                        "insured_value": {"type": "number", "description": "Insured value in USD"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="insurance_portfolio_batch",
                description=(
                    "Score up to 100 properties. Returns per-property GeoRisk scores "
                    "and portfolio aggregates (PML, concentration, diversification)."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "locations": {
                            "type": "array",
                            "description": "Array of {lat, lon, property_type, insured_value}",
                        },
                    },
                    "required": ["locations"],
                },
            ),
            Tool(
                name="cat_bond_pricing",
                description=(
                    "Cat bond pricing: expected loss, attachment/exhaustion "
                    "probability, risk-adjusted spread for parametric bonds."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Center latitude"},
                        "lon": {"type": "number", "description": "Center longitude"},
                        "peril": {"type": "string", "description": "earthquake, hurricane, flood, or multi_peril"},
                        "coverage_radius_km": {"type": "number", "description": "Coverage radius in km"},
                        "attachment_point": {"type": "number", "description": "Attachment point in USD"},
                    },
                    "required": ["lat", "lon", "peril"],
                },
            ),
            Tool(
                name="muni_bond_risk",
                description=(
                    "Municipal bond hazard risk assessment with fiscal resilience "
                    "rating and spread adjustment."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Municipality latitude"},
                        "lon": {"type": "number", "description": "Municipality longitude"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="natural_hazard_disclosure",
                description=(
                    "Natural hazard disclosure report for real estate transactions. "
                    "Required in many US states for property sales."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Property latitude"},
                        "lon": {"type": "number", "description": "Property longitude"},
                        "state": {"type": "string", "description": "US state code (e.g., CA, FL)"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            # ==========================================================
            # Climate & Long-Term Risk
            # ==========================================================
            Tool(
                name="climate_migration_score",
                description=(
                    "Climate migration risk (0-100). Combines current hazard "
                    "exposure with IPCC trajectory projections over 10/20/30 years."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                        "horizon_years": {"type": "integer", "description": "10, 20, or 30"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="climate_migration_destinations",
                description=(
                    "Rank best US relocation cities by climate resilience, "
                    "economics, and hazard exposure."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Current latitude"},
                        "lon": {"type": "number", "description": "Current longitude"},
                        "budget_tier": {"type": "string", "description": "low, medium, or high"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="mortgage_climate_risk",
                description=(
                    "Climate-adjusted mortgage risk. Stranded asset probability, "
                    "climate premium, insurance availability over loan term."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Property latitude"},
                        "lon": {"type": "number", "description": "Property longitude"},
                        "loan_term_years": {"type": "integer", "description": "15 or 30"},
                        "property_value": {"type": "number", "description": "Value in USD"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            # ==========================================================
            # Parametric & Smart Contract
            # ==========================================================
            Tool(
                name="parametric_trigger_check",
                description=(
                    "Check if a parametric insurance trigger has been met. "
                    "Earthquake, flood, wind, volcano. Chainlink oracle compatible."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "trigger_type": {"type": "string", "description": "earthquake, flood, wind, or volcano"},
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                        "threshold": {"type": "number", "description": "Trigger threshold"},
                        "hours": {"type": "integer", "description": "Lookback hours (default 24)"},
                    },
                    "required": ["trigger_type", "lat", "lon", "threshold"],
                },
            ),
            # ==========================================================
            # Reports & Intelligence
            # ==========================================================
            Tool(
                name="location_report",
                description=(
                    "Comprehensive location risk report: GeoRisk, hazards, "
                    "weather, flood zones, soil, history. For due diligence."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                        "tier": {"type": "string", "description": "quick ($5), standard ($25), premium ($50)"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="seismic_site_class",
                description=(
                    "NEHRP seismic site class (A-F) from Vs30. Amplification, "
                    "liquefaction probability, design spectrum."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude"},
                        "lon": {"type": "number", "description": "Longitude"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            # ==========================================================
            # Monitoring & Status
            # ==========================================================
            Tool(
                name="pews_status",
                description=(
                    "Planetary Early Warning System status. Active alerts, "
                    "validated events, data feed health, global risk summary."
                ),
                inputSchema={"type": "object", "properties": {}},
            ),
            Tool(
                name="earthquake_regions",
                description=(
                    "List earthquake monitoring regions with bounds, "
                    "seismicity rates, and current alert status."
                ),
                inputSchema={"type": "object", "properties": {}},
            ),
            Tool(
                name="data_connectors",
                description=(
                    "List all 25 data connectors with status, update frequency, "
                    "and available endpoints."
                ),
                inputSchema={"type": "object", "properties": {}},
            ),
            # ==========================================================
            # PDO Cross-Correlation Products
            # ==========================================================
            Tool(
                name="water_stress_score",
                description=(
                    "Get composite water stress score (0-100) combining groundwater "
                    "depletion, streamflow anomaly, drought severity, water quality, "
                    "infrastructure age, and demand pressure. Integrates Ghost Network "
                    "ROMP wells."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude (-90 to 90)"},
                        "lon": {"type": "number", "description": "Longitude (-180 to 180)"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="compound_risk_score",
                description=(
                    "Calculate probability of 2+ simultaneous hazards using 28 "
                    "pairwise correlation factors. Returns compound multiplier, "
                    "top 5 scenarios, and joint probabilities."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude (-90 to 90)"},
                        "lon": {"type": "number", "description": "Longitude (-180 to 180)"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="bridge_failure_risk",
                description=(
                    "Predict bridge failure risk using 8 physics-based drivers: "
                    "scour depth (HEC-18), seismic vulnerability, condition "
                    "deterioration, flood overtopping, freeze-thaw, subsidence, "
                    "traffic overload, age corrosion."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude (-90 to 90)"},
                        "lon": {"type": "number", "description": "Longitude (-180 to 180)"},
                        "nbi_rating": {
                            "type": "integer",
                            "description": "NBI condition rating 0-9 (default 5)",
                        },
                        "year_built": {
                            "type": "integer",
                            "description": "Year bridge was built (default 1986)",
                        },
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="climate_velocity",
                description=(
                    "Calculate rate of climate zone migration in km/decade. "
                    "Returns temperature velocity, precipitation velocity, "
                    "growing season shift, and analog city matching."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude (-90 to 90)"},
                        "lon": {"type": "number", "description": "Longitude (-180 to 180)"},
                        "target_year": {
                            "type": "integer",
                            "description": "Projection target year (default 2050)",
                        },
                    },
                    "required": ["lat", "lon"],
                },
            ),
            Tool(
                name="water_energy_nexus",
                description=(
                    "Score grid reliability from water-energy cross-correlation. "
                    "5 components: hydropower capacity, solar/wind generation, "
                    "thermal cooling, grid demand."
                ),
                inputSchema={
                    "type": "object",
                    "properties": {
                        "lat": {"type": "number", "description": "Latitude (-90 to 90)"},
                        "lon": {"type": "number", "description": "Longitude (-180 to 180)"},
                    },
                    "required": ["lat", "lon"],
                },
            ),
        ]

    # ------------------------------------------------------------------
    # Unified tool execution -- route via /api/v1/agents/execute
    # ------------------------------------------------------------------

    # Map tool names to their API routing info
    _TOOL_ROUTING = {
        # POST tools with lat/lon
        "georisk_score": ("POST", "/api/v1/agents/execute"),
        "earthquake_risk": ("POST", "/api/v1/agents/execute"),
        "volcano_risk": ("POST", "/api/v1/agents/execute"),
        "tsunami_risk": ("POST", "/api/v1/agents/execute"),
        "sinkhole_risk": ("POST", "/api/v1/agents/execute"),
        "landslide_risk": ("POST", "/api/v1/agents/execute"),
        "wildfire_risk": ("POST", "/api/v1/agents/execute"),
        "weather_context": ("POST", "/api/v1/agents/execute"),
        "flood_forecast": ("POST", "/api/v1/agents/execute"),
        "weather_historical": ("POST", "/api/v1/agents/execute"),
        "insurance_property_score": ("POST", "/api/v1/agents/execute"),
        "insurance_portfolio_batch": ("POST", "/api/v1/agents/execute"),
        "cat_bond_pricing": ("POST", "/api/v1/agents/execute"),
        "muni_bond_risk": ("POST", "/api/v1/agents/execute"),
        "natural_hazard_disclosure": ("POST", "/api/v1/agents/execute"),
        "climate_migration_score": ("POST", "/api/v1/agents/execute"),
        "climate_migration_destinations": ("POST", "/api/v1/agents/execute"),
        "mortgage_climate_risk": ("POST", "/api/v1/agents/execute"),
        "parametric_trigger_check": ("POST", "/api/v1/agents/execute"),
        "location_report": ("POST", "/api/v1/agents/execute"),
        "seismic_site_class": ("POST", "/api/v1/agents/execute"),
        # PDO cross-correlation products
        "water_stress_score": ("POST", "/api/v1/agents/execute"),
        "compound_risk_score": ("POST", "/api/v1/agents/execute"),
        "bridge_failure_risk": ("POST", "/api/v1/agents/execute"),
        "climate_velocity": ("POST", "/api/v1/agents/execute"),
        "water_energy_nexus": ("POST", "/api/v1/agents/execute"),
        # GET tools (no arguments)
        "pews_status": ("GET", "/api/v1/pews/status"),
        "earthquake_regions": ("GET", "/api/v1/earthquake/regions"),
        "data_connectors": ("GET", "/api/v1/data/connectors"),
    }

    @server.call_tool()
    async def call_tool(name: str, arguments: dict):
        async with httpx.AsyncClient(
            base_url=_base,
            headers=_auth_headers(),
            timeout=30.0,
        ) as client:
            try:
                routing = _TOOL_ROUTING.get(name)
                if not routing:
                    return [TextContent(
                        type="text",
                        text=f"Unknown tool: {name}",
                    )]

                method, endpoint = routing

                if method == "GET":
                    resp = await client.get(endpoint)
                else:
                    # Use unified agent execute endpoint
                    resp = await client.post(
                        "/api/v1/agents/execute",
                        json={"tool": name, "arguments": arguments},
                    )

                if resp.status_code != 200:
                    return [TextContent(
                        type="text",
                        text=f"API error {resp.status_code}: {resp.text}",
                    )]

                data = resp.json()
                return [TextContent(
                    type="text",
                    text=json.dumps(data, indent=2, default=str),
                )]

            except httpx.ConnectError:
                return [TextContent(
                    type="text",
                    text=(
                        f"Cannot connect to DeepMap AI API at "
                        f"{_base}. Is the server running?"
                    ),
                )]
            except Exception as e:
                return [TextContent(
                    type="text",
                    text=f"Error calling DeepMap AI API: {e}",
                )]

    return server


def main():
    """Entry point -- run the MCP server over stdio."""
    try:
        from mcp.server.stdio import stdio_server
    except ImportError:
        print(
            "MCP SDK not installed. Install with:\n"
            "  pip install mcp httpx\n"
        )
        raise SystemExit(1)

    import asyncio

    server = create_mcp_server()

    async def _run():
        async with stdio_server() as (read, write):
            await server.run(read, write)

    logger.info("Starting DeepMap AI MCP server (base=%s)", DEEPMAP_BASE)
    asyncio.run(_run())


if __name__ == "__main__":
    main()
