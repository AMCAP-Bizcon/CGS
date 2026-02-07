import logging
from datetime import datetime

from odoo import api, fields, models
from odoo.addons.cgs.const import ORDER_PRIORITY, FILING_SPEED_ATTR_NAME, \
    JURISDICTION_ATTR_NAME, ENTITY_TYPE_ATTR_NAME, \
    PRODUCT_NAME_AR_OPT_IN, PRODUCT_NAME_RA_INCLUDED, PRODUCT_NAME_AR, PRODUCT_NAME_RA, \
    JURISDICTION_TYPE_ATTR_NAME, SUB_JURISDICTION_ATTR_NAME
from odoo.exceptions import UserError, ValidationError

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    entity_id = fields.Many2one('cgs.entity', domain="[('account_id', '=?', ordered_for_id)]",
                                index=True, copy=False)

    entity_type = fields.Selection(related='entity_id.entity_type', readonly=False)
    entity_status = fields.Selection(related='entity_id.status')

    valid_prod_tmpl_ids = fields.One2many(
        'product.template',
        compute='_get_valid_prod_tmpl_ids',
        store=False,
        Tracking=False
    )

    ro_entity_type = fields.Selection(related='entity_id.entity_type')
    ro_entity_name = fields.Char(related='entity_id.name', store=True)
    order_priority = fields.Selection(selection=ORDER_PRIORITY, tracking=True)
    # a version of the ro_entity_name to support case-insensitive search
    ro_entity_name_searchable = fields.Char(compute='_compute_ro_entity_name_searchable', store=True)

    # This field is intended to mirror the oob is_expired searchable field, but will be store so that it is
    # searchable from dashboard widgets, etc.  Since it is date dependent, it must be recomputed periodically rather
    # than via ORM updates
    is_expired_searchable = fields.Boolean(compute='_compute_is_expired_searchable', search='_search_is_expired_searchable')

    reminder_ids = fields.One2many('cgs.quote.reminder', 'order_id')

    includes_auto_ar = fields.Boolean(compute='_compute_includes_auto_ar')

    includes_ar = fields.Boolean(compute='_compute_includes_auto_ar')

    includes_governance_required = fields.Boolean(compute='_compute_includes_auto_ar')

    # If there is a notice associated with the order, it will get attached to the quote email automatically
    notice_id = fields.Many2one('cgs.entity.notice', tracking=True)
    notice_attachment = fields.Binary(related='notice_id.attachment_id.datas', string='Notice Download')
    notice_attachment_name = fields.Char(related='notice_id.attachment_id.name', string='Notice Attachment Name')

    governance_ids = fields.One2many('cgs.entity.governance', 'order_id')
    bill_group_id = fields.Many2one(related='entity_id.bill_group_id', store=True)
    billing_method_id = fields.Many2one(
        'subscription.renewal.setting', compute='_compute_billing_method', store=True
    )
    billing_in_arrears_frequency_id = fields.Many2one(
        "subscription.renewal.setting",
        compute="_compute_billing_method",
        store=True,
    )

    @api.depends('partner_invoice_id')
    def _compute_billing_method(self):
        billing_in_arrears = self.env.ref("cgs.billing_method_in_arrears")
        for record in self:
            account = record.partner_invoice_id.parent_id
            if record.auto_created or record.auto_convert:
                record.billing_method_id = account.implied_renewal_billing_method_id
            else:
                record.billing_method_id = account.implied_transactional_billing_method_id
            if record.billing_method_id == billing_in_arrears:
                record.billing_in_arrears_frequency_id = account.implied_billing_in_arrears_frequency_id
            else:
                record.billing_in_arrears_frequency_id = False

    # Use for add or track tag_ids in the chatter box
    def tag_ids_message_post(self, tags_name_old = [], tags_name_new = []):
        message = 'Tags: {} > {}'.format(', '.join(tags_name_old),', '.join(tags_name_new))
        # Here message_post is use for passing message on the chatter
        self.message_post(body=message)

    # For Tracking tag_ids (Tags) in chatter
    def write(self, vals):
        if vals.get('tag_ids'):
            # Get Old values of tag_ids
            tag_ids_old = self.tag_ids.ids
            tag_ids_old.sort()
            tags_name_old = self.tag_ids.mapped('name')

            rslt = super(SaleOrder, self).write(vals)

            # Get New values of tag_ids
            tag_ids_new = self.tag_ids.ids
            tag_ids_new.sort()
            tags_name_new = self.tag_ids.mapped('name')

            if tag_ids_old != tag_ids_new:
                self.tag_ids_message_post(tags_name_old, tags_name_new)
        else:
            rslt = super(SaleOrder, self).write(vals)
        return rslt

    @staticmethod
    def _is_renewal_open(cls, date_order=None):
        """
            This method returns true if the order date is later in the year than the configure DE renewal open
            date otherwise false
        :return:
        """
        if not date_order:
            date_order = datetime.now()

        config = cls.env['ir.config_parameter'].sudo()
        renew_config = config.get_param('cgs.de_renewal_open')

        renewal_open = f'{renew_config}-{date_order.year}'

        return date_order >= datetime.strptime(renewal_open, '%m-%d-%Y')

    @api.constrains('order_line')
    def _validate_de_lines(self):
        for order in self:
            is_renewal_open = order._is_renewal_open(self, order.date_order)
            if is_renewal_open:
                for line in order.order_line:
                    if line.jurisdiction_id and line.jurisdiction_id.name.lower() == 'delaware':

                        product = line.product_template_id
                        product_ar_opt_in = self.env.ref(PRODUCT_NAME_AR_OPT_IN)
                        if product == product_ar_opt_in:
                            raise ValidationError(
                                f'Please use the {self.env.get_record_name_by_xml_id(PRODUCT_NAME_AR)} product while the renewal period is active '
                                f'rather than {self.env.get_record_name_by_xml_id(PRODUCT_NAME_AR_OPT_IN)}')
                        elif product.name == PRODUCT_NAME_RA_INCLUDED:
                            raise ValidationError(
                                f'Please use the {self.env.get_record_name_by_xml_id(PRODUCT_NAME_RA)} product while the renewal period is active '
                                f'rather than {PRODUCT_NAME_RA_INCLUDED}')

    def _compute_includes_auto_ar(self):
        for record in self:
            includes_auto_ar = False
            includes_ar = False
            includes_governance_required = False

            for line in record.order_line:
                if line.product_template_id._is_ar():
                    includes_ar = True
                    if line._is_auto_ar():
                        includes_auto_ar = True
                if line._is_governance_required():
                    includes_governance_required = True

            # if ar not on regular lines, check optional lines as well.
            if not includes_ar:
                for line in record.sale_order_option_ids:
                    if line.product_id.product_tmpl_id._is_ar():
                        includes_ar = True
                        break

            record.includes_auto_ar = includes_auto_ar
            record.includes_ar = includes_ar
            record.includes_governance_required = includes_governance_required

    @api.depends('validity_date')
    def _compute_is_expired_searchable(self):
        today = fields.Date.today()
        for order in self:
            order.is_expired_searchable = (
                    order.state in ['sent', 'draft']
                    and order.validity_date
                    and order.validity_date < today
            )

    def _search_is_expired_searchable(self, operator, value):
        domain = [] if (operator == '=') == value else ['!']
        domain += ['&', ('state', 'in', ['sent', 'draft']), ('validity_date', '<', fields.Date.today())]
        return domain

    @api.depends('ro_entity_name')
    def _compute_ro_entity_name_searchable(self):
        for order in self:
            if order.ro_entity_name:
                order.ro_entity_name_searchable = order.ro_entity_name.casefold()

    def _is_llc_formation_or_qualification(self):
        if self.entity_id.entity_type not in ['LLC', 'LLC- Series']:
            return False

        for line in self.order_line:
            product_template_id = line.product_template_id
            if (line.product_uom_qty > 0 and
                    (product_template_id.is_formation() or product_template_id.is_qualification())):
                return True

        return False

    @api.model
    def _update_renewable_status(self):
        # set active subscription status to false when the subscription expiration date has passed
        expired_subscription_order_lines = self.env['sale.order.line'].search(
            [('order_id.state', 'in', ['sale', 'done']), ('is_active_subscription', '=', True),
             ('subscription_end_date', '<', fields.Date.today())])
        expired_subscription_order_lines.write({'is_active_subscription': False})

        _logger.info("Updated active status for %d expired subscriptions" % len(expired_subscription_order_lines))

    def _get_order_entity_type_name(self):
        # Ensure the method is called on a single record
        self.ensure_one()
        return self.entity_id.entity_type

    def _get_valid_prod_tmpl_ids(self):
        for record in self:
            entity_type_name = record._get_order_entity_type_name()
            # want to include products that have no entity type lines
            # as well as products that do have a line for entity type; with the applicable entity types
            # get all the product templates with the selected entity type

            # products where there is a line for entity type
            entity_prod_tmpl_attrs = self.env['product.template.attribute.value'].search(
                [
                    ('name', '=', entity_type_name)
                ]
            ).read(['product_tmpl_id'])

            entity_attr = self.env['product.attribute'].search(
                [
                    ('name', '=', ENTITY_TYPE_ATTR_NAME)
                ]
            )

            product_tmpls_with_entity_enabled = entity_attr.mapped('product_tmpl_ids').ids

            # want all the product templates w/o an entity type line
            products_tmpls_with_entity_disabled = self.env['product.template'].search(
                [
                    ('id', 'not in', product_tmpls_with_entity_enabled)
                ]
            ).ids

            allowed_prod_tmpl_ids = [attr['product_tmpl_id'][0] for attr in entity_prod_tmpl_attrs]
            allowed_prod_tmpl_ids += products_tmpls_with_entity_disabled
            # populate the order lines product template id with the correct domain
            record.valid_prod_tmpl_ids = allowed_prod_tmpl_ids

    @api.onchange('entity_type')
    def _entity_type_change(self):
        # Even though entity_type is a related field, this onchange handling is necessary otherwise order fields
        # dependent on entity type will not update until a save action
        self.entity_id.entity_type = self.entity_type
        self.ro_entity_type = self.entity_type
        self._verify_entity_type_change()
        if self.entity_id:
            return self._get_entity_info_message()

    @api.depends('entity_id.name')
    def _compute_entity_name(self):
        for order in self:
            if order.entity_id:
                order.entity_name = order.entity_id.name

    @api.onchange('entity_id')
    def _verify_entity_type_change(self):
        is_entity_set = False
        for record in self:
            if record.entity_id:
                is_entity_set = True
                record._get_valid_prod_tmpl_ids()
                for line in record.order_line:
                    line._resolve_product_id()
        if is_entity_set:
            return self._get_entity_info_message()

    def _get_entity_info_message(self):
        return {'value': {}, 'warning': {'title': 'Information',
                                         'message': 'Please note, updating this order\'s entity information will also '
                                                    'update order line item pricing.  '
                                                    'Please ensure pricing information is accurate.'}}

    @api.onchange('ordered_for_id')
    def onchange_ordered_for_id_entity(self):
        self.entity_id = None

    def action_details(self, is_confirm=False):
        result = self._get_detail_view(is_confirm)
        return result

    def _get_detail_view(self, is_confirm, formation_jurisdiction_id=None):
        view_id = self.env.ref('cgs_entity.cgs_entity_view_form_modal').id
        context = self._context.copy()
        context['default_order_ids'] = [self.id]
        context['default_account_id'] = self.ordered_for_id.id
        context['active_id'] = self.id
        context['active_model'] = self._name
        context['is_confirm'] = is_confirm
        context['validate_management_structure'] = self._is_llc_formation_or_qualification()

        return {
            'name': 'Entity Information',
            'view_mode': 'form',
            'views': [(view_id, 'form')],
            'res_model': self.entity_id._name,
            'view_id': view_id,
            'type': 'ir.actions.act_window',
            'res_id': self.entity_id.id,
            'target': 'new',
            'tag': 'reload',
            'context': context
        }

    def _get_product(self, product_name=None, entity=None, jurisdiction=None, filing_speed=None, filing_speed_name=None,
                     jurisdiction_name=None, sub_jurisdiction=None, jurisdiction_type=None, entity_type=None, product_unique_id=None,
                     sub_jurisdiction_name=None, jurisdiction_type_name=None):
        entity_type = entity_type or entity and entity.entity_type
        jurisdiction = jurisdiction and jurisdiction.name or jurisdiction_name
        filing_speed = filing_speed and filing_speed.name or filing_speed_name
        sub_jurisdiction = sub_jurisdiction and sub_jurisdiction.name or sub_jurisdiction_name
        jurisdiction_type = jurisdiction_type and jurisdiction_type.name or jurisdiction_type_name

        search_domain = [('active', '=', True)]
        if product_name:
            product = self.env['product.template'].search([('name', '=', product_name)], limit=2)
        elif product_unique_id:
            product = self.env.ref(product_unique_id)
        else:
            raise ValueError("Only one of product_name or product_unique_id should be provided.")

        attributes = product.attribute_line_ids.attribute_id.mapped("name")
        if entity_type and ENTITY_TYPE_ATTR_NAME in attributes:
            search_domain.append(('product_template_attribute_value_ids.name', '=', entity_type))
        if jurisdiction and JURISDICTION_ATTR_NAME in attributes:
            search_domain.append(('product_template_attribute_value_ids.name', '=', jurisdiction))

        if filing_speed and FILING_SPEED_ATTR_NAME in attributes:
            search_domain.append(('product_template_attribute_value_ids.name', '=', filing_speed))

        if sub_jurisdiction and SUB_JURISDICTION_ATTR_NAME in attributes:
            search_domain.append(('product_template_attribute_value_ids.name', '=', sub_jurisdiction))

        if jurisdiction_type and JURISDICTION_TYPE_ATTR_NAME in attributes:
            search_domain.append(('product_template_attribute_value_ids.name', '=', jurisdiction_type))
        return product.product_variant_ids.filtered_domain(search_domain)

    def _create_order_line(self, product_name, entity=None, jurisdiction=None, filing_speed=None, quantity=1,
                           product=None, optional=False, search_term_id=None, sub_jurisdiction=None,
                           jurisdiction_type=None, filing_speed_name=None, default=None, entity_type=None):

        self = self.with_company(self.company_id.id)
        line = None
        values = default or {}
        if not product:
            product = self._get_product(product_name, entity, jurisdiction, filing_speed,
                                        sub_jurisdiction=sub_jurisdiction, jurisdiction_type=jurisdiction_type,
                                        filing_speed_name=filing_speed_name, entity_type=entity_type)
        if len(product) == 1:
            if optional:
                values.update({
                    'order_id': self.id,
                    'name': product.name,
                    'product_id': product.id,
                    'quantity': quantity,
                    'uom_id': 1,
                })
                # first create the optional line object in memory which will allow the price calculation to occur before
                # the database insert, since price is a required field
                optional_line = self.env["sale.order.option"].new(values)

                optional_line._onchange_product_id()

                values = optional_line._convert_to_write(optional_line._cache)
                line = self.env["sale.order.option"].create(values)

            else:
                values.update({
                    'order_id': self.id,
                    'name': product.name,
                    'product_id': product.id,
                    'product_template_id': product.product_tmpl_id.id,
                    'product_uom_qty': quantity,

                    'jurisdiction_id': product.product_template_attribute_value_ids.filtered(
                        lambda v: v.attribute_id.name == JURISDICTION_ATTR_NAME).id,

                    "filing_speed_id": product.product_template_attribute_value_ids.filtered(
                        lambda v: v.attribute_id.name == FILING_SPEED_ATTR_NAME).id,

                    "search_term_id": search_term_id,

                    "sub_jurisdiction_id": product.product_template_attribute_value_ids.filtered(
                        lambda v: v.attribute_id.name == SUB_JURISDICTION_ATTR_NAME).id,

                    "jurisdiction_type_id": product.product_template_attribute_value_ids.filtered(
                        lambda v: v.attribute_id.name == JURISDICTION_TYPE_ATTR_NAME).id,

                })
                if product.product_tmpl_id.is_agent_service:
                    jurisdiction_ptav_id = product.product_template_attribute_value_ids.filtered(
                        lambda v: v.attribute_id.name == JURISDICTION_ATTR_NAME)
                    values.update({
                        # GALAXY-3419 - Allow users to edit agent address by copying RA address without specifying duplication source
                        'agent_id': self.env["cgs.ra.address"].get_address(self.company_id, jurisdiction_ptav_id.product_attribute_value_id, False).id
                    })
                line = self.env["sale.order.line"].create(values)
                line._onchange_product_id()
            return line
        else:
            if sub_jurisdiction or jurisdiction_type:
                raise UserError(
                    f"The service you entered does not exist in the jurisdiction. "
                    f"Please confirm if the service is set up properly")
            jurisdiction_name = jurisdiction.name if jurisdiction else "None"
            entity_name = entity.name if entity else "None"
            filing_speed_name = filing_speed.name if filing_speed else "None"
            raise UserError(
                    f"Unable to find product name: {product_name}, jurisdiction: {jurisdiction_name}, entity: "
                    f"{entity_name}, filing speed: {filing_speed_name}")

    def _get_last_renewal_reminder_sent(self, reminder_type):
        model = 'cgs.quote.reminder' if (reminder_type == 'quote') else 'cgs.invoice.reminder'
        domain = [('order_id', '=', self.id)]
        email = self.env[model].search(domain, order='create_date DESC', limit=1)
        return email

    def _prepare_invoice(self):
        res = super()._prepare_invoice()
        if not res.get("invoice_type_id"):
            if self.env.context.get('default_invoice_type_id'):
                invoice_type_id = self.env.context['default_invoice_type_id']
            elif self.auto_convert or self.auto_created:
                # Keep this logic in sync with the `_compute_billing_method` method.
                invoice_type_id = self.env.ref("cgs_entity.invoice_type_renewals").id
            else:
                # TODO: Add special handling to AR Filing and SOPs
                invoice_type_id = self.env.ref("cgs_entity.invoice_type_transactional").id
            res["invoice_type_id"] = invoice_type_id
        return res
