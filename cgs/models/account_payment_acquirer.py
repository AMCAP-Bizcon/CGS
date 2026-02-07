# -*- coding: utf-8 -*-
from odoo import models


class PaymentAcquirer(models.Model):
    _inherit = 'payment.acquirer'

    def get_base_url(self, **extra_create_values):
        result = super().get_base_url()
        if result == self.env['ir.config_parameter'].sudo().get_param('web.base.url'):
            result = self.env['ir.config_parameter'].sudo().get_param('cgs.payment_base_url')
        return result
