from odoo import api, fields, models


class SaleOrder(models.Model):
    _name = 'sale.order'
    _inherit = ['sale.order', 'cgs.custom.field.mixin']

    def _get_custom_field_context(self):
        context = super()._get_custom_field_context()
        context['ordered_for_id'] = self.ordered_for_id.id
        return context
