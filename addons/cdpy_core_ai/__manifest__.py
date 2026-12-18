{
    "name": "CDPY Core AI",
    "version": "19.0.1.0.0",
    "category": "Tools",
    "author": "CD-PY",
    "summary": "Core AI client, configuration, logging and fallback layer for CDPY",
    "description": "Shared Gemini client, per-session quota, and sanitized audit.",
    "license": "LGPL-3",
    "depends": ["base", "mail"],
    "external_dependencies": {"python": ["requests", "jsonschema"]},
    "data": [
        "security/ai_security.xml",
        "security/ir.model.access.csv",
        "views/ai_log_views.xml",
        "views/res_config_settings_views.xml",
    ],
    "installable": True,
    "application": False,
}

