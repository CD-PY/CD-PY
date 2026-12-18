{
    "name": "CDPY Event Workflow",
    "version": "19.0.1.0.0",
    "category": "Marketing/Events",
    "summary": "6-stage event workflow, G1-G5 gates, dashboard and BTC Chatter assistant",
    "author": "CD-PY Group HOW",
    "license": "LGPL-3",
    "depends": ["cdpy_core_ai", "event", "website_event", "event_sale"],
    "data": [
        "security/ir.model.access.csv",
        "views/event_btc_assistant_views.xml",
    ],
    "installable": True,
    "application": False,
}
