from odoo import fields, models


class EventRegistration(models.Model):
    _inherit = "event.registration"

    ai_summary = fields.Text(string="AI Summary", readonly=True)

