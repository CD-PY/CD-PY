{
    "name": "CDPY Event Workflow",
    "version": "19.0.1.0.0",
    "category": "Marketing/Events",
    "summary": "6-stage event workflow, G1-G5 gates, dashboard and BTC Chatter assistant",
    "author": "CD-PY Group HOW",
    "license": "LGPL-3",
    "depends": ["cdpy_core_ai", "event", "website_event", "mail", "calendar"],
    "data": [
        "security/cdpy_event_workflow_security.xml",
        "security/ir.model.access.csv",
        "data/event_stage_data.xml",
        "views/event_gate_views.xml",
        "views/event_ticket_refund_views.xml",
        "views/event_btc_assistant_views.xml",
        "views/btc_copilot_views.xml",
    ],
    "assets": {
        "web.assets_backend": [
            "cdpy_event_workflow/static/src/backend/btc_unified_chatbox.css",
            "cdpy_event_workflow/static/src/backend/btc_unified_chatbox.js",
            "cdpy_event_workflow/static/src/backend/btc_unified_chatbox.xml",
        ],
    },
    "demo": ["demo/demo_events.xml"],
    "installable": True,
    "application": False,
}
