from odoo import models, fields, api


class Partner(models.Model):
    _inherit = 'res.partner'

    custom_field_ids = fields.One2many(
        'cgs.custom.field',
        'partner_id',
        string='Custom Field Values'
    )

    inherited_custom_field_ids = fields.One2many(
        'cgs.custom.field',
        compute='_compute_inherited_custom_fields',
        string='All Custom Fields',
        store=False,
    )

    @api.depends('parent_id.custom_field_ids')
    def _compute_inherited_custom_fields(self):
        for partner in self:
            partner.inherited_custom_field_ids = partner.parent_id.custom_field_ids

    def action_open_custom_field_wizard(self):
        return {
            'type': 'ir.actions.act_window',
            'name': 'Add Custom Field',
            'res_model': 'cgs.custom.fields.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': {
                'default_target_model': self._name,
                'default_partner_id': self.id,
            },
        }
