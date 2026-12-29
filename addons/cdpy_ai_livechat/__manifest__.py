{
    "name": "CDPY AI Livechat",
    "version": "19.0.1.0.0",
    "category": "Website/Live Chat",
    "author": "CD-PY Group HOW",
    "summary": "Public /event AI livechat Q&A with event_id context and human handover",
    "license": "LGPL-3",
    "depends": [
        "cdpy_core_ai",
        "event",
        "website_event",
        "event_product",
        "im_livechat",
        "website_livechat",
        "mail",
    ],
    "data": [
        "security/livechat_security.xml",
        "security/ir.model.access.csv",
        "views/discuss_channel_views.xml",
        "views/im_livechat_channel_views.xml",
        "views/website_event_templates.xml",
    ],
    "assets": {
        "web.assets_frontend": [
            "cdpy_ai_livechat/static/src/css/event_ai_chatbox.css",
            "cdpy_ai_livechat/static/src/js/event_ai_chatbox.js",
        ],
        "web.assets_backend": [
            "cdpy_ai_livechat/static/src/backend/livechat_session_bar.js",
            "cdpy_ai_livechat/static/src/backend/livechat_session_bar.xml",
        ],
    },
    "installable": True,
    "application": False,
}
