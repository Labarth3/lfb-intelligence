"""
notion_sync.py — Notion Page Builder & Syncer
==============================================
Reads dashboard_data.json and pushes structured content to the
Notion workspace. Run after pipeline.py or independently.

Usage:
  python notion_sync.py                     # Full sync
  python notion_sync.py --setup             # Create page structure from scratch
  python notion_sync.py --page-id <id>      # Sync to specific page
"""

import os
import json
import logging
from datetime import datetime
from pathlib import Path
import requests

try:  # Charge le fichier .env en local (sans effet sur GitHub Actions)
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

log = logging.getLogger("lfb.notion")

NOTION_API_KEY  = os.getenv("NOTION_API_KEY", "")
NOTION_VERSION  = "2022-06-28"
BASE_URL        = "https://api.notion.com/v1"
DATA_FILE       = Path("./output/dashboard_data.json")

HEADERS = {
    "Authorization": f"Bearer {NOTION_API_KEY}",
    "Notion-Version": NOTION_VERSION,
    "Content-Type": "application/json",
}

# ── NOTION BLOCK BUILDERS ─────────────────────────────────────────────────────

def heading1(text: str, color: str = "default") -> dict:
    return {"object": "block", "type": "heading_1", "heading_1": {
        "rich_text": [{"type": "text", "text": {"content": text}, "annotations": {"color": color}}]
    }}

def heading2(text: str, color: str = "default") -> dict:
    return {"object": "block", "type": "heading_2", "heading_2": {
        "rich_text": [{"type": "text", "text": {"content": text}, "annotations": {"color": color}}]
    }}

def heading3(text: str) -> dict:
    return {"object": "block", "type": "heading_3", "heading_3": {
        "rich_text": [{"type": "text", "text": {"content": text}}]
    }}

def paragraph(text: str, bold: bool = False, color: str = "default") -> dict:
    return {"object": "block", "type": "paragraph", "paragraph": {
        "rich_text": [{"type": "text", "text": {"content": text}, "annotations": {"bold": bold, "color": color}}]
    }}

def divider() -> dict:
    return {"object": "block", "type": "divider", "divider": {}}

def callout(text: str, emoji: str = "ℹ️", color: str = "gray_background") -> dict:
    return {"object": "block", "type": "callout", "callout": {
        "rich_text": [{"type": "text", "text": {"content": text}}],
        "icon": {"type": "emoji", "emoji": emoji},
        "color": color,
    }}

def bullet_item(text: str, bold_prefix: str = None) -> dict:
    rich_text = []
    if bold_prefix:
        rich_text.append({"type": "text", "text": {"content": bold_prefix + ": "}, "annotations": {"bold": True}})
    rich_text.append({"type": "text", "text": {"content": text}})
    return {"object": "block", "type": "bulleted_list_item", "bulleted_list_item": {"rich_text": rich_text}}

def table_of_contents() -> dict:
    return {"object": "block", "type": "table_of_contents", "table_of_contents": {"color": "default"}}

def toggle(title: str, children: list) -> dict:
    return {"object": "block", "type": "toggle", "toggle": {
        "rich_text": [{"type": "text", "text": {"content": title}, "annotations": {"bold": True}}],
        "children": children,
    }}

def quote(text: str) -> dict:
    return {"object": "block", "type": "quote", "quote": {
        "rich_text": [{"type": "text", "text": {"content": text}}]
    }}

def kpi_callout(label: str, value: str, sub: str = "", status: str = "green") -> dict:
    color_map = {"green": "green_background", "yellow": "yellow_background", 
                 "red": "red_background", "gray": "gray_background"}
    emoji_map = {"green": "🟢", "yellow": "🟡", "red": "🔴", "gray": "ℹ️"}
    return {"object": "block", "type": "callout", "callout": {
        "rich_text": [
            {"type": "text", "text": {"content": f"{label}\n"}, "annotations": {"color": "gray"}},
            {"type": "text", "text": {"content": value}, "annotations": {"bold": True, "color": "default"}},
            {"type": "text", "text": {"content": f"\n{sub}" if sub else ""}, "annotations": {"color": "gray", "italic": True}},
        ],
        "icon": {"type": "emoji", "emoji": emoji_map.get(status, "ℹ️")},
        "color": color_map.get(status, "gray_background"),
    }}


# ── API HELPERS ───────────────────────────────────────────────────────────────

def notion_request(method: str, endpoint: str, body: dict = None) -> dict:
    url = f"{BASE_URL}/{endpoint}"
    try:
        resp = requests.request(method, url, headers=HEADERS, json=body, timeout=30)
        resp.raise_for_status()
        return resp.json()
    except requests.exceptions.RequestException as e:
        log.error(f"Notion API error ({method} {endpoint}): {e}")
        return {}

def get_page(page_id: str) -> dict:
    return notion_request("GET", f"pages/{page_id}")

def create_page(parent_id: str, title: str, icon: str = "🔥") -> dict:
    return notion_request("POST", "pages", {
        "parent": {"page_id": parent_id},
        "icon": {"type": "emoji", "emoji": icon},
        "properties": {
            "title": {"title": [{"type": "text", "text": {"content": title}}]}
        }
    })

def append_blocks(page_id: str, blocks: list) -> dict:
    # Notion limits to 100 blocks per call
    results = []
    for i in range(0, len(blocks), 100):
        chunk = blocks[i:i+100]
        result = notion_request("POST", f"blocks/{page_id}/children", {"children": chunk})
        results.append(result)
    return results

def delete_block(block_id: str) -> dict:
    return notion_request("DELETE", f"blocks/{block_id}")

def get_block_children(block_id: str) -> list:
    data = notion_request("GET", f"blocks/{block_id}/children")
    return data.get("results", [])

def clear_page_content(page_id: str):
    """Remove all blocks from a page before re-writing."""
    children = get_block_children(page_id)
    for block in children:
        delete_block(block["id"])
    log.info(f"Cleared {len(children)} blocks from page {page_id}")


# ── DASHBOARD BUILDER ─────────────────────────────────────────────────────────

class NotionDashboard:
    """Builds and updates the Notion LFB Intelligence Dashboard."""
    
    def __init__(self, parent_page_id: str):
        self.parent_id = parent_page_id
    
    def build_blocks(self, data: dict) -> list:
        """Build the complete block structure for the dashboard page."""
        kpis      = data.get("kpis", {})
        weather   = data.get("weather", {})
        traffic   = data.get("traffic", {})
        alerts    = data.get("alerts", [])
        generated = data.get("generated_at_display", datetime.utcnow().strftime("%d %b %Y, %H:%M UTC"))
        
        sla_pct        = kpis.get("within_6min_pct", 60)
        avg_min        = kpis.get("avg_attendance_minutes", 5.90)
        adj_min        = data.get("adjusted_response_time", 5.90)
        fire_risk      = weather.get("fire_risk_index", "N/A")
        traffic_level  = traffic.get("congestion_level", "N/A")
        travel_impact  = traffic.get("estimated_travel_impact_seconds", 0)
        
        sla_status     = "red" if sla_pct < 57 else "yellow" if sla_pct < 63 else "green"
        resp_status    = "red" if avg_min > 6.2 else "yellow" if avg_min > 5.9 else "green"
        risk_status    = "red" if fire_risk == "HIGH" else "yellow" if fire_risk == "MEDIUM" else "green"
        traffic_status = "red" if traffic_level == "HIGH" else "yellow" if traffic_level == "MEDIUM" else "green"
        
        blocks = []
        
        # ── Header ──
        blocks += [
            paragraph(f"⏱ Last updated: {generated} · Auto-refreshed every 6 hours", color="gray"),
            divider(),
        ]
        
        # ── Alerts ──
        if alerts:
            for alert in alerts:
                level = alert.get("level", "MEDIUM")
                msg   = alert.get("message", "")
                emoji = "🔴" if level == "HIGH" else "🟡"
                color = "red_background" if level == "HIGH" else "yellow_background"
                blocks.append(callout(msg, emoji, color))
        else:
            blocks.append(callout("No active alerts. System operating within normal parameters.", "🟢", "green_background"))
        
        blocks.append(divider())
        
        # ── KPI Grid ──
        blocks.append(heading2("📊 Live Performance KPIs"))
        blocks += [
            kpi_callout("Average Response Time",         f"{avg_min} min", "Baseline: 5.90 min",   resp_status),
            kpi_callout("Traffic-Adjusted ETA",          f"{adj_min} min", f"+{round(travel_impact/60,2)} min from traffic",   traffic_status),
            kpi_callout("SLA Compliance (6-min target)", f"{sla_pct}%",   f"National avg: 63%",    sla_status),
            kpi_callout("Total Mobilisations (sample)",  f"{kpis.get('total_mobilisations', 'N/A'):,}", "Latest data pull", "gray"),
            kpi_callout("Avg. Travel Time",              f"{round(kpis.get('avg_travel_seconds',275)/60,2) if kpis.get('avg_travel_seconds') else 'N/A'} min", "78% of total response", "gray"),
            kpi_callout("Avg. Turnout Time",             f"{round(kpis.get('avg_turnout_seconds',77)/60,2) if kpis.get('avg_turnout_seconds') else 'N/A'} min", "22% of total response", "gray"),
        ]
        
        blocks.append(divider())
        
        # ── Weather ──
        blocks.append(heading2("🌤 Current Weather Conditions"))
        blocks += [
            bullet_item(f"{weather.get('temperature_c', 'N/A')}°C", "Temperature"),
            bullet_item(f"{weather.get('rainfall_mm', 'N/A')} mm", "Rainfall"),
            bullet_item(f"{weather.get('wind_speed_ms', 'N/A')} m/s", "Wind Speed"),
            kpi_callout("Fire Risk Index", fire_risk, f"Temp: {weather.get('temperature_c')}°C", risk_status),
            kpi_callout("Traffic Delay Risk", weather.get("traffic_delay_risk", "N/A"), "From rain/visibility", traffic_status),
            paragraph(f"Source: {weather.get('source', 'N/A')} · {weather.get('timestamp', 'N/A')}", color="gray"),
        ]
        
        blocks.append(divider())
        
        # ── Traffic ──
        blocks.append(heading2("🚦 Traffic Status"))
        blocks += [
            kpi_callout("Congestion Level", traffic_level, f"Est. +{travel_impact}s travel delay", traffic_status),
            bullet_item(f"{traffic.get('active_disruptions', 'N/A')} active disruptions (TfL)", "Road Status"),
            paragraph(f"Source: {traffic.get('source', 'N/A')}", color="gray"),
        ]
        
        blocks.append(divider())
        
        # ── Borough Breakdown ──
        blocks.append(heading2("🗺 Worst-Performing Boroughs"))
        worst = kpis.get("worst_boroughs", {})
        if worst:
            for borough, time_min in list(worst.items())[:8]:
                status = "🔴" if time_min > 6.2 else "🟡" if time_min > 6.0 else "🟠"
                blocks.append(bullet_item(f"{time_min} min {status}", borough))
        else:
            blocks.append(paragraph("Borough data not available in current pull.", color="gray"))
        
        blocks.append(divider())
        
        # ── Incident Types ──
        blocks.append(heading2("📋 Incident Type Breakdown"))
        for inc_type, pct in kpis.get("incident_type_pct", {"False Alarm": 51.9, "Special Service": 29.2, "Fire": 18.9}).items():
            bar = "█" * int(pct / 5) + "░" * (20 - int(pct / 5))
            blocks.append(bullet_item(f"{pct}%  {bar}", inc_type))
        
        blocks.append(divider())
        
        # ── Data Sources Toggle ──
        blocks.append(toggle("📡 Data Sources & Freshness", [
            paragraph("LFB Open Data: " + ("✅ Live" if kpis.get("data_freshness") == "live" else "⚠️ Cached"), color="gray"),
            paragraph("Met Office DataHub: " + ("✅ Live" if weather.get("source") == "met_office_live" else "⚠️ Estimated"), color="gray"),
            paragraph("TfL Unified API: " + ("✅ Live" if traffic.get("source") == "tfl_live" else "⚠️ Estimated"), color="gray"),
            paragraph("ONS Demographics: ✅ Embedded (Census 2021)", color="gray"),
            divider(),
            paragraph("Pipeline: LFB Intelligence Platform v2.0 · DataScientest Brigade 2", color="gray"),
        ]))
        
        return blocks
    
    def create_or_update_dashboard(self, data: dict, page_id: str = None) -> str:
        """Create or update the dashboard page in Notion."""
        
        if page_id:
            # Update existing page — clear and rewrite
            log.info(f"Updating existing Notion page: {page_id}")
            clear_page_content(page_id)
        else:
            # Create new page under parent
            log.info(f"Creating new Notion dashboard page under: {self.parent_id}")
            new_page = create_page(
                self.parent_id,
                title="🔴 LFB Live Intelligence Dashboard",
                icon="🔴"
            )
            page_id = new_page.get("id")
            if not page_id:
                log.error("Failed to create Notion page")
                return None
            log.info(f"Created Notion page: {page_id}")
        
        blocks = self.build_blocks(data)
        append_blocks(page_id, blocks)
        log.info(f"Published {len(blocks)} blocks to Notion page {page_id}")
        return page_id
    
    def setup_full_structure(self, root_page_id: str):
        """
        Create the complete Notion page structure under the root page.
        Called once during initial setup.
        """
        log.info("Setting up Notion page structure...")
        
        pages_to_create = [
            ("🔴 LFB Live Dashboard", "🔴", "live_dashboard"),
            ("📊 Core Analysis (2009–2026)", "📊", "core_analysis"),
            ("🌍 Geographic Analysis", "🌍", "geographic"),
            ("📡 External Data Cross-Analysis", "📡", "external"),
            ("💰 Cost & ROI Model", "💰", "cost_model"),
            ("🏆 UK Benchmarks", "🏆", "benchmarks"),
            ("🔮 2030 Projection", "🔮", "prediction"),
            ("✅ Recommendations", "✅", "recommendations"),
            ("📁 Methodology & Annexes", "📁", "methodology"),
        ]
        
        created = {}
        for title, icon, key in pages_to_create:
            page = create_page(root_page_id, title, icon)
            if page.get("id"):
                created[key] = page["id"]
                log.info(f"Created: {title} → {page['id']}")
        
        return created


# ── CLI ────────────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import argparse
    
    parser = argparse.ArgumentParser(description="LFB Notion Sync")
    parser.add_argument("--setup",   action="store_true", help="Create full page structure")
    parser.add_argument("--page-id", type=str,            help="Target Notion page ID for update")
    parser.add_argument("--root-id", type=str,            help="Root page ID for setup",
                        default=os.getenv("NOTION_PAGE_ID"))
    args = parser.parse_args()
    
    logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(message)s")
    
    if not NOTION_API_KEY:
        print("ERROR: NOTION_API_KEY environment variable not set")
        exit(1)
    
    if not DATA_FILE.exists():
        print(f"ERROR: Data file not found: {DATA_FILE}")
        print("Run pipeline.py first to generate dashboard_data.json")
        exit(1)
    
    data = json.loads(DATA_FILE.read_text())
    dashboard = NotionDashboard(parent_page_id=args.root_id)
    
    if args.setup:
        pages = dashboard.setup_full_structure(args.root_id)
        print("Created page structure:")
        for key, pid in pages.items():
            print(f"  {key}: {pid}")
    else:
        page_id = dashboard.create_or_update_dashboard(data, page_id=args.page_id)
        print(f"Dashboard updated: https://notion.so/{page_id.replace('-','') if page_id else 'error'}")
