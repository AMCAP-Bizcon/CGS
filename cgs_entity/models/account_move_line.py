from odoo import models, fields


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    order_id = fields.Many2one(related='sale_line_ids.order_id')
    line_entity_id = fields.Many2one(related='sale_line_id.entity_id')

    def get_sorted_records(self):
        is_ucc = self.filtered(lambda line: line.product_id.is_ucc_product())
        if is_ucc:
            return super(AccountMoveLine, self).get_sorted_records()
        #Get not UCC invoice lines sorted by: entity, jurisdiction and service
        return self.sorted(lambda item: (item.line_entity_id.name or '', item.jurisdiction or '', item.product_template_id.name or ''))

    def _get_invoice_csv_report_fields(self):
        res = super()._get_invoice_csv_report_fields()
        # Add Entity field in the second position (column).
        res.insert(1, "line_entity_id")
        return res