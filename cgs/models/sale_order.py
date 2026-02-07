from collections import defaultdict
from datetime import datetime, timedelta

from odoo import api, models, fields, _
from odoo.exceptions import UserError, ValidationError
from odoo.addons.cgs.const import CRITERIA_ACCOUNT, \
    CRITERIA_CONTACT, \
    FORMATION_ALREADY_PRESENT_MSG, \
    QUOTE_VALID_DAYS, \
    QUOTE_ALREADY_SENT_MSG, PRODUCT_NAME_AR_OPT_IN, PRODUCT_NAME_RA, \
    NO_ORDER_LINES_WARNING_MSG
from odoo.addons.cgs_order_wizard.const import ORDER_TEMPLATE_UCC


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _default_validity_date(self):
        days = timedelta(QUOTE_VALID_DAYS)
        expire_date = datetime.now() + days
        return fields.Date.to_string(expire_date)

    external_note = fields.Char()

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

    auto_convert = fields.Boolean(default=False,
                                  help='When this field is set, the quote will automatically convert to an order when '
                                       'the expiration date is reached and it is not converted sooner.')
    auto_created = fields.Boolean(copy=False)
    partner_id = fields.Many2one(
        comodel_name='res.partner',
        string='Ordered By',
        readonly=True,
        states={'draft': [('readonly', False)], 'sent': [('readonly', False)]},
        required=True,
        change_default=True,
        index=True,
        tracking=1,
        domain=CRITERIA_CONTACT
    )

    # This field is intended to be (in some cases) different than the ordered_by_parent_id field so that the parent_id
    # of the partner_id field is stored rather than applying any type of logic to manipulate the computation
    partner_parent_id = fields.Many2one(related='partner_id.parent_id', store=True)

    matter_number = fields.Char()
    # To store order ID from a legacy system in the event of a data migration
    legacy_id = fields.Char(string='Legacy ID')

    ordered_for_id = fields.Many2one(
        'res.partner',
        string='Ordered For',
        readonly=True,
        states={'draft': [('readonly', False)], 'sent': [('readonly', False)]},
        required=True,
        change_default=True,
        domain=CRITERIA_ACCOUNT,
    )

    ordered_by_parent_id = fields.Many2one('res.partner', compute='_compute_ordered_by_parent')

    partner_invoice_ids = fields.Many2many(comodel_name='res.partner',
                                           string='Invoice Address',
                                           relation='res_partner_sale_order_invoice_rel',
                                           readonly=True,
                                           required=True,
                                           states={'draft': [('readonly', False)], 'sent': [('readonly', False)],
                                                   'sale': [('readonly', False)]},
                                           domain="[ '|', ('parent_id', '=', ordered_by_parent_id), ('parent_id', '=', ordered_for_id),'|', ('company_id', '=', False), ('company_id', '=', company_id)]")

    partner_shipping_ids = fields.Many2many(comodel_name='res.partner',
                                            string='Delivery Contact(s) - To',
                                            relation='res_partner_sale_order_shipping_rel',
                                            readonly=True,
                                            required=True,
                                            states={'draft': [('readonly', False)], 'sent': [('readonly', False)],
                                                    'sale': [('readonly', False)]})
    # TODO: we can recover this domain after 3.30 is released (and remove it from the XML)
    #                                       domain="['|', ('parent_id', '=', ordered_by_parent_id), ('parent_id', '=', ordered_for_id),'|', ('company_id', '=', False), ('company_id', '=', company_id), ('id', 'not in', partner_shipping_cc_ids)]")

    partner_shipping_cc_ids = fields.Many2many(comodel_name='res.partner',
                                               string='Delivery Contact(s) - Cc',
                                               relation='res_partner_sale_order_shipping_cc_rel',
                                               readonly=True,
                                               required=False,
                                               states={'draft': [('readonly', False)], 'sent': [('readonly', False)],
                                                       'sale': [('readonly', False)]},
                                               domain="['|', ('parent_id', '=', ordered_by_parent_id), ('parent_id', '=', ordered_for_id),'|', ('company_id', '=', False), ('company_id', '=', company_id), ('id', 'not in', partner_shipping_ids)]")

    group_by = fields.Selection(selection=[('service', 'Service'), ('jurisdiction', 'Jurisdiction'), ],
                                default='service')

    user_id = fields.Many2one(string='Account Manager')

    ro_ordered_by_id = fields.Many2one(related='partner_id')
    ro_ordered_for_id = fields.Many2one(related='ordered_for_id')
    ro_order_date = fields.Datetime(related='date_order')
    ro_subscription_term = fields.Char(string='Subscription Term', compute='_compute_subscription_term')

    date_expected = fields.Date(string='Expected by', required=False, readonly=False, index=True, copy=False,
                                tracking=True)

    validity_date = fields.Date(default=_default_validity_date)

    sale_order_sent = fields.Boolean(default=False)

    message_subject = fields.Text(compute='_compute_message_subject', store=False)

    is_de_renewal = fields.Boolean(compute='_compute_is_de_renewal')

    payment_status = fields.Selection(
        selection=[('paid', 'Paid'), ('partially_paid', 'Partially Paid'), ('unpaid', 'Unpaid'), ],
        string="Payment Status", compute='_compute_payment_status', store=True, default='unpaid')

    filing_info_id = fields.One2many('cgs.filing.info', 'order_id')

    alternative_name = fields.Char(related='filing_info_id.alternative_name')

    is_admin = fields.Boolean(compute='_compute_is_admin')

    primary_contact_id = fields.Many2one('res.partner', compute="_compute_primary_contact", store=False)
    billing_contact_id = fields.Many2one('res.partner', compute="_compute_billing_contact", store=False)
    message_subject_for_all = fields.Char(compute='_compute_service_name_and_subject', store=False)
    service_name_for_all = fields.Char(compute='_compute_service_name_and_subject', store=False)
    profit = fields.Monetary(compute='_compute_profit', store=True)

    @api.depends('order_line.profit')
    def _compute_profit(self):
        for record in self:
            record.profit = sum(record.order_line.mapped('profit')) if record.order_line else 0

    def _compute_service_name_and_subject(self):
        for record in self:
            is_ra = False
            is_ar = False
            for line in record.order_line:
                if line.display_type == 'line_section':
                    continue
                if line.product_template_id._is_ra():
                    is_ra = True
                if line.product_template_id._is_ar_opt_in():
                    is_ar = True
            if is_ra and is_ar:
                record.service_name_for_all = "registered agent and annual compliance"
                record.message_subject_for_all = f"Your registered agent and annual compliance subscription payment are set to renew soon, submit payment to prevent a lapse in service. {record.name}"

            elif is_ra:
                record.service_name_for_all = "registered agent"
                record.message_subject_for_all = f"Your registered agent subscription payment is set to renew soon, submit payment to prevent a lapse in service. {record.name}"

            elif is_ar:
                record.service_name_for_all = "annual compliance"
                record.message_subject_for_all = f"Your annual compliance subscription payment is set to renew soon, submit payment to prevent a lapse in service. {record.name}"
            else:
                record.service_name_for_all = ""
                record.message_subject_for_all = ""

    def _compute_primary_contact(self):
        for record in self:
            primary_contact = record.env['res.partner'].search(
                [('parent_id', '=', record.ordered_for_id.id), ('category_id.name', 'ilike', 'primary'),
                 ('cgs_type', '=', 'contact')])
            if primary_contact:
                if len(primary_contact) > 1:
                    record.primary_contact_id = primary_contact[0].id
                else:
                    record.primary_contact_id = primary_contact.id
            else:
                contacts = record.ordered_for_id.child_ids.filtered(lambda c: c.cgs_type == 'contact')
                if contacts:
                    record.primary_contact_id = contacts[0].id
                else:
                    record.primary_contact_id = None

    def _compute_billing_contact(self):
        for record in self:
            billing_contact = record.env['res.partner'].search(
                [('parent_id', '=', record.ordered_for_id.id), ('category_id.name', 'ilike', 'billing'),
                 ('cgs_type', '=', 'contact')])
            if billing_contact:
                if len(billing_contact) > 1:
                    record.billing_contact_id = billing_contact[0].id
                else:
                    record.billing_contact_id = billing_contact.id
            else:
                record.billing_contact_id = None

    def get_subscription_end_month(self):
        for record in self:
            if record.subscription_end_date:
                month = record.subscription_end_date.strftime('%B')
                return month
            return ""

    def _compute_is_admin(self):
        self.is_admin = False
        if self.env.user.has_group('base.group_system'):
            self.is_admin = True

    @api.depends('invoice_ids.payment_state', 'state', 'transaction_ids.state', 'group_by', 'amount_total')
    def _compute_payment_status(self):
        for order in self:
            new_payment_status = 'unpaid'
            if order.invoice_ids:
                invoice_ids = order.invoice_ids.filtered(
                    lambda m: m.move_type == 'out_invoice' and m.payment_state != 'reversed')
                payment_status = invoice_ids.mapped(
                    'payment_state')
                invoice_total = sum(invoice_ids.mapped('amount_total'))
                if 'partial' in payment_status:
                    new_payment_status = 'partially_paid'

                elif ('paid' in payment_status) and ('not_paid' in payment_status):
                    new_payment_status = 'partially_paid'

                elif ('paid' in payment_status) and ('partial' not in payment_status) and (
                        'not_paid' not in payment_status) and order.invoice_status == 'invoiced':
                    # this condition can happen when an invoice covers multiple orders and is fully paid
                    new_payment_status = 'paid'

                elif ('paid' in payment_status) and ('partial' not in payment_status) and (
                        'not_paid' not in payment_status):
                    if order.amount_total != invoice_total:
                        new_payment_status = 'partially_paid'
                    elif order.amount_total == invoice_total:
                        new_payment_status = 'paid'

                elif ('paid' not in payment_status) and ('partial' not in payment_status) and (
                        'not_paid' in payment_status):
                    new_payment_status = 'unpaid'

            elif order.transaction_ids:
                done_transactions = order.transaction_ids.filtered_domain([('state', '=', 'done')])
                payment_total = sum(done_transactions.mapped('amount'))
                if payment_total >= order.amount_total:
                    new_payment_status = 'paid'
                elif done_transactions:
                    new_payment_status = 'partially_paid'

            order.payment_status = new_payment_status

    def _compute_is_de_renewal(self):
        for record in self:
            record.is_de_renewal = False
            if record.auto_convert:
                for line in record.order_line:
                    if line.product_template_id._is_ra() and line.jurisdiction_id.name.lower() == 'delaware':
                        record.is_de_renewal = True

    def _compute_message_subject(self):
        for record in self:

            if record.auto_convert and record.state in ['draft', 'sent']:
                subject = f'TIME SENSITIVE: {record.company_id.name}' \
                          f' - Registered Agent & Annual Report Renewal Quotation'
            else:
                if record.state in ('draft', 'sent'):
                    if record._context.get('proforma'):
                        type = 'Proforma'
                    else:
                        type = 'Quote'
                else:
                    type = 'Order'
                subject = "{} {} {}".format(record.company_id.name, type, record.name)

            if record._context.get('is_reminder'):
                subject = f'REMINDER {subject}'
            record.message_subject = subject

    @api.depends('subscription_start_date', 'subscription_start_type', 'subscription_end_date', 'subscription_end_type')
    def _compute_subscription_term(self):
        for order in self:
            start, end = None, None
            if order.subscription_start_type == 'specific_date':
                if order.subscription_start_date:
                    start = order.subscription_start_date.strftime('%m/%d/%Y')
            else:
                start = "Jurisdiction Default"
            if order.subscription_end_type == 'specific_date':
                if order.subscription_end_date:
                    end = order.subscription_end_date.strftime('%m/%d/%Y')
            else:
                end = "Anniversary of Start Date"
            if start and end:
                order.ro_subscription_term = "% s - % s" % (start, end)
            else:
                order.ro_subscription_term = ""

    def _compute_ordered_by_parent(self):
        for order in self:
            if order.partner_id:
                if order.partner_id.cgs_type == 'account':
                    order.ordered_by_parent_id = order.partner_id
                else:
                    order.ordered_by_parent_id = order.partner_id.parent_id

    ordered_by_account_support_contact_phone = fields.Char(compute='_get_ordered_by_account_support_contact_phone',
                                                           store=False)

    def _get_ordered_by_account_support_contact_phone(self):
        for order in self:
            contact = order.ordered_by_parent_id.child_ids.filtered(
                lambda c: 'Support' in [cn.name for cn in c.category_id])[:1]
            phone = contact.phone if contact and contact.phone else ''
            order.ordered_by_account_support_contact_phone = phone

    ordered_by_account_support_contact_email = fields.Char(compute='_get_ordered_by_account_support_contact_email',
                                                           store=False)

    def _get_ordered_by_account_support_contact_email(self):
        for order in self:
            contact = order.ordered_by_parent_id.child_ids.filtered(
                lambda c: 'Support' in [cn.name for cn in c.category_id])[:1]
            email = contact.email if contact and contact.email else ''
            order.ordered_by_account_support_contact_email = email

    @api.onchange('partner_id')
    def onchange_partner_id(self):
        if not self.ordered_for_id:
            self.ordered_for_id = self.partner_id.parent_id
        self._compute_ordered_by_parent()

    @api.onchange('ordered_for_id', 'partner_id')
    def onchange_ordered_for_id(self):
        ordered_for_id = self.ordered_for_id
        # can't use field ordered_by_parent_id because the compute function hasn't been executed yet
        ordered_by_id_parent = self.partner_id.parent_id
        if ordered_for_id:
            self.pricelist_id = ordered_for_id.property_product_pricelist
            self.payment_term_id = ordered_for_id.property_payment_term_id
        else:
            self.pricelist_id = None
            self.payment_term_id = None

        self.partner_invoice_ids = self._filter_for_account_contacts(
            self.partner_invoice_ids,
            ordered_for_id,
            ordered_by_id_parent
        )

        self.partner_shipping_ids = self._filter_for_account_contacts(
            self.partner_shipping_ids,
            ordered_for_id,
            ordered_by_id_parent
        )

        self.partner_shipping_cc_ids = self._filter_for_account_contacts(
            self.partner_shipping_cc_ids,
            ordered_for_id,
            ordered_by_id_parent
        )

    # TODO this should be revisited once invoicing rules are defined
    @api.onchange('partner_invoice_ids')
    def onchange_partner_invoice_ids(self):
        if len(self.partner_invoice_ids) > 0:
            self.partner_invoice_id = self.partner_invoice_ids.ids.pop()

    # TODO this should be revisited once invoicing rules are defined
    @api.onchange('partner_shipping_ids')
    def onchange_partner_shipping_ids(self):
        if len(self.partner_shipping_ids) > 0:
            self.partner_shipping_id = self.partner_shipping_ids.ids.pop()


    def _filter_for_account_contacts(self, contacts_to_check, ordered_for_account_id, ordered_by_parent_account_id):
        # only return contacts which have the same account as the account assoc. with the order
        return tuple(
            [
                contact.id
                for contact in contacts_to_check
                if contact.parent_id.id == ordered_for_account_id.id
                   or contact.parent_id.id == ordered_by_parent_account_id.id
            ]
        )

    def _group_lines(self):
        for order in self:
            if order.state in ['draft', 'sent'] and order.id:
                if order.group_by == 'service':
                    order._group_lines_by_product()
                else:
                    order._group_lines_by_jurisdiction()

    def _upsert_group(self, lines, section_title, sequence, order_id):
        if lines:
            self.env['sale.order.line'].create({'name': section_title, 'order_id': order_id, 'sequence': sequence,
                                                'display_type': 'line_section'})
            sequence += 1
            for line in lines:
                line.update({'sequence': sequence})
                sequence += 1
        return sequence

    def _group_lines_by_jurisdiction(self):
        sequence = 10
        grouped_lines = defaultdict(list)
        order_id = self._origin.id
        for line in self.order_line:
            if line.display_type == "line_section":
                line.unlink()
            else:
                if line.jurisdiction_id:
                    grouped_lines[line.jurisdiction_id.product_attribute_value_id.name].append(line)
                else:
                    grouped_lines['Other'].append(line)

        for key in grouped_lines:
            group = grouped_lines[key].sort(key=lambda l: l.name)
            sequence = self._upsert_group(grouped_lines[key], key, sequence, order_id)

    def _group_lines_by_product(self):
        sequence = 10
        formations = []
        qualifications = []
        change_of_agent = []
        annual_reports = []
        registered_agent = []
        other = []
        order_id = self._origin.id

        # Group order lines into formations, qualifications,change of agent, AR, RA and other
        for line in self.order_line:

            if line.display_type == "line_section":
                line.unlink()
            else:
                line_name = line.product_id.name.lower()
                if "formation" in line_name:
                    formations.append(line)
                elif "qualification" in line_name:
                    qualifications.append(line)
                elif "change of agent" in line_name:
                    change_of_agent.append(line)
                elif "annual report" in line_name:
                    annual_reports.append(line)
                elif "registered agent" in line_name:
                    registered_agent.append(line)
                else:
                    other.append(line)

        sequence = self._upsert_group(formations, "Formations", sequence, order_id)
        sequence = self._upsert_group(qualifications, "Qualifications", sequence, order_id)
        sequence = self._upsert_group(change_of_agent, "Change of Agent", sequence, order_id)
        sequence = self._upsert_group(annual_reports, "Annual Reports", sequence, order_id)
        sequence = self._upsert_group(registered_agent, "Registered Agent", sequence, order_id)
        sequence = self._upsert_group(other, "Other", sequence, order_id)

    @api.constrains('order_line')
    def _validate_lines(self):
        services = {}
        new_units = []
        for line in self.order_line:
            # If line item is a section or multiple can exist, then valid
            if line.display_type != "line_section" and line.product_uom_qty > 0:
                if not line.product_template_id.multi_allowed:
                    self._validate_quantity(line, services)

                if line.product_template_id.is_formation() or line.product_template_id.is_qualification():
                    self._validate_new_units(line, new_units)

    def _validate_new_units(self, line, new_units):
        # Qualifications and Formations can not take place in the same jurisdiction
        if line.jurisdiction_id.name not in new_units:
            new_units.append(line.jurisdiction_id.name)
        else:
            raise ValidationError(
                'This order contains a formation and a qualification for %s.  Please update the order so that these '
                'services are not defined for the same jurisdiction.' % line.jurisdiction_id.name)

    def _validate_quantity(self, line, services):
        # If line item contains a jurisdiction, consider that as part of duplicate criteria
        if line.jurisdiction_id:
            key = '%d-%d' % (line.product_template_id.id, line.jurisdiction_id.id)
        else:
            key = '%d' % line.product_template_id.id

        if line.product_uom_qty <= 1 and key not in services:
            services[key] = True
        else:
            # Raise validation error if quantity greater than 1 or key has already been encountered
            if line.jurisdiction_id:
                raise ValidationError(
                    'This order contains multiple %s services for %s.  Please update the order to '
                    'include only one %s per jurisdiction.' % (
                        line.product_template_id.name, line.jurisdiction_id.name,
                        line.product_template_id.name))
            else:
                raise ValidationError('This order contains multiple %s services.  Please update the order to '
                                      'include only one %s line item.' % (
                                          line.product_template_id.name, line.product_template_id.name))

    def write(self, vals):
        result = super(SaleOrder, self).write(vals)
        if vals.get('order_line') and not self.env.context.get('import_file'):
            self._group_lines()
        return result

    @api.model
    def create(self, vals):
        # RTH-212: Set partner_invoice_id and partner_shipping_id if we have
        # the values to prevent Odoo from executing the defaulting method
        # at odoo/addons/sale/models/sale_order.py:550.
        # This method is resource-intensive and unnecessary for the Galaxy workflow.
        if not vals.get('partner_invoice_id') and vals.get('partner_invoice_ids'):
            partner_invoice_id = vals['partner_invoice_ids'][0]
            if isinstance(partner_invoice_id, int):
                vals['partner_invoice_id'] = partner_invoice_id
        if not vals.get('partner_shipping_id') and vals.get('partner_shipping_ids'):
            partner_shipping_id = vals['partner_shipping_ids'][0]
            if isinstance(partner_shipping_id, int):
                vals['partner_shipping_id'] = partner_shipping_id

        result = super(SaleOrder, self).create(vals)

        if not self.env.context.get("import_file"):
            result._group_lines()
        result.update({'payment_term_id': result.ordered_for_id.property_payment_term_id})

        if not result.filing_info_id:
            self.env['cgs.filing.info'].create({'order_id': result.id})

        return result

    def send_quotation_mail(self, is_reminder=False, is_renewal_cron=False):
        template = self.env['ir.model.data']._xmlid_to_res_id('cgs.custom_email_template_edi_sale_for_all',
                                                              raise_if_not_found=False)
        # Note : Setting the subtype_id to `mt_note` to prevent the emails
        # from being sent to the followers of the object. This fixes an edge case where the billing contact and the
        # partner_id of the order share the same email which would result in a duplicate email.
        self.with_context(is_reminder=is_reminder, is_renewal_cron=is_renewal_cron).message_post_with_template(
            template,
            subtype_id=self.env['ir.model.data']._xmlid_to_res_id('mail.mt_note'),
            email_layout_xmlid="cgs.mail_notification_paynow_all")

    def action_quotation_send(self):
        if len(self.order_line) == 0:
            raise ValidationError(NO_ORDER_LINES_WARNING_MSG)
        elif self.sale_order_sent:
            view_id = self.env.ref('cgs.cgs_sale_order_mail_warning').id
            return {
                'name': 'Warning',
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'res_model': 'cgs.sale.order.mail.warning',
                'target': 'new',
                'view_id': view_id,
                'context': {
                    'default_description': QUOTE_ALREADY_SENT_MSG
                }
            }
        else:
            self.sale_order_sent = True
            self.ensure_one()
            config = self.env['ir.config_parameter'].sudo()
            company_ids_to_process = [i for i in map(int,
                                                     config.get_param('cgs.scheduled_renewal_company_ids_for_all').split(','))]
            template_id = self._find_mail_template()
            lang = self.env.context.get('lang')
            template = self.env['mail.template'].browse(template_id)
            custom_layout = "mail.mail_notification_paynow"

            if template.lang:
                lang = template._render_lang(self.ids)[self.id]

            ctx = {
                'default_model': 'sale.order',
                'default_res_id': self.ids[0],
                'default_use_template': bool(template_id),
                'default_template_id': template_id,
                'default_composition_mode': "comment",
                'mark_so_as_sent': True,
                'custom_layout': custom_layout,
                'proforma': self.env.context.get('proforma', False),
                'force_email': True,
                'model_description': self.with_context(lang=lang).type_name,
            }

            if self.company_id.id in company_ids_to_process and self.auto_convert:
                ctx["custom_layout"] = "cgs.mail_notification_paynow_all"
                # Note : Setting the subtype_id to `mt_note` to prevent the emails
                # from being sent to the followers of the object. This fixes an edge case where the billing contact and the
                # partner_id of the order share the same email which would result in a duplicate email.
                ctx["default_subtype_id"] = self.env['ir.model.data']._xmlid_to_res_id('mail.mt_note')
            return {
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'res_model': 'mail.compose.message',
                'views': [(False, 'form')],
                'view_id': False,
                'target': 'new',
                'context': ctx,
            }



    def _find_mail_template(self, force_confirmation_template=False):
        template_id = False
        config = self.env['ir.config_parameter'].sudo()
        company_ids_to_process = [i for i in map(int,
                                                 config.get_param('cgs.scheduled_renewal_company_ids_for_all').split(','))]

        if force_confirmation_template or (self.state == 'sale' and not self.env.context.get('proforma', False)):
            template_id = int(self.env['ir.config_parameter'].sudo().get_param('sale.default_confirmation_template'))
            template_id = self.env['mail.template'].search([('id', '=', template_id)]).id
            if not template_id:
                template_id = self.env['ir.model.data']._xmlid_to_res_id('sale.mail_template_sale_confirmation', raise_if_not_found=False)
        if not template_id:
            template_name = 'sale.email_template_edi_sale'
            if self.company_id.id in company_ids_to_process and self.auto_convert:
                template_name = 'cgs.custom_email_template_edi_sale_for_all'
            template_id = self.env['ir.model.data']._xmlid_to_res_id(template_name, raise_if_not_found=False)

        return template_id

    def _create_invoices(self, grouped=False, final=False):
        # To allow users to create one invoice per SO from `sale.advance.payment.inv`.
        # see odoo-dev/custom-addons/cgs/wizard/account_invoice_wiz.py:70
        if not grouped and self.env.context.get('one_invoice_per_so', False):
            grouped = True
        if final and self.env.context.get('job_uuid', False):
            invalid_orders = self.filtered(lambda item: any(
                l.qty_to_invoice < 0
                or (l.qty_to_invoice and l.price_total < 0)
                for l in item.order_line
            ))
            if invalid_orders:
                raise UserError(f"Error with orders: {', '.join(invalid_orders.mapped('name'))}. You cannot validate an invoice with a negative total amount. You should create a credit note instead.")
        moves = super(SaleOrder, self)._create_invoices(grouped=grouped, final=final)
        config = self.env['ir.config_parameter'].sudo()
        draft_invoice_company_ids = [i for i in
                                  map(int, config.get_param('cgs.draft_invoice_company_ids').split(','))]
        # Only auto-post invoices for companies that are not in the draft_invoice_company_ids list
        # and for moves that are in the current set of orders
        for order in self:
            if order.company_id.id not in draft_invoice_company_ids:
                for move in order.invoice_ids:
                    if move in moves and move.state == 'draft':
                        move.action_post()
        return moves

    def _create_invoices_for_renewals(self, grouped=False, final=False, draft=False):
        moves = super(SaleOrder, self)._create_invoices(grouped=grouped, final=final)
        if not draft:
            for order in self:
                for move in order.invoice_ids:
                    if move in moves and move.state == 'draft':
                        move.action_post()
        return moves

    @api.depends('state')
    def _compute_type_name(self):
        for record in self:
            record.type_name = _('Quotation') if record.state in ('draft', 'sent', 'cancel') else _('Order')

    @api.model
    def _create_sale_order_sequence(self, ir_seq_company_name, ir_seq_name, ir_seq_prefix):
        new_company_id = self.env['res.company'].search([('name', '=', ir_seq_company_name)]).id
        self.env['ir.sequence'].create({
            'name': ir_seq_name,
            'code': 'sale.order',
            'prefix': ir_seq_prefix,
            'padding': 4,
            'number_increment': 1,
            'company_id': new_company_id,
        })

    def action_open_ucc_order_wizard(self):
        values = {
            'ordered_by_account_id': self.ro_ordered_by_id.id,
            'ordered_by_contact_id': self.partner_id.id,
            'ordered_for_id': self.ordered_for_id.id,
            'delivery_contact_ids': self.partner_shipping_ids.ids,
            'delivery_contact_cc_ids': self.partner_shipping_cc_ids.ids,
            'invoice_contact_ids': self.partner_invoice_ids.ids,
        }
        wizard_id = self.env['cgs.order.wizard'].create(values)
        context = {'default_wizard_id': wizard_id.id,
                   'wizard_states': [('account', 'Account'), ('type_entity', 'Type/Entity'),
                                        ('entity_units', 'Entity/Units'),
                                        ('services', 'Services'),
                                        ('configuration', 'Configuration')],
                   'is_ucc_order_wizard': True, 'order_id': self.id,
                   'order_template': ORDER_TEMPLATE_UCC
                   }
        return {
            'view_mode': 'form',
            'view_id': self.env.ref('cgs_order_wizard.view_cgs_order_wizard_ucc_selection').id,
            'res_model': 'cgs.order.wizard.ucc.selection',
            'type': 'ir.actions.act_window',
            'target': 'new',
            'context': context,
            'name': 'Entity/Units'
        }

    def _notify_get_groups(self, msg_vals=None):
        groups = super()._notify_get_groups(msg_vals=msg_vals)

        self.ensure_one()
        access_link = None
        for group_name, _group_method, group_data in groups:
            if group_name == 'portal_customer':
                access_link = group_data['button_access']['url']

        button_access = {'url': access_link} if access_link else {}
        recipient_group = (
            'payment_recipient',
            lambda pdata: self.env['res.users'].search_count([('partner_id', '=', pdata['id'])]) == 0,
            {
                'has_button_access': True,
                'button_access': button_access,
                'notification_is_customer': True,
            }
        )
        groups.insert(0, recipient_group)

        return groups

    def _notify_classify_recipients(self, recipient_data, model_name, msg_vals=None):
        results = super(SaleOrder, self)._notify_classify_recipients(recipient_data, model_name, msg_vals)

        payment_base_url = self.get_payment_base_url()
        for result in results:
            if result['notification_group_name'] == 'payment_recipient':
                result['button_access']['url'] = result['button_access']['url'].replace(self.get_base_url(), payment_base_url)
        return results

    def get_payment_base_url(self):
        return self.env["ir.config_parameter"].sudo().get_param("cgs.payment_base_url")