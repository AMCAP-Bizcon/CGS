from odoo import fields, models, api
import re
from datetime import datetime


class CgsFulfillmentEmailEvidence(models.TransientModel):
    _name = 'cgs.fulfillment.email.vendor'
    _inherit = ['mail.compose.message']
    _description = 'Email to Vendor'

    attachment_ids = fields.Many2many(
        'ir.attachment', 'cgs_fulfillment_vendor_mail_compose_message_ir_attachments_rel',
        'wizard_id', 'attachment_id', 'Attachments')

    partner_ids = fields.Many2many(
        'res.partner', 'cgs_fulfillment_vendor_mail_compose_message_res_partner_rel',
        'wizard_id', 'partner_id', 'Additional Contacts',
        domain=[('type', '!=', 'private')])

    due_date = fields.Date(required=True, string="Due Date")

    @api.onchange('due_date')
    def _onchange_due_date(self):
        if self.due_date:
            self.body = re.sub('<span id="DUE_DATE">(.*?)</span>', f'<span id="DUE_DATE">{self.due_date}</span>', self.body)

    def action_send_mail(self):
        ret = super(CgsFulfillmentEmailEvidence, self).action_send_mail()
        selected_workflows = self.env['cgs.fulfillment.workflow'].search([('id', 'in', self.env.context.get('active_ids'))])
        for workflow in selected_workflows:
            workflow.status = 'waiting_for_state'
            workflow.send_notification_to_partner(event='waiting-for-state')
            workflow.is_ribbon = True
            workflow.vendor_emailed = datetime.now()
            attachment_id = [self._context.get('attachment_id')] if self._context.get('attachment_id') else []
            workflow._get_subtask().message_post(body=self.body, subject=self.subject, attachment_ids=attachment_id)
        return ret
