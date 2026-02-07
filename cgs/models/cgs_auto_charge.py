import logging
from odoo import models, fields


class CgsAutoCharge(models.TransientModel):
    _name = "cgs.auto.charge"
    _description = "Auto Charge"

    order_id = fields.Many2one('sale.order')

    def _get_default_payment_token(self):
        ''' Searches saved payment tokens based on contact and account.  Will only return payment if there is exactly 1
            saved for the order's contact or exactly 1 saved for the order's contact parent (account) '''
        default_token = None

        partner_id = self.order_id.partner_id

        contact_tokens = self.env['payment.token'].search([('partner_id', '=', partner_id.id)])

        contact_count = len(contact_tokens)

        if contact_count == 1:
            default_token = contact_tokens[0]

        elif contact_count < 1:
            account_tokens = self.env['payment.token'].search([('partner_id', '=', partner_id.parent_id.id)])

            account_count = len(account_tokens)

            if account_count == 1:
                default_token = account_tokens[0]

        return default_token

    def _pay_quote(self, payment_token):
        pass
