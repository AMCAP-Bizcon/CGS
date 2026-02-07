from odoo import fields, models, api


class CgsVendorPricelistItemWizard(models.TransientModel):
    _name = "cgs.vendor.pricelist.item.wizard"
    _description = "Wizard for pricelist item"

    pricelist_wizard_id = fields.Many2one('cgs.vendor.pricelist.wizard', string="Pricelist Wizard")
    product_tmpl_id = fields.Many2one('product.template', string='Product Template')
    product_id = fields.Many2one('product.product', string='Product Variant')
    vendor_id = fields.Many2one('res.partner', string='Vendor')
    price = fields.Float(string='Price')
