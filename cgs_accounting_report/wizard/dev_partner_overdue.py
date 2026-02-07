# -*- coding: utf-8 -*-
from odoo import models


class DevPartnerOverdueDetail(models.TransientModel):
    _inherit = 'dev.partner.overdue.detail'

    def _get_move_lines(self):
        res = super()._get_move_lines()
        return res.filtered_domain([('move_id.state', '!=', 'cancel')])

    def get_break_lines(self):
        res = super().get_break_lines()
        for val in res:
            for v in val.get('values'):
                v["date"] = v.get("date") or ""
                v["date_due"] = v.get("date_due") or ""
        return res

    def get_table_label(self):
        res = super().get_table_label()
        if self.report_type != 'simple':
            res[3] = "Amt"
        return res


class PrintPartnerOverdueBreakDown(models.AbstractModel):
    _inherit = 'report.dev_partner_overdue_report.dev_print_overdue_break'

    def _get_move_lines(self, obj):
        res = super()._get_move_lines(obj)
        return res.filtered_domain([('move_id.state', '!=', 'cancel')])
