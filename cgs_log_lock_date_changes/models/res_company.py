# -*- coding: utf-8 -*-
from odoo import fields, models


class ResCompany(models.Model):
    _inherit = 'res.company'

    lock_date_tracking_ids = fields.One2many('lock.date.tracking', 'company_id', readonly=True)

    def write(self, values):
        res = super().write(values)
        lock_date_values = {k: v for k, v in values.items() if k in ('period_lock_date', 'fiscalyear_lock_date', 'tax_lock_date')}
        if lock_date_values:
            self.lock_date_tracking_ids = [fields.Command.create(lock_date_values)]
        return res
