from odoo import models, fields, api
from markupsafe import Markup


class CustomFieldedMixin(models.AbstractModel):
    _name = "cgs.custom.field.mixin"

    custom_field_value_ids = fields.One2many(
        'cgs.custom.field.value',
        'res_id',
        string='Custom Field Values',
        domain=lambda self: [('res_model', '=', self._name)],
        readonly=False,
    )

    custom_field_html = fields.Html(
        string='Custom Fields',
        compute='_compute_custom_field_html',
        sanitize=False,
    )

    @api.depends('custom_field_value_ids.value_text', 'custom_field_value_ids.value_selection',
                 'custom_field_value_ids.value_boolean')
    def _compute_custom_field_html(self):
        template = self.env.ref("cgs_custom_fields.cgs_custom_field_values_view")
        for record in self:
            rendered = template._render({"object": record}, minimal_qcontext=True)
            record.custom_field_html = Markup(rendered)

    def _get_custom_field_context(self):
        return {
            'res_model': self._name,
            'res_id': self.id,
        }

    def action_open_custom_field_wizard(self):
        self.ensure_one()
        context = self._get_custom_field_context()
        return {
            'name': 'Set Custom Fields',
            'type': 'ir.actions.act_window',
            'res_model': 'custom.field.value.wizard',
            'view_mode': 'form',
            'target': 'new',
            'context': context,
        }
