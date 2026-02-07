# -*- coding: utf-8 -*-
from odoo import models, fields, api


class AccountPayment(models.Model):
    _inherit = 'account.payment'

    short_ref = fields.Char(compute="_compute_short_ref", string="Memo", store=True)

    @api.depends("ref")
    def _compute_short_ref(self):
        for record in self:
            record.short_ref = (record.ref or "")[-28:]
