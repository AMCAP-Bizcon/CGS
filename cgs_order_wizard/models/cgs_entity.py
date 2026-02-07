from odoo import api, fields, models


class EntityEntity(models.Model):
    _inherit = "cgs.entity"

    unmanaged = fields.Boolean(string=' Unmanaged ')

    def get_or_create_unmanaged_entity(self, account_id, name):
        name = f'{name} (unmanaged)'
        entity = self.env['cgs.entity'].with_context(active_test=False).search([
            ('account_id', '=', account_id.id),
            ('name', '=', name),
            ('entity_type', '=', 'Corp'),
            ('unmanaged', '=', True),
        ], limit=1)
        if not entity:
            entity = self.env['cgs.entity'].create(
                dict(account_id=account_id.id, name=name,
                     entity_type='Corp', unmanaged=True, active=False))
        return entity
