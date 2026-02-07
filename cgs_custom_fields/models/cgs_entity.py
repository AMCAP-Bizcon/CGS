from odoo import api, fields, models


class CgsEntity(models.Model):
    _name = 'cgs.entity'
    _inherit = ['cgs.entity', 'cgs.custom.field.mixin']

    def _get_custom_field_context(self):
        context = super()._get_custom_field_context()
        context['ordered_for_id'] = self.account_id.id
        return context
