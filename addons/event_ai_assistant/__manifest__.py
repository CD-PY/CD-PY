{
    "name": "Event AI Assistant",
    "version": "19.0.1.0.0",
    "category": "Marketing/Events",
    "summary": "AI Assistant integration for Event management and CRM on Odoo 18",
    "license": "LGPL-3",
    "depends": ["base", "mail", "event", "crm"],
    "data": [
        "security/ir.model.access.csv",
        "views/event_ai_assistant_views.xml",
        "views/event_event_views.xml",
        "views/event_registration_views.xml",
        "views/crm_lead_views.xml",
    ],
    "installable": True,
    "application": True,
}

