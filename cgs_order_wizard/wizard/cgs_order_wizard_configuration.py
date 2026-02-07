from odoo import fields, models, api, Command
from odoo.addons.cgs_order_wizard.const import ORDER_TEMPLATE_BOATS, ORDER_TEMPLATE_OTHER, ORDER_TEMPLATE_FORMATION, \
    ORDER_TEMPLATE_DOCUMENTS, ORDER_TEMPLATE_DOCUMENTS_DESC, ORDER_TEMPLATE_QUALIFICATIONS, ORDER_TEMPLATE_RENEWALS, ORDER_TEMPLATE_UCC, ORDER_TEMPLATE_UCC_DESC,\
    ORDER_TEMPLATE_DBA, ORDER_TEMPLATE_DBA_DESC, ORDER_TEMPLATE_AGENT_SERVICES
from odoo.addons.cgs.const import ORDER_PRIORITY


class CgsOrderWizardConfiguration(models.TransientModel):
    _name = 'cgs.order.wizard.configuration'
    _inherit = 'cgs.order.wizard.base'
    _description = 'Configuration'

    order_priority = fields.Selection(ORDER_PRIORITY, string='Order Priority')
    state = fields.Selection(default='configuration')
    agent_services = fields.Many2many(
        'product.template',
        'cgs_order_wizard_configuration_agent_service_rel',
        'wizard_id',
        'product_template_id',
        string='Agent Services',
    )

    special_representation_services = fields.Many2many(
        'product.template',
        'cgs_order_wizard_configuration_special_representation_rel',
        'wizard_id',
        'product_template_id',
        string='Special Representation',
    )

    enrollment_services = fields.Many2many(
        'product.template',
        'cgs_order_wizard_configuration_enroll_service_rel',
        'wizard_id',
        'product_template_id',
        string='Enroll'
    )

    def action_next(self):
        context = self._context.copy()
        order_template = context['order_template']
        context['order_priority'] = self.order_priority
        if order_template == ORDER_TEMPLATE_FORMATION:
            context['wizard_states'] = [('account', 'Account'), ('type_entity', 'Type/Entity'),
                                        ('configuration', 'Configuration'),
                                        ('formation', 'Formation'),
                                        ('qualifications', 'Qualifications')]
            return self.wizard_id._navigate_formation(context)

        if order_template == ORDER_TEMPLATE_UCC:
            context['wizard_states'] = [('account', 'Account'), ('type_entity', 'Type/Entity'),
                                        ('entity_units', 'Entity/Units'),
                                        ('services', 'Services'),
                                        ('configuration', 'Configuration'),
                                        ]
            return self.wizard_id._navigate_add_service(context)

        if order_template == ORDER_TEMPLATE_DBA:
            context['wizard_states'] = [('account', 'Account'), ('type_entity', 'Type/Entity'),
                                        ('configuration', 'Configuration'),
                                        ('services', 'Services'),
                                        ]
            return self.wizard_id._navigate_dba_service(context)

        if order_template == ORDER_TEMPLATE_QUALIFICATIONS:
            context['wizard_states'] = [('account', 'Account'), ('type_entity', 'Type/Entity'),
                                        ('configuration', 'Configuration'),
                                        ('qualifications', 'Qualifications')]
            return self.wizard_id._navigate_qualifications(context)

        elif order_template == ORDER_TEMPLATE_DOCUMENTS:
            context['wizard_states'] = [('account', 'Account'), ('type_entity', 'Type/Entity'),
                                        ('configuration', 'Configuration'),
                                        (ORDER_TEMPLATE_DOCUMENTS, ORDER_TEMPLATE_DOCUMENTS_DESC)]
            return self.wizard_id._navigate_documents(context)

        elif order_template == ORDER_TEMPLATE_BOATS:
            context['wizard_states'] = [('account', 'Account'), ('type_entity', 'Type/Entity'), ('configuration', 'Configuration'), ('boats', 'Boats')]
            return self.wizard_id._navigate_boats(context)

        elif order_template == ORDER_TEMPLATE_RENEWALS:
            context['wizard_states'] = [('account', 'Account'), ('type_entity', 'Type/Entity'),
                                        ('configuration', 'Configuration'),
                                        (ORDER_TEMPLATE_RENEWALS, ORDER_TEMPLATE_RENEWALS.capitalize())]
            return self.wizard_id._navigate_renewals(context)

        else:
            context['wizard_states'] = [('account', 'Account'), ('type_entity', 'Type/Entity'), ('configuration', 'Configuration')]
            return self.wizard_id._navigate_summary(context)

    def action_previous(self):
        context = self._context.copy()
        order_template = context['order_template']
        if order_template == ORDER_TEMPLATE_AGENT_SERVICES:
            return self.wizard_id._navigate_coa()
        if order_template == ORDER_TEMPLATE_UCC:
            if self.wizard_id.ucc_selection_wizard_id.selection_type == 'manual':
                return self.wizard_id._navigate_ucc_addons()
            return self.wizard_id._navigate_ucc_selection()
        return self.wizard_id._navigate_entity()
