from odoo import models, fields, api
from odoo.addons.cgs_gems_integration.const import FILING_SPEED_ROUTINE


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    audit_info_id = fields.Many2one("cgs.audit.info")
    audit_gems_entity_id = fields.Char(related="audit_info_id.gems_entity_id", string="GEMS Entity ID")

    def create(self, vals):
        res = super(SaleOrderLine, self).create(vals)
        if self.env.context.get('send_gems_ar_event'):
            workflows = res.fulfillment_workflow_id
            workflows._handle_ar_event()
        return res

    def _is_expedited(self):
        return self.filing_speed_id.name and self.filing_speed_id.name != FILING_SPEED_ROUTINE




