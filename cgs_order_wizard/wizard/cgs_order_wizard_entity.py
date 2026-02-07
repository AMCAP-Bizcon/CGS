from odoo import fields, models, api, Command
from odoo.exceptions import ValidationError
from odoo.addons.cgs_order_wizard.const import ORDER_TEMPLATE_BOATS, ORDER_TEMPLATE_OTHER, ORDER_TEMPLATE_FORMATION, \
    ORDER_TEMPLATE_DOCUMENTS, ORDER_TEMPLATE_DOCUMENTS_DESC, ORDER_TEMPLATE_QUALIFICATIONS, ORDER_TEMPLATE_RENEWALS, ORDER_TEMPLATE_UCC, ORDER_TEMPLATE_UCC_DESC,\
    ORDER_TEMPLATE_DBA, ORDER_TEMPLATE_DBA_DESC, ORDER_TEMPLATE_AUDIT, ORDER_TEMPLATE_AGENT_SERVICES, ORDER_TEMPLATE_AGENT_SERVICES_DESC, ORDER_TEMPLATES


class CgsOrderWizardEntity(models.TransientModel):
    _name = 'cgs.order.wizard.entity'
    _inherit = 'cgs.order.wizard.base'
    _description = 'Order Type and Entity Selection'

    order_template = fields.Selection(required=True,
                                      selection='_get_template_selections')

    subscription_start_type = fields.Selection(selection=[('jurisdiction_default', 'Jurisdiction Default'),
                                                          ('specific_date', 'Specific Date')],
                                               string='Subscription Start',
                                               default='jurisdiction_default')

    subscription_end_type = fields.Selection(selection=[('anniversary', 'Anniversary of Start Date'),
                                                        ('specific_date', 'Specific Date')],
                                             string='Subscription End',
                                             default='anniversary')

    subscription_start_date = fields.Date(string='Start Date')
    subscription_end_date = fields.Date(string='End Date')

    entity_selection_ids = fields.One2many('cgs.order.wizard.entity.selection', 'entity_wizard_id', required=True)

    state = fields.Selection(default='type_entity')

    ucc_message = fields.Text(string='UCC Message', default="For UCC orders, enter the matter number.", store=True, readonly=True)


    def _get_template_selections(self):
        disabled_templates = self.env['ir.config_parameter'].sudo().get_param('cgs.disabled_order_templates', '')
        selections =  [template for template in ORDER_TEMPLATES if template[0] not in disabled_templates]
        return sorted(selections, key=lambda x: x[1])

    @api.constrains('order_template')
    def _constrains_template(self):
        # radio widget does not validate required fields as other widgets do
        # https://stackoverflow.com/questions/56412431/selection-field-with-widget-radio-not-getting-required-effect-applied-with-att
        if not self.order_template:
            raise ValidationError('Please select an order template to proceed.')

    @api.constrains('entity_selection_ids', 'order_template')
    def _constrains_entities(self):
        if len(self.entity_selection_ids) < 1 and self.order_template not in [ORDER_TEMPLATE_UCC, ORDER_TEMPLATE_AUDIT, ORDER_TEMPLATE_AGENT_SERVICES]:
            raise ValidationError('Please select at least one entity.')
        elif not self.entity_selection_ids and self.order_template == ORDER_TEMPLATE_UCC :
            raise ValidationError('Please enter a matter number to proceed')
        if self.order_template == ORDER_TEMPLATE_FORMATION:
            for entity_selection in self.entity_selection_ids:
                if not entity_selection.entity_id.status == 'transient':
                    raise ValidationError('Please select only new entities for formation orders.')

    def action_next(self):
        context = self._context.copy()
        context['order_template'] = self.order_template
        if self.order_template == ORDER_TEMPLATE_AGENT_SERVICES:
            context['account_id'] = self.wizard_id.ordered_by_account_id.id
            context['wizard_states'] = [
                ('account', 'Account'),
                ('type_entity', 'Type/Entity'),
                ('services', 'Services'),
                ('configuration', 'Configuration')
            ]
            return self.wizard_id._navigate_coa(context)
        if self.order_template == ORDER_TEMPLATE_UCC:
            context['wizard_states'] = [('account', 'Account'), ('type_entity', 'Type/Entity'),
                                        ('entity_units', 'Entity/Units'),
                                        ('services', 'Services'),
                                        ('configuration', 'Configuration'),
                                        ]
            context['default_wizard_id'] = self.wizard_id.id
            return self.wizard_id._navigate_ucc_selection(context)

        return self.wizard_id._navigate_configuration(context)

    def action_previous(self):
        return self.wizard_id._navigate_account()

    @api.model
    def create(self, vals):
        if 'order_template' not in vals or not vals.get('order_template'):
            self._constrains_template()
        result = super(CgsOrderWizardEntity, self).create(vals)
        return result


class CgsOrderWizardEntitySelection(models.TransientModel):
    _name = 'cgs.order.wizard.entity.selection'
    _description = 'Object for individual entities within wizard'

    matter_number = fields.Char()

    entity_wizard_id = fields.Many2one('cgs.order.wizard.entity')
    account_id = fields.Many2one('res.partner')

    entity_id = fields.Many2one('cgs.entity')
    entity_type = fields.Selection(related='entity_id.entity_type', readonly=True, required=True)
    status = fields.Selection(related='entity_id.status')

    @api.onchange('entity_type')
    def _onchange_entity_type(self):
        self.entity_id.entity_type = self.entity_type

    @api.model_create_multi
    def create(self, vals_list):
        for vals in vals_list:
            wizard = self.env['cgs.order.wizard.entity'].browse(vals.get('entity_wizard_id'))
            if wizard.wizard_id.order_template == ORDER_TEMPLATE_UCC:
                self.process_ucc_search_filing(wizard.wizard_id, vals)
        return super().create(vals_list)

    def process_ucc_search_filing(self, wizard, values):
        """This method processes a UCC search or filing by searching for an entity based on the account ID and
        auxiliary matter number. If no entity is found, a new one is created and added to the entity_selection_ids
        field in the input values.

        Args: vals (dict) – input values, including 'matter_number'.
        Returns: The updated dictionary with the processed entity in entity_selection_ids.

        """
        account_id = wizard.ordered_for_id
        if not account_id:
            raise ValidationError('Unable to proceed: account not found')
        matter_number = values.get('matter_number', False)
        if matter_number:
            entity = self.env['cgs.entity'].get_or_create_unmanaged_entity(account_id, matter_number)
            values.update(entity_id=entity.id, entity_type=entity.entity_type)
