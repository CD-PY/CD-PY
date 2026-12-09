from odoo import fields, models


class CrmLead(models.Model):
    _inherit = "crm.lead"

    ai_summary = fields.Text(string="AI Summary", readonly=True)

