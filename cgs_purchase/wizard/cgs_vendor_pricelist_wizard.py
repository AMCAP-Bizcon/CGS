from odoo import fields, models
from odoo.exceptions import UserError

class CgsVendorPricelistWizard(models.TransientModel):
    _name = "cgs.vendor.pricelist.wizard"
    _description = "Wizard for bulk creation of pricelists"

    vendor_id = fields.Many2one(
        'res.partner',
        'Vendor',
        required=True,
        domain=[('cgs_type', '=', 'vendor')]
    )

    price = fields.Float(
        'Vendor Service Fee',
        default=0.0,
        required=True
    )

    product_variant_ids = fields.Many2many('product.product')

    pricelist_rule_ids = fields.One2many(
        'cgs.vendor.pricelist.item.wizard',
        'pricelist_wizard_id'
    )


    """Create vendor pricelist rules
    
    This method create pricelist rules for selected variants
    and redirect the user to pricelist rules listing 
    filtered for the selected vendor
    
    Raises:
        UserError: If no pricelist rules are configured.

    Returns:
        dict: Action to open the created vendor pricelists.
    """

    def create_pricelists(self):
        if not len(self.pricelist_rule_ids):
            raise UserError("No pricelist rules configured. Build atleast one and click create")

        for line in self.pricelist_rule_ids:
            self.env['product.supplierinfo'].create({
                'name': line.vendor_id.id,
                'product_tmpl_id': line.product_tmpl_id.id,
                'product_id': line.product_id.id,
                'min_qty': 1,
                'price': line.price,
                'currency_id':  self.env.company.currency_id.id,
                'company_id': False
            })

        if self.env.context.get('redirect', True):
            return {
                'name': 'Vendor Pricelists',
                'type': 'ir.actions.act_window',
                'view_mode': 'tree,form',
                'res_model': 'product.supplierinfo',
                'domain': [('name', '=', self.vendor_id.id)],
                'context': {
                    'visible_product_tmpl_id': False
                },
            }

    """Build vendor pricelist rules for selected variants
    so that users can review before creating them

    This method performs the following actions:
    1. Removes any existing pricelist rule items for the current wizard
    2. Creates new pricelist rule items for each selected product variant
    3. Populates rule items with default price and minimum quantity

    Returns:
            dict: Action to open the created vendor pricelists.
    """
    def build_pricelists(self):
        self.pricelist_rule_ids.unlink()
        for product_id in self.product_variant_ids:
            self.env['cgs.vendor.pricelist.item.wizard'].create({
                'pricelist_wizard_id': self.id,
                'product_tmpl_id': product_id.product_tmpl_id.id,
                'product_id': product_id.id,
                'vendor_id': self.vendor_id.id,
                'price': self.price,
            })
        return {
            'type': 'ir.actions.act_window',
            'res_model': self._name,
            'name': 'Configure Pricelist Rules',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new'
        }
