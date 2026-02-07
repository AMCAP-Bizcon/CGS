
from odoo import models, fields


class SaleReport(models.Model):
    _inherit = "sale.report"

    project_id = fields.Many2one('cgs.project')

    def _group_by_sale(self, groupby=''):
        res = super()._group_by_sale(groupby)
        res += """, s.project_id"""
        return res

    def _select_additional_fields(self, fields):
        fields['project_id'] = ", s.project_id as project_id"
        return super()._select_additional_fields(fields)
