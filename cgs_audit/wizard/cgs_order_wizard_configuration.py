from odoo import fields, models, api, Command


class CgsOrderWizardConfiguration(models.TransientModel):
    _inherit = 'cgs.order.wizard.configuration'
    _description = 'Configuration'

    audit_services = fields.Many2many(
        'product.template',
        string='Audit Services'
    )

    def action_previous(self):
        if self.env.context.get('order_template') == 'audit':
            context = self._context.copy()
            return self.wizard_id._navigate_audit_selection(context)
        return super(CgsOrderWizardConfiguration, self).action_previous()
