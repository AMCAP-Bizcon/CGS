from odoo import fields, models, api
from odoo.addons.cgs_order_wizard.const import ORDER_TEMPLATE_AUDIT


class CgsOrderWizard(models.TransientModel):
    _inherit = 'cgs.order.wizard'
    _description = 'Quote Builder'
    _transient_max_hours = 24

    audit_selection_wizard_id = fields.One2many('cgs.order.wizard.audit.selection', 'wizard_id')

    def _navigate_audit_selection(self, context=None):
        context.update({'enable_manual_selection': self._check_audit_manual_enabled_status()})
        return self._navigate('Add Entities/Units', 'cgs.order.wizard.audit.selection', self.audit_selection_wizard_id, context)

    def _navigate_audit_services(self, context=None):
        return self._navigate('Add Entities/Units', 'cgs.order.wizard.audit.services', self.service_wizard_id, context)

    def create_quote(self, additional_vals=None):
        if self.entity_wizard_id.order_template == ORDER_TEMPLATE_AUDIT:
            return self.audit_selection_wizard_id.action_create_audit_quote()

        return super(CgsOrderWizard, self).create_quote()

    def _check_audit_manual_enabled_status(self):
        config = self.env['ir.config_parameter'].sudo()
        allow_audit_manual_selection = config.get_param('cgs.allow_audit_manual_selection')
        return allow_audit_manual_selection
