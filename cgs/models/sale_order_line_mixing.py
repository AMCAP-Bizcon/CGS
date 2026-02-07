from odoo import models, fields


class SaleOrderLineMixing(models.AbstractModel):
    _name = "sale.order.line.mixing"
    _description = "Sale order line mixing model"

    def _get_service_fee(self, uom, quantity):
        self.ensure_one()
        if not self.product_id:
            return 0
        record = self.with_context(
            partner_id=self.order_id.ordered_for_id.id,
            date=self.order_id.date_order,
            uom=uom
        )
        return record._get_service_fee_from_pricelist(record.order_id.pricelist_id, quantity)

    def _get_service_fee_from_pricelist(self, pricelist_id, quantity):
        # TODO: This method should be moved into product.pricelist,
        #  all prices components (base_cost, service_fee, expedite_fee) should have same behavior.
        service_fee = 0
        unit_price, rule_id = pricelist_id.get_product_price_rule(self.product_id, quantity, self.order_id.ordered_for_id.id)
        price_rule = self.env['product.pricelist.item'].browse(rule_id)
        if price_rule.base == 'pricelist' and price_rule.base_pricelist_id:
            service_fee = self._get_service_fee_from_pricelist(price_rule.base_pricelist_id, quantity)
        # TODO: Use price rule method to compute the price component value
        #  service_fee = price_rule._compute_price(service_fee, uom, self.product_id)
        # XXX: We are ignoring discount, margins and fixed prices.
        service_fee += price_rule.price_surcharge
        # TODO: simplify this method
        #  base_cost_plus_expedite_fee = self.product_id.standard_price
        #  service_fee = unit_price - base_cost_plus_expedite_fee
        #  base_cost = self.product_id.get_routine_product().standard_price
        #  expedite_fee = base_cost_plus_expedite_fee - base_cost
        return service_fee

    def _compute_other_costs(self):
        for record in self:
            sale_product = record.product_id
            if sale_product:
                products = self.env['product.product']
                product = products.search(
                    [
                        ('product_tmpl_id', '=', sale_product.product_tmpl_id.id),
                        ('jurisdiction_name', '=', sale_product.jurisdiction_name),
                        ('entity_type_name', '=', sale_product.entity_type_name),
                        ('filing_speed_name', '=', 'Routine'),
                        ('sub_jurisdiction_name', '=', sale_product.sub_jurisdiction_name),
                        ('jurisdiction_type_name', '=', sale_product.jurisdiction_type_name)
                    ]
                )
                if product:
                    if sale_product.jurisdiction_name is 'Routine' or sale_product.jurisdiction_name is False:
                        record.expedite_cost = 0.0
                    else:
                        record.expedite_cost = sale_product.standard_price - product.standard_price
                else:
                    record.expedite_cost = 0.0
            else:
                record.expedite_cost = 0.0
            record.base_cost = sale_product.standard_price - record.expedite_cost
            if record.base_cost < 0:
                record.base_cost = 0
