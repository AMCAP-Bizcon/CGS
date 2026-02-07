from odoo import fields, models


class CgsVendorPriceListBulkUpdatePrice(models.TransientModel):
    _name = 'cgs.vendor.price.list.bulk.update.price'
    _description = 'Update vendor price lists'

    price = fields.Float('Price', default=0.0, required=True, help="The price to purchase a product")

    @property
    def product_supplierinfo_ids(self):
        return self.env['product.supplierinfo'].browse(self._context.get('active_ids', []))

    def update_price(self):
        self.product_supplierinfo_ids.write({"price": self.price})
        return {'type': 'ir.actions.act_window_close'}
