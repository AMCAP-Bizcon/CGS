from odoo import fields, models, api
import re
from datetime import datetime


class CgsFulfillmentEmailVendorKit(models.TransientModel):
    _name = 'cgs.fulfillment.email.vendor.kit'
    _inherit = ['mail.compose.message']
    _description = 'Email to Vendor Kit'

    attachment_ids = fields.Many2many(
        'ir.attachment', 'cgs_fulfillment_vendor_kit_compose_message_ir_attachment_rel',
        'wizard_id', 'attachment_id', 'Attachments')

    partner_ids = fields.Many2many(
        'res.partner', 'cgs_fulfillment_vendor_kit_mail_compose_message_res_partner_rel',
        'wizard_id', 'partner_id', 'Additional Contacts',
        domain=[('type', '!=', 'private')])

    def action_send_mail(self):
        ret = super(CgsFulfillmentEmailVendorKit, self).action_send_mail()
        selected_workflows = self.env['cgs.fulfillment.workflow'].search([('id', 'in', self.env.context.get('active_ids'))])
        for workflow in selected_workflows:
            workflow.send_notification_to_partner(event='waiting-for-state')
            updates = {
                'status': 'waiting_for_state',
                'is_ribbon': True,
                'vendor_emailed': datetime.now()
            }
            workflow.write(updates)
        return ret
