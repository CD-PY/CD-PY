{
    "name": "CDPY CRM Automation",
    "version": "19.0.1.0.0",
    "category": "Sales/CRM",
    "summary": "Automated CRM lead extraction, chat sentiment analysis and promo drafts",
    "author": "CD-PY Group HOW",
    "license": "LGPL-3",
    "depends": [
        "cdpy_core_ai",
        "cdpy_ai_livechat",
        "crm",
        "event_crm",
        "event",
        "event_product",
        "mail",
    ],
    "data": [
        "security/ir.model.access.csv",
        "data/sentiment_exemplar_data.xml",
        "data/sentiment_cron.xml",
        "views/sentiment_views.xml",
        "views/sentiment_exemplar_views.xml",
        "views/website_event_rating_templates.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "cdpy_crm_automation/static/src/frontend/event_chatbox_rating.css",
            "cdpy_crm_automation/static/src/frontend/event_chatbox_rating.js",
        ],
        "web.assets_backend": [
            "cdpy_crm_automation/static/src/backend/livechat_sentiment_bar.js",
            "cdpy_crm_automation/static/src/backend/livechat_sentiment_bar.xml",
        ],
    },
    "demo": ["demo/demo_leads.xml"],
    "installable": True,
    "application": False,
}
