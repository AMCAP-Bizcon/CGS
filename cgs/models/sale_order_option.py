from odoo import api, models, fields


class SaleOrderOption(models.Model):
    _name = 'sale.order.option'
    _inherit = ['sale.order.option', 'sale.order.line.mixing']

    expedite_cost = fields.Float('Expedite Cost', required=True, store=True)
    service_fee = fields.Float('Service Fee', required=True, store=True)
    base_cost = fields.Float('Base Cost', required=True, store=True)

    def _get_other_costs(self):
        record = self
        record.service_fee = record._get_service_fee(uom=record.uom_id.id, quantity=record.quantity or 1.0)
        record._compute_other_costs()

    def add_option_to_order(self):
        # This will get called when an optional product is added to an order, so override to group the new line item
        super(SaleOrderOption, self).add_option_to_order()
        order = self.order_id
        for line in order.order_line:
            if line.price_unit != line.cost + line.service_fee:
                price = line.price_unit
                line._onchange_product_id()
                # update line cost field with unit price for optional products.
                line.cost = price - line.service_fee
                line.expedite_cost = self.expedite_cost
                line.base_cost = self.base_cost
        self.order_id._group_lines()

    @api.onchange('product_id', 'uom_id', 'quantity')
    def _onchange_product_id(self):
        if not self.product_id:
            return
        product = self.product_id.with_context(
            lang=self.order_id.partner_id.lang,
        )
        self.uom_id = self.uom_id or product.uom_id
        self.name = product.get_product_multiline_description_sale()
        self._update_price_and_discount()
        self._get_other_costs()

    @api.onchange('expedite_cost', 'service_fee', 'base_cost', 'quantity')
    def _onchange_costs(self):
        for line in self:
            line.price_unit = line.base_cost + line.expedite_cost + line.service_fee
