from odoo import models, fields
from odoo.exceptions import ValidationError

class ActionRequiredNoteWizard(models.TransientModel):
    _name = "cgs.fulfillment.action.required"
    _description = "Wizard for Internal Use Notes"
    _inherit = ["mail.thread", "mail.activity.mixin"]

    note = fields.Text("Note", required=True)

    def action_save(self):
        active_id = self.env.context.get("active_id")
        active_model = self.env.context.get("active_model")
        if active_id and active_model:
            record = self.env[active_model].browse(active_id)
            if len(self.note) < 5:
                raise ValidationError("Minimum 5 characters should be specified.")
            record.message_post(body=self.note, subtype_xmlid="mail.mt_note")
        return {"type": "ir.actions.act_window_close"}