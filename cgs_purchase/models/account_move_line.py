from odoo import models, fields, api, _


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    order_line_name = fields.Char(related='sale_line_ids.item_number')
    order_id = fields.Many2one(related='sale_line_ids.order_id')
    entity_id = fields.Many2one(related='order_id.entity_id')
    entity_type = fields.Selection(related='order_id.entity_id.entity_type')
    vendor_service_fee = fields.Monetary(compute='_compute_costs', store=True, default=0)
    price_editable = fields.Boolean(compute='_compute_price_editable')
    fulfillment_workflow_id = fields.Many2one('cgs.fulfillment.workflow')
    auto_created_vendor_discrepancy_line = fields.Boolean(default=False)

    def _compute_price_editable(self):
        for line in self:
            line.price_editable = False
            if not line.fulfillment_workflow_id:
                line.price_editable = True

    @api.onchange('vendor_service_fee', 'base_cost', 'expedite_cost')
    def _onchange_costs(self):
        for line in self:
            if line.price_editable:
                line.price_unit = line.vendor_service_fee + line.base_cost + line.expedite_cost

    @api.depends("sale_line_ids.expedite_cost", "sale_line_ids.base_cost", "sale_line_ids.service_fee", "sale_line_ids.vendor_service_fee")
    def _compute_costs(self):
        super(AccountMoveLine, self)._compute_costs()
        for record in self:
            if record.fulfillment_workflow_id:
                record.vendor_service_fee = sum(record.sale_line_ids.mapped("vendor_service_fee"))




