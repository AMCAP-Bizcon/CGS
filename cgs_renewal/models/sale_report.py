from odoo import fields, models


class SaleReport(models.Model):
    _inherit = "sale.report"

    next_subscription_id = fields.Many2one("sale.order.line")
    auto_created = fields.Boolean()
    renewal_error = fields.Boolean()
    next_renewal_date = fields.Date()
    ar_filing_error = fields.Boolean()
    ar_filing_date = fields.Date()
    need_proforma = fields.Boolean()

    def _group_by_sale(self, groupby=''):
        res = super()._group_by_sale(groupby)
        res += """, l.next_subscription_id, l.renewal_error, l.next_renewal_date, l.ar_filing_error, l.ar_filing_date, s.need_proforma, s.auto_created"""
        return res

    def _select_additional_fields(self, fields):
        fields['next_subscription_id'] = ", l.next_subscription_id as next_subscription_id"
        fields['renewal_error'] = ", l.renewal_error as renewal_error"
        fields['next_renewal_date'] = ", l.next_renewal_date as next_renewal_date"
        fields['ar_filing_error'] = ", l.ar_filing_error as ar_filing_error"
        fields['ar_filing_date'] = ", l.ar_filing_date as ar_filing_date"
        fields['need_proforma'] = ", s.need_proforma as need_proforma"
        fields['auto_created'] = ", s.auto_created as auto_created"
        return super()._select_additional_fields(fields)