# -*- coding: utf-8 -*-
from odoo import models


class PaymentTransaction(models.Model):
    _inherit = 'payment.transaction'

    def _create_payment(self, **extra_create_values):
        if self.acquirer_reference:
            extra_create_values = extra_create_values or {}
            extra_create_values.setdefault('payment_reference', self.acquirer_reference)
        super()._create_payment(**extra_create_values)