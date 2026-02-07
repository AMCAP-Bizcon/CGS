from odoo import models, fields, api, Command


class CustomFieldValueWizard(models.TransientModel):
    _name = 'custom.field.value.wizard'
    _description = 'Set Custom Field Values'

    line_ids = fields.One2many('custom.field.value.wizard.line', 'wizard_id', string='Fields')

    @api.model
    def default_get(self, fields_list):
        res = super().default_get(fields_list)
        res_id = self.env.context.get('res_id')

        res_model = self.env.context.get('res_model')
        partner_id = self.env.context.get('ordered_for_id')

        if not (res_id and res_model and partner_id):
            return res

        field_lines = []
        value_model = self.env['cgs.custom.field.value']
        res_partner = self.env['res.partner'].browse(partner_id)
        custom_fields = (res_partner.custom_field_ids | res_partner.parent_id.custom_field_ids).filtered(
            lambda f: f.target_model == res_model and f.is_active
        ).sorted(key=lambda f: f.id)

        for field in custom_fields:
            value = value_model.search([
                ('field_id', '=', field.id),
                ('res_model', '=', res_model),
                ('res_id', '=', res_id),
            ], limit=1)

            value_selection_id = False
            if value and value.value_selection:
                option = self.env['cgs.custom.field.option'].search([
                    ('field_id', '=', field.id),
                    ('value', '=', value.value_selection)
                ], limit=1)
                value_selection_id = option.id if option else False

            field_lines.append(Command.create({
                'field_id': field.id,
                'field_type': field.field_type,
                'value_text': value.value_text if value else '',
                'value_selection': value_selection_id,
                'value_boolean': value.value_boolean
            }))

        res['line_ids'] = field_lines
        return res

    def action_save(self):
        res_model = self.env.context.get('res_model')
        res_id = self.env.context.get('res_id')

        for line in self.line_ids:
            if not line.field_id:
                continue

            existing = self.env['cgs.custom.field.value'].search([
                ('res_model', '=', res_model),
                ('res_id', '=', res_id),
                ('field_id', '=', line.field_id.id),
            ], limit=1)

            if existing:
                if line.field_type == 'text':
                    existing.value_text = line.value_text
                    existing.value_selection = False
                    existing.value_boolean = False
                elif line.field_type == 'checkbox':
                    existing.value_boolean = line.value_boolean
                    existing.value_text = False
                    existing.value_selection = False
                else:
                    existing.value_selection = line.value_selection.value if line.value_selection else False
                    existing.value_text = False
                    existing.value_boolean = False
            else:
                self.env['cgs.custom.field.value'].create({
                    'res_model': res_model,
                    'res_id': res_id,
                    'field_id': line.field_id.id,
                    'value_text': line.value_text if line.field_type == 'text' else False,
                    'value_selection': line.value_selection.value if line.field_type == 'dropdown' and line.value_selection else False,
                })

        return {'type': 'ir.actions.act_window_close'}


class CustomFieldValueWizardLine(models.TransientModel):
    _name = 'custom.field.value.wizard.line'
    _description = 'Field Line in Custom Field Wizard'
    _order = 'field_id asc'

    wizard_id = fields.Many2one('custom.field.value.wizard', required=True, ondelete='cascade')
    field_id = fields.Many2one('cgs.custom.field', string='Custom Field', required=True)
    field_type = fields.Selection(related='field_id.field_type', store=False)

    value_text = fields.Text('Text Value')
    value_selection = fields.Many2one(
        'cgs.custom.field.option',
        string='Dropdown Value',
        domain="[('id', 'in', value_selection_domain_ids)]",  # use this for dynamic domain
    )
    value_boolean = fields.Boolean('Boolean')

    value_selection_domain_ids = fields.Many2many(
        'cgs.custom.field.option',
        string='Allowed Options',
        compute='_compute_value_selection_domain_ids',
        store=False,
    )

    parent_line_id = fields.Many2one(
        'custom.field.value.wizard.line',
        compute='_compute_parent_line',
        store=False
    )

    @api.depends('wizard_id.line_ids.field_id')
    def _compute_parent_line(self):
        for line in self:
            line.parent_line_id = False
            parent_field = line.field_id.parent_field_id
            if parent_field:
                parent_line = line.wizard_id.line_ids.filtered(
                    lambda l: l.field_id.id == parent_field.id
                )
                line.parent_line_id = parent_line[0] if parent_line else False

    @api.depends('wizard_id.line_ids.value_selection')
    def _compute_value_selection_domain_ids(self):
        for line in self:
            domain = [('field_id', '=', line.field_id.id)]
            parent_value = None
            for parent_line in line.wizard_id.line_ids:
                if parent_line.field_id == line.field_id.parent_field_id:
                    parent_value = parent_line.value_selection
                    break

            if parent_value:
                domain.append(('parent_option_id', '=', parent_value.id))
            else:
                domain.append(('parent_option_id', '=', False))
            line.value_selection_domain_ids = self.env['cgs.custom.field.option'].search(domain)

    @api.onchange('value_selection')
    def _onchange_value_selection_update_children(self):
        for line in self:
            children = line.wizard_id.line_ids.filtered(
                lambda l: l.field_id.parent_field_id == line.field_id
            )
            for child in children:
                child._compute_value_selection_domain_ids()
                if child.value_selection and child.value_selection not in child.value_selection_domain_ids:
                    child.value_selection = False
