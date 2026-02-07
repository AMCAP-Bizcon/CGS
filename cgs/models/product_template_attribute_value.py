from odoo import models


class ProductTemplateAttributeValue(models.Model):
    _inherit = "product.template.attribute.value"

    def name_get(self):
        return [(value.id, value.name) for value in self]
