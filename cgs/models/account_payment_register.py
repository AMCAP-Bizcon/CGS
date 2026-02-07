# -*- coding: utf-8 -*-
from odoo import models, fields, api, _


class AccountPaymentRegister(models.TransientModel):
    _inherit = 'account.payment.register'

    check_no = fields.Char(string="Check # / Ref #")

    # This method is overridden so that the available payment methods are calculated via the base model, but the
    # payment method must be explicitly selected to the user must choose rather than defaulting to first available
    # https://corpcreations.atlassian.net/browse/GLXY-1299
    def _compute_payment_method_line_id(self):
        super(AccountPaymentRegister, self)._compute_payment_method_line_id()
        for wizard in self:
            wizard.payment_method_line_id = False
    
    def _create_payment_vals_from_batch(self, batch_result):
        res = super(AccountPaymentRegister, self)._create_payment_vals_from_batch(batch_result)
        if self.check_no:
           res['ref'] += ' %s' % self.check_no
        return res

    def _create_payment_vals_from_wizard(self):
        payment_vals = super(AccountPaymentRegister, self)._create_payment_vals_from_wizard()
        if self.check_no:
            payment_vals['ref'] += ' %s' % self.check_no
        return payment_vals
