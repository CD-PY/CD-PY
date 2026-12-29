from odoo import _, fields, models


class CdpyBtcAssistantWizard(models.TransientModel):
    _name = "cdpy.btc.assistant.wizard"
    _description = "Wizard Hỏi Trợ lý AI cho Ban tổ chức"

    event_id = fields.Many2one(
        "event.event",
        string="Sự kiện",
        required=True,
        readonly=True,
    )
    question = fields.Text(
        string="Câu hỏi cho Trợ lý AI",
        default="Tóm tắt tiến độ bán vé, số người check-in và các hạng mục còn thiếu của sự kiện.",
        required=True,
    )

    def action_submit_question(self):
        self.ensure_one()
        self.event_id.action_ask_btc_assistant(question=self.question)
        return {"type": "ir.actions.act_window_close"}

