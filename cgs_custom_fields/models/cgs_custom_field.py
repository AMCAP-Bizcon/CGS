from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs_custom_fields.const import TARGET_MODELS, INPUT_TYPES, EXPORT


class CgsCustomField(models.Model):
    _name = 'cgs.custom.field'
    _description = 'Custom Fields for Partner'
    _order = 'name'

    name = fields.Char('Custom Field Name', required=True)
    description = fields.Text('Description', required=True)
    partner_id = fields.Many2one('res.partner', string='Partner', required=True, ondelete='cascade')
    field_type = fields.Selection(INPUT_TYPES, string='Input Type', required=True, default='text')

    is_active = fields.Boolean('Active', default=True)

    export_ids = fields.Many2many('cgs.custom.field.export', string='Available for export')

    target_model = fields.Selection(TARGET_MODELS, string='Target Template', required=True)

    parent_field_id = fields.Many2one(
        'cgs.custom.field',
        string='Parent Custom Field',
        domain="[('field_type', '=', 'dropdown'), ('target_model', '=', target_model), ('id', '!=', id)]"
    )

    option_ids = fields.One2many('cgs.custom.field.option', 'field_id', string='Options')

    @api.constrains('description')
    def _check_description_length(self):
        for record in self:
            if record.description and len(record.description) > 1000:
                raise ValidationError('The description cannot exceed 1000 characters.')

    @api.constrains('parent_field_id')
    def _check_parent_field(self):
        for record in self:
            if record.parent_field_id:
                if record.parent_field_id.field_type != 'dropdown':
                    raise ValidationError("Parent field must be of type 'Dropdown'")
                if record.parent_field_id.target_model != record.target_model:
                    raise ValidationError("Parent field must belong to the same target model")
                if self._check_circular_dependency(record):
                    raise ValidationError("Circular dependency detected in parent-child relationship")

    def _check_circular_dependency(self, record, visited=None):
        if visited is None:
            visited = set()

        if record.id in visited:
            return True

        visited.add(record.id)

        if record.parent_field_id:
            return self._check_circular_dependency(record.parent_field_id, visited)

        return False

    def action_show_options(self):
        self.ensure_one()
        is_editable = self.env.context.get('is_editable', True)
        if is_editable:
            views = [(self.env.ref('cgs_custom_fields.view_cgs_custom_field_option_tree_editable').id, 'tree')]
        else:
            views = [(self.env.ref('cgs_custom_fields.view_cgs_custom_field_option_tree').id, 'tree')]
        return {
            'type': 'ir.actions.act_window',
            'name': f'Values for {self.name}',
            'res_model': 'cgs.custom.field.option',
            'view_mode': 'tree',
            'views': views,
            'target': 'new',
            'domain': [('field_id', '=', self.id)],
            'context': {
                'default_field_id': self.id,
                'default_parent_field_id': self.parent_field_id.id
            },
        }


class CgsCustomFieldOption(models.Model):
    _name = 'cgs.custom.field.option'
    _description = 'Custom Field Options'
    _rec_name = 'value'

    value = fields.Char('Option Value', required=True)
    field_id = fields.Many2one('cgs.custom.field', string='Field', required=True, ondelete='cascade')
    parent_option_id = fields.Many2one('cgs.custom.field.option', string='Parent Option')


class CgsCustomFieldValue(models.Model):
    _name = 'cgs.custom.field.value'
    _description = 'Custom Field Values'

    field_id = fields.Many2one('cgs.custom.field', string='Field', required=True, ondelete='cascade')
    value_text = fields.Text('Text Value')
    value_selection = fields.Char('Selection Value')
    value_boolean = fields.Boolean('Checkbox')
    target_model = fields.Selection([
        ('sale.order', 'Sale Order'),
        ('cgs.entity', 'CGS Entity')
    ], string='Target Model', related='field_id.target_model', store=True)
    field_type = fields.Selection(
        related='field_id.field_type',
        store=True,
        string='Field Type'
    )

    res_model = fields.Char('Resource Model', required=True)
    res_id = fields.Integer('Resource ID', required=True)

    _sql_constraints = [
        ('unique_field_record', 'unique(field_id, res_model, res_id)',
         'Field value must be unique per record!')
    ]


class CgsCustomFieldExport(models.Model):
    _name = 'cgs.custom.field.export'
    _description = 'Custom Field Export Options'
    _rec_name = 'name'

    name = fields.Char(string='Export')
