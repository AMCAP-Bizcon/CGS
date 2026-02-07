from odoo import fields, models, api, Command
from odoo.addons.cgs_order_wizard.const import ORDER_TEMPLATE_AUDIT, ORDER_TEMPLATE_AGENT_SERVICES


class CgsOrderWizardEntity(models.TransientModel):
    _inherit = 'cgs.order.wizard.entity'
    _description = 'Configuration'

    def action_next(self):
        if self.order_template == ORDER_TEMPLATE_AUDIT:
            context = self._context.copy()
            context['wizard_states'] = [('account', 'Account'), ('type_entity', 'Type/Entity'),
                                        ('entity_units', 'Entity/Units'), ('configuration', 'Configuration')]
            context['default_account_id'] = self.account_id.id
            context['order_template'] = self.order_template
            return self.wizard_id._navigate_audit_selection(context)

        return super(CgsOrderWizardEntity, self).action_next()

    @api.onchange('order_template')
    def _onchange_order_template(self):
        if self.order_template == 'audit':
            self.entity_selection_ids = [Command.clear()]
