from odoo import fields, models


class EventEvent(models.Model):
    _inherit = "event.event"

    ai_summary = fields.Text(string="AI Summary", readonly=True)
