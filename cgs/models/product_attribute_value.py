from odoo import models


class ProductAttributeValue(models.Model):
    _inherit = 'product.attribute.value'
    _order = 'name'

    def name_get(self):
        if not self._context.get('show_attribute', True):
            return super(ProductAttributeValue, self).name_get()
        return [(value.id,  value.name) for value in self]
