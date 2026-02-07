from odoo import models, fields, api

class ConditionDetailsWizard(models.TransientModel):
    _name = 'cgs.condition.details.wizard'
    _description = 'Condition Details Wizard'

    name = fields.Char(string='Condition Name', readonly=True)
    field_type = fields.Char(string='Field Type', readonly=True)
    values = fields.Text(string='Values', readonly=True)

    @api.model
    def default_get(self, fields):
        res = super().default_get(fields)
        condition = self.env['cgs.routing.conditions'].browse(self.env.context.get('active_id'))
        res.update({
            'name': condition.name,
            'field_type': condition.routing_condition_field_type.display_name,
            'values': condition.selected_values,
        })
        return res
