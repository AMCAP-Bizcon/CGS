from odoo import models, fields, Command, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs_custom_fields.const import TARGET_MODELS, INPUT_TYPES


class CgsCustomFieldsWizard(models.TransientModel):
    _name = 'cgs.custom.fields.wizard'
    _description = 'Custom Fields'

    name = fields.Char(string='Custom Field Name', required=True)

    description = fields.Text(string='Description', required=True)

    type = fields.Selection(INPUT_TYPES, string='Input Type', required=True, default='text')

    target_template = fields.Selection(TARGET_MODELS, string='Target Template', required=True)

    partner_id = fields.Many2one('res.partner', string='Partner', readonly=True)

    parent_field_id = fields.Many2one(
        'cgs.custom.field',
        string='Parent Custom Field',
        domain="[('field_type', '=', 'dropdown'), ('target_model', '=', target_template), ('id', '!=', id), "
               "('partner_id', '=', partner_id)] "
    )

    option_ids = fields.One2many('cgs.custom.fields.options.wizard', 'field_id', string='Dropdown Values List')

    export_ids = fields.Many2many('cgs.custom.field.export', string='Available for export')

    @api.constrains('description')
    def _check_description_length(self):
        for record in self:
            if record.description and len(record.description) > 1000:
                raise ValidationError('The description cannot exceed 1000 characters.')

    def action_save(self):
        custom_field = self.env['cgs.custom.field'].create({
            'name': self.name,
            'description': self.description,
            'partner_id': self.partner_id.id if self.partner_id else False,
            'field_type': self.type,
            'is_active': True,
            'export_ids': [Command.set(self.export_ids.ids)],
            'target_model': self.target_template,
            'parent_field_id': self.parent_field_id.id if self.parent_field_id else False,
        })

        if self.type == 'dropdown' and self.option_ids:
            for opt in self.option_ids:
                self.env['cgs.custom.field.option'].create({
                    'value': opt.name,
                    'field_id': custom_field.id,
                    'parent_option_id': opt.parent_option_id.id if opt.parent_option_id else False,
                })


class CgsCustomFieldsOptionsWizard(models.TransientModel):
    _name = 'cgs.custom.fields.options.wizard'
    _description = 'Custom fields Options'

    name = fields.Char(string='Value')
    parent_option_id = fields.Many2one('cgs.custom.field.option', string='Value Association to Parent Custom Field')
    field_id = fields.Many2one('cgs.custom.fields.wizard', string='Field', required=True)
