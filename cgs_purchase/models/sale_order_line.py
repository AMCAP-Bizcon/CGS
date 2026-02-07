from odoo import models, fields, api

class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    entity_type = fields.Selection(related='entity_id.entity_type', string='Entity Type')
    vendor_service_fee = fields.Monetary(compute='_compute_vendor_service_fee')
    total_line_cost = fields.Monetary(compute='_compute_vendor_service_fee')


    def _compute_vendor_service_fee(self):
        for record in self:
            vendor = record.fulfillment_workflow_id.vendor
            product_id = record.product_id
            company_id = record.company_id
            record.vendor_service_fee = 0.0
            if vendor:
                # Odoo function to get the pricelist with the minimum price for the selected vendor
                vendor_pricelist = product_id.with_company(company_id)._select_seller(partner_id=vendor, quantity=record.product_uom_qty)
                if vendor_pricelist:
                    record.vendor_service_fee = vendor_pricelist.price

            record.total_line_cost = record.expedite_cost + record.base_cost + record.vendor_service_fee