from odoo import models, fields

class PricelistItemUpdateWizard(models.Model):
    _name = 'pricelist.item.wizard'
    _description = 'Pricelist Item Update Wizard'

    price_surcharge = fields.Float('Service Fee')
    product_pricelist_item_ids = fields.Many2many('product.pricelist.item')

    def update_record(self):
        self.product_pricelist_item_ids.write({
            'price_surcharge': self.price_surcharge
        })

class CustomPricelistItem(models.Model):
    _inherit = 'product.pricelist.item'

    def action_mass_pricelist_item_update(self):
        return {
            'name': 'Bulk Update Pricelist Rules',
            'res_model': 'pricelist.item.wizard',
            'view_mode': 'form',
            'context': {
                'default_product_pricelist_item_ids':
                [(6, 0, self.env.context.get('active_ids'))]
            },
            'view_id': self.env.ref(
                'cgs_price_management.pricelist_item_wizard_form').id,
            'target': 'new',
            'type': 'ir.actions.act_window'
        }
