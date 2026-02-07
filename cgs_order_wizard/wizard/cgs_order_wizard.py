from odoo import fields, models, api
from odoo.addons.cgs.const import CRITERIA_ACCOUNT
from odoo.addons.cgs_order_wizard.const import ORDER_TEMPLATE_FORMATION, ORDER_TEMPLATE_QUALIFICATIONS, ORDER_TEMPLATE_DOCUMENTS, \
    ORDER_TEMPLATE_BOATS, ORDER_TEMPLATE_RENEWALS, ORDER_TEMPLATE_UCC, ORDER_TEMPLATE_DBA, ORDER_TEMPLATE_AGENT_SERVICES


class CgsOrderWizard(models.TransientModel):
    _name = 'cgs.order.wizard'
    _description = 'Quote Builder'

    ordered_by_account_id = fields.Many2one('res.partner', string='Ordered By', required=True, domain=CRITERIA_ACCOUNT)
    ordered_by_contact_id = fields.Many2one('res.partner',
                                            string='',
                                            required=True,
                                            domain="[('parent_id', '=', ordered_by_account_id), "
                                                   "('cgs_type', '=', 'contact')]")

    ordered_for_id = fields.Many2one('res.partner', string='', required=True, domain=CRITERIA_ACCOUNT)
    paid_referrer_ids = fields.Many2many(related='ordered_for_id.paid_referrer_ids', readonly=True)

    delivery_contact_ids = fields.Many2many(comodel_name='res.partner',
                                            string='Delivery Contact(s) - To',
                                            relation='cgs_order_wizard_delivery_rel',
                                            required=True,
                                            domain="""
                                                [
                                                    ('cgs_type', '=', 'contact'),
                                                    ('id', 'not in', delivery_contact_cc_ids),
                                                    '|',
                                                    ('parent_id', '=', ordered_by_account_id or -1),
                                                    ('parent_id', '=', ordered_for_id or -1)
                                                ]
                                            """
                                        )

    delivery_contact_cc_ids = fields.Many2many(comodel_name='res.partner',
                                               string='Delivery Contact(s) - Cc',
                                               relation='cgs_order_wizard_delivery_cc_rel',
                                               required=False,
                                               domain="""
                                                    [
                                                        ('cgs_type', '=', 'contact'),
                                                        ('id', 'not in', delivery_contact_ids),
                                                        '|',
                                                        ('parent_id', '=', ordered_by_account_id or -1),
                                                        ('parent_id', '=', ordered_for_id or -1)
                                                    ]
                                                """
                                            )

    invoice_contact_ids = fields.Many2many(comodel_name='res.partner',
                                           string='Invoice Contact(s)',
                                           relation='cgs_order_wizard_invoice_rel',
                                           required=True,
                                           domain="[ '|', "
                                                  "('parent_id', '=', ordered_by_account_id or -1), "
                                                  "('parent_id', '=', ordered_for_id or -1), "
                                                  "('cgs_type', '=', 'contact')]")

    pricelist_id = fields.Many2one('product.pricelist', related='ordered_for_id.property_product_pricelist')

    payment_term_id = fields.Many2one(
        'account.payment.term', string='Payment Terms', related='ordered_for_id.property_payment_term_id')

    state = fields.Selection(selection='_get_states', default='account', readonly=True, store=False)

    order_template = fields.Selection(related='entity_wizard_id.order_template')

    entity_wizard_id = fields.One2many('cgs.order.wizard.entity', 'wizard_id')
    configuration_wizard_id = fields.One2many('cgs.order.wizard.configuration', 'wizard_id')
    formation_wizard_id = fields.One2many('cgs.order.wizard.formation', 'wizard_id')
    service_wizard_id = fields.One2many('cgs.order.wizard.service', 'wizard_id')
    qualification_wizard_id = fields.One2many('cgs.order.wizard.qualification', 'wizard_id')
    boat_wizard_id = fields.One2many('cgs.order.wizard.boat', 'wizard_id')
    document_wizard_id = fields.One2many('cgs.order.wizard.document', 'wizard_id')
    renewal_wizard_id = fields.One2many('cgs.order.wizard.renewal', 'wizard_id')
    # Currently summary is not shown/enabled, but likely will be in future
    summary_wizard_id = fields.One2many('cgs.order.wizard.summary', 'wizard_id')

    addon_wizard_id = fields.One2many('cgs.order.wizard.ucc.addon', 'wizard_id')
    dba_service_wizard_id = fields.One2many('cgs.order.wizard.dba.service', 'wizard_id')
    coa_wizard_id = fields.One2many('cgs.order.wizard.coa', 'wizard_id')
    ucc_selection_wizard_id = fields.One2many('cgs.order.wizard.ucc.selection', 'wizard_id')

    def _get_states(self):
        if 'wizard_states' in self._context:
            return self._context.get('wizard_states')
        else:
            return [('account', 'Account'), ('type_entity', 'Type/Entity'), ('configuration', 'Configuration'), ('services', 'Services')]

    def _navigate_entity(self, context=None):
        return self._navigate('Template, Dates and Entity Selection', 'cgs.order.wizard.entity', self.entity_wizard_id,
                              context)

    def _navigate_formation(self, context=None):
        return self._navigate('Formation Options', 'cgs.order.wizard.formation', self.formation_wizard_id, context)

    def _navigate_add_service(self, context=None):
        return self._navigate('Add Service', 'cgs.order.wizard.service', self.service_wizard_id, context)

    def _navigate_qualifications(self, context=None):
        return self._navigate('Qualification Options', 'cgs.order.wizard.qualification', self.qualification_wizard_id,
                              context)

    def _navigate_documents(self, context=None):
        return self._navigate('Document Retrieval', 'cgs.order.wizard.document', self.document_wizard_id, context)

    def _navigate_renewals(self, context=None):
        return self._navigate('Renewals', 'cgs.order.wizard.renewal', self.renewal_wizard_id, context)

    def _navigate_boats(self, context=None):
        return self._navigate('Boat Information', 'cgs.order.wizard.boat', self.boat_wizard_id, context)

    # Currently summary is not shown/enabled, but likely will be in future
    def _navigate_summary(self, context=None):
        return self._navigate('Summary', 'cgs.order.wizard.summary', self.summary_wizard_id, context)

    def _navigate_account(self, context=None):
        return self._navigate('Quote Builder', 'cgs.order.wizard', self, context)

    def _navigate_ucc_addons(self, context=None):
        return self._navigate('Add Service', 'cgs.order.wizard.ucc.addon', self.addon_wizard_id, context)

    def _navigate_dba_service(self, context=None):
        return self._navigate('Add Service', 'cgs.order.wizard.dba.service', self.dba_service_wizard_id, context)

    def _navigate_coa(self, context=None):
        return self._navigate('Add Service', 'cgs.order.wizard.coa', self.coa_wizard_id, context)

    def _navigate_configuration(self, context=None):
        return self._navigate('Configuration', 'cgs.order.wizard.configuration', self.configuration_wizard_id,
                              context)

    def _navigate_ucc_selection(self, context=None):
        return self._navigate('Add Entities/Units', 'cgs.order.wizard.ucc.selection', self.ucc_selection_wizard_id,
                              context)

    def _navigate(self, name, model, id, context=None):

        if not context:
            context = self._context.copy()

        context['default_annual_report_service'] = self.ordered_for_id.auto_enroll_ar

        view_params = {
            'name': name,
            'view_mode': 'form',
            'view_type': 'form',
            'res_model': model,
            'type': 'ir.actions.act_window',
            'target': 'new',
            'context': context
        }

        if id:
            view_params['res_id'] = id.id

        return view_params

    def action_next(self):
        context = {'default_wizard_id': self.id}
        if 'wizard_states' not in self._context:
            context['wizard_states'] = [('account', 'Account'),
                                        ('type_entity', 'Type/Entity'),
                                        ('configuration', 'Configuration'),
                                        ('services', 'Services')]
        else:
            context['wizard_states'] = self._context.get('wizard_states')

        return self._navigate_entity(context)

    def create_quote(self, additional_vals=None):
        order_ids = []
        entity_selections = self.coa_wizard_id.coa_wizard_line_ids if self.coa_wizard_id.coa_wizard_line_ids else self.entity_wizard_id.entity_selection_ids
        # Create order for each entity selected in entity screen
        for entity_selection in entity_selections:
            # Reset values each iteration as create method will compute other fields and add to the values dictionary
            values = self._get_account_values()
            if additional_vals is not None:
                values.update(additional_vals)

            entity = entity_selection.entity_id
            values['matter_number'] = entity_selection.matter_number
            values['entity_id'] = entity.id

            if self.entity_wizard_id.subscription_start_type == 'specific_date':
                values['subscription_start_type'] = 'specific_date'
                values['subscription_start_date'] = self.entity_wizard_id.subscription_start_date

            if self.entity_wizard_id.subscription_end_type == 'specific_date':
                values['subscription_end_type'] = 'specific_date'
                values['subscription_end_date'] = self.entity_wizard_id.subscription_end_date

            values['order_priority'] = self.configuration_wizard_id.order_priority
            values['order_line'] = []
            # Create order to associate line items to
            # In the future consider using .new method and append lines as we go, so we do not have to re-fetch
            # the quote to group order lines, that would be more efficient but did not find a well documented
            # way to do it
            order_id = self.env['sale.order'].create(values)

            # Create order lines with formation/qualification services
            if self.entity_wizard_id.order_template == ORDER_TEMPLATE_FORMATION:
                if self.formation_wizard_id:
                    self.formation_wizard_id._create_order_lines(order_id, entity)
                if self.qualification_wizard_id:
                    self.qualification_wizard_id._create_order_lines(order_id, entity)
                if self.boat_wizard_id:
                    self.boat_wizard_id._create_order_lines(order_id, entity)

            if self.entity_wizard_id.order_template == ORDER_TEMPLATE_QUALIFICATIONS:
                if self.qualification_wizard_id:
                    self.qualification_wizard_id._create_order_lines(order_id, entity)
                if self.boat_wizard_id:
                    self.boat_wizard_id._create_order_lines(order_id, entity)

            # Create order lines for document template
            if self.entity_wizard_id.order_template == ORDER_TEMPLATE_DOCUMENTS:
                if self.document_wizard_id:
                    self.document_wizard_id._create_order_lines(order_id, entity)


            # Create order lines for renewals template
            if self.entity_wizard_id.order_template == ORDER_TEMPLATE_RENEWALS:
                if self.renewal_wizard_id:
                    self.renewal_wizard_id._create_order_lines(order_id, entity)
                    order_id.validity_date = self.renewal_wizard_id.auto_convert_date
                    order_id.auto_convert = True

            # Create order lines for boat order templates
            if self.entity_wizard_id.order_template == ORDER_TEMPLATE_BOATS:
                if self.boat_wizard_id:
                    self.boat_wizard_id._create_order_lines(order_id, entity)

            if self.entity_wizard_id.order_template == ORDER_TEMPLATE_UCC:
                if self.ucc_selection_wizard_id.selection_type == 'bulk':
                    return self.ucc_selection_wizard_id.action_create_bulk_ucc_order_lines(order_id)
                if self.service_wizard_id:
                    self.addon_wizard_id._create_order_lines(order_id, entity, self.service_wizard_id.search_term_ids)

            if self.entity_wizard_id.order_template == ORDER_TEMPLATE_DBA:
                if self.dba_service_wizard_id:
                    self.dba_service_wizard_id._create_order_lines(order_id, entity)

            if self.entity_wizard_id.order_template == ORDER_TEMPLATE_AGENT_SERVICES:
                if self.coa_wizard_id:
                    # GALAXY-3391 - Domestic jurisdiction not set on new entities
                    if not entity.domestic_jurisdiction_id:
                        entity.domestic_jurisdiction_id = self.coa_wizard_id.domestic_jurisdiction_id
                    self.coa_wizard_id._create_order_lines(order_id, entity, entity_selection)

            order_id = self.env['sale.order'].browse(order_id.id)
            order_id._group_lines_by_product()
            order_ids.append(order_id)

        # Addition of new order lines is controlled by the presence of the context variable.
        # When the context variable exists it signifies the lines were added through Add UCC services Button.
        if 'is_ucc_order_wizard' in self._context and self._context.get('is_ucc_order_wizard'):
            sale_order = self.env['sale.order'].browse(self._context.get('order_id'))
            if self.ucc_selection_wizard_id and self.ucc_selection_wizard_id.selection_type == 'bulk':
                self.ucc_selection_wizard_id.with_delay(priority=1).action_create_bulk_ucc_order_lines(order_id=sale_order, add_lines=True)
            if self.service_wizard_id:
                self.addon_wizard_id._create_order_lines(sale_order, sale_order.entity_id, self.service_wizard_id.search_term_ids)
            sale_order._group_lines_by_product()
            return {"type": "ir.actions.act_window_close"}
        return self._get_order_view(order_ids)

    def _get_order_view(self, order_ids):
        if len(order_ids) == 1:
            order_id = order_ids[0]
            return {
                'name': order_id.name,
                'view_type': 'form',
                'view_mode': 'form',
                'res_model': 'sale.order',
                'res_id': order_id.id,
                'type': 'ir.actions.act_window',
                'target': 'current',
                'context': self._context
            }
        else:
            ids = []
            for order in order_ids:
                ids.append(order.id)
            return {
                'name': 'Orders',
                'type': 'ir.actions.act_window',
                'view_type': 'tree',
                'view_mode': 'list,form',
                'res_model': 'sale.order',
                'domain': [('id', 'in', ids)],
                'context': self._context
            }

    def _get_account_values(self):
        values = {
            'partner_id': self.ordered_by_contact_id.id,
            'ordered_for_id': self.ordered_for_id.id,
            'partner_invoice_ids': self.invoice_contact_ids.ids,
            'partner_shipping_ids': self.delivery_contact_ids.ids,
            'partner_shipping_cc_ids': self.delivery_contact_cc_ids.ids,
        }

        if self.ordered_for_id.property_product_pricelist:
            values['pricelist_id'] = self.ordered_for_id.property_product_pricelist.id

        if self.ordered_for_id.property_payment_term_id:
            values['payment_term_id'] = self.ordered_for_id.property_payment_term_id.id

        return values

    def _handle_agent_services_quote_creation(self):
        for line_id in self.coa_wizard_id.coa_wizard_line_ids:
            order = self.coa_wizard_id._create_order_and_lines(line_id)

    @api.onchange('ordered_by_account_id', 'ordered_for_id')
    def _onchange_order_by_order_for(self):
        if self.ordered_by_contact_id and self.ordered_by_account_id:
            if self.ordered_by_contact_id.parent_id != self.ordered_by_account_id:
                self.ordered_by_contact_id = None
        else:
            self.ordered_by_contact_id = None

        allowed_ids = (self.ordered_by_account_id + self.ordered_for_id).child_ids
        if self.invoice_contact_ids:
            self.invoice_contact_ids &= allowed_ids
        if self.delivery_contact_ids:
            self.delivery_contact_ids &= allowed_ids
        if self.delivery_contact_cc_ids:
            self.delivery_contact_cc_ids &= allowed_ids