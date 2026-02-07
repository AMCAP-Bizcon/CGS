from odoo import models, fields


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    audit_info_id = fields.Many2one("cgs.audit.info")
    audit_entity_name = fields.Char(related="audit_info_id.entity_name", string="Audit Entity Name")
    audit_fulfillment_id = fields.Many2one("cgs.fulfillment.audit")
    audit_workflow_status = fields.Selection(related='audit_fulfillment_id.audit_workflow_status', copy=False)

    def _create_fulfillment(self):
        fulfillment_model = self.product_template_id.fulfillment_model
        if fulfillment_model != 'cgs.fulfillment.audit':
            return super(SaleOrderLine, self)._create_fulfillment()

        line = self
        fulfillment = self.env[fulfillment_model].sudo().create({
            'audit_info_id': line.audit_info_id.id,
            'order_line_id': line.id,
        })
        line.audit_fulfillment_id = fulfillment.id

    def _cancel(self, cancel_unit=True):
        super(SaleOrderLine, self)._cancel(cancel_unit)
        fulfillment = self.audit_fulfillment_id
        if fulfillment and fulfillment.status != 'cancelled':
            fulfillment.write({
                'status': 'cancelled',
                'audit_workflow_status': '50_cancelled'
            })
