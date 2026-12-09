from odoo import fields, models


class EventAiAssistant(models.Model):
    _name = "event.ai.assistant"
    _description = "Event AI Assistant"

    name = fields.Char(string="Name", required=True)
    event_id = fields.Many2one("event.event", string="Event")

