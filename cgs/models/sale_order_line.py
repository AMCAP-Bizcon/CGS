from collections import defaultdict
from odoo import api, models, fields
from odoo.tools.misc import formatLang
import logging
from odoo.addons.cgs.const import JURISDICTION_ATTR_NAME, FILING_SPEED_ATTR_NAME, ENTITY_TYPE_ATTR_NAME, \
    PRODUCT_CATEGORY_NAME_ADJUSTMENT, SUBSCRIPTION_AUTO_RENEW_SETTING, SUBSCRIPTION_MANUAL_RENEW_SETTING, \
    SUBSCRIPTION_INHERIT_PARENT_SETTING, SUBSCRIPTION_DISABLED, SUB_JURISDICTION_ATTR_NAME, \
    JURISDICTION_TYPE_ATTR_NAME, SUBSCRIPTION_SETTINGS, UCC_FILING_PRODUCTS
from odoo.addons.cgs_order_wizard.const import UCC_COPY


_logger = logging.getLogger(__name__)

# Selection options for Base Cost Update Reason
BASE_COST_UPDATE_REASON_SELECTION = [
    ('cost_varies_filing', 'Cost varies filing'),
    ('wrong_state_cost', 'Galaxy pulling wrong state costs'),
    ('mistake_filing', 'Mistake in filing'),
    ('state_fee_changed', 'State changed fee'),
    ('vendor_fee_changed', "Vendor's fee changed"),
]


class SaleOrderLine(models.Model):
    _name = "sale.order.line"
    _inherit = ['sale.order.line', 'sale.order.line.mixing', 'sorted.lines.mixin']

    # Fields to track for change logging (per User Story GALAXY-3941)
    TRACKED_FIELDS = ['base_cost', 'base_cost_update_reason', 'price_total']

    # Custom label overrides when field.string differs from desired display label
    _TRACKING_FIELD_LABELS = {
        'price_total': 'Line Item Total',  # Override: field.string is "Total"
    }

    base_cost_update_reason = fields.Selection(
        selection=BASE_COST_UPDATE_REASON_SELECTION,
        string="Base Cost Update Reason",
    )

    product_uom_qty = fields.Float(digits=(4, 0))

    country_id = fields.Many2one('res.country', default=lambda self: self.env['res.country'].browse([(233)]))

    price_editable = fields.Boolean(compute='_compute_price_editable')

    valid_jurisdiction_ids = fields.One2many(
        'product.template.attribute.value',
        compute='_compute_valid_jurisdiction_ids',
        default=False
    )

    jurisdiction_id = fields.Many2one(
        comodel_name='product.template.attribute.value',
        string=JURISDICTION_ATTR_NAME,
        domain="[ \
            ('attribute_id.name', '=', 'Jurisdiction'), \
            ('product_tmpl_id', '=', product_template_id) \
        ]"
    )

    valid_sub_jurisdiction_ids = fields.One2many(
        'product.template.attribute.value',
        compute='_compute_valid_sub_jurisdiction_ids'
    )

    sub_jurisdiction_id = fields.Many2one(
        comodel_name='product.template.attribute.value',
        string=SUB_JURISDICTION_ATTR_NAME,
        domain="[ \
            ('attribute_id.name', '=', 'Sub Jurisdiction'), \
            ('product_tmpl_id', '=', product_template_id) \
        ]"
    )

    valid_jurisdiction_type_ids = fields.One2many(
        'product.template.attribute.value',
        compute='_compute_valid_jurisdiction_type_ids'
    )

    jurisdiction_type_id = fields.Many2one(
        comodel_name='product.template.attribute.value',
        string=JURISDICTION_TYPE_ATTR_NAME,
        domain="[ \
            ('attribute_id.name', '=', 'Jurisdiction Type'), \
            ('product_tmpl_id', '=', product_template_id) \
        ]"
    )

    jurisdiction_name = fields.Char(string='Jurisdiction', related='jurisdiction_id.name', store=True)
    filing_speed_name = fields.Char(related='filing_speed_id.name')

    valid_filing_speed_ids = fields.One2many(
        'product.template.attribute.value',
        compute='_compute_valid_sub_jurisdiction_ids'
    )

    filing_speed_id = fields.Many2one(
        comodel_name='product.template.attribute.value',
        string=FILING_SPEED_ATTR_NAME,
        domain="[ \
            ('attribute_id.name', '=', 'Filing Speed'), \
            ('product_tmpl_id', '=', product_template_id) \
        ]"
    )

    actual_jurisdiction_id = fields.Many2one(string='Jurisdiction',
                                             related='jurisdiction_id.product_attribute_value_id', store=True)

    actual_sub_jurisdiction_id = fields.Many2one(string='Sub Jurisdiction',
                                             related='sub_jurisdiction_id.product_attribute_value_id', store=True)

    actual_jurisdiction_type_id = fields.Many2one(string='Jurisdiction Type',
                                             related='jurisdiction_type_id.product_attribute_value_id', store=True)

    actual_filing_speed_id = fields.Many2one(string='Filing Speed',
                                             related='filing_speed_id.product_attribute_value_id', store=True)

    # is there a product template attribute line for entity type?
    prod_tmpl_entity_enabled = fields.Boolean(compute="_compute_attribute_enabled")
    prod_tmpl_jurisdiction_enabled = fields.Boolean(compute="_compute_attribute_enabled")
    prod_tmpl_filing_speed_enabled = fields.Boolean(compute="_compute_attribute_enabled")
    prod_tmpl_sub_jurisdiction_enabled = fields.Boolean(compute="_compute_attribute_enabled")
    prod_tmpl_jurisdiction_type_enabled = fields.Boolean(compute="_compute_attribute_enabled")

    # delivery_type_id = fields.Many2one(comodel_name='product.template.attribute.value', required=True,
    #                                    domain=[('attribute_id.name', '=', 'Delivery Type')])

    service_fee = fields.Monetary(compute='_compute_service_fee', copy=True, store=True, readonly=False)

    cost = fields.Monetary(compute='_compute_cost', copy=True, store=True)

    expedite_cost = fields.Monetary(compute='_compute_other_costs', string='Expedite Cost', default='', copy=True, store=True, readonly=False)
    base_cost = fields.Monetary(compute='_compute_other_costs', string='Base Cost', default=0, copy=True, store=True, readonly=False)
    state_cost = fields.Monetary(compute='_compute_state_cost', string='Total State Cost', default=0, copy=True, store=True, readonly=False)

    item_number = fields.Char(required=True, copy=False, readonly=True, default=lambda self: self._get_next_number())

    subscription_start_date = fields.Date(copy=False)
    subscription_end_date = fields.Date(copy=False)
    is_active_subscription = fields.Boolean(compute='_compute_is_active_subscription', copy=False, store=True)
    due_date = fields.Date(copy=False)
    search_term_id = fields.Many2one('search.term', 'sale_order_line_id')
    sub_renewal_default = fields.Selection(selection=[SUBSCRIPTION_INHERIT_PARENT_SETTING, SUBSCRIPTION_AUTO_RENEW_SETTING, SUBSCRIPTION_MANUAL_RENEW_SETTING, SUBSCRIPTION_DISABLED], default=SUBSCRIPTION_INHERIT_PARENT_SETTING[0])
    parent_renewal = fields.Char(compute='_compute_parent_renewal')
    is_search_editable = fields.Boolean(default=False)
    profit = fields.Monetary(compute='_compute_profit', store=True)
    search_term = fields.Char(related="search_term_id.name", readonly=False, store=True)

    ar_state_requirements = fields.Text()
    ar_state_req_notes = fields.Text()
    ar_custom_fee_one = fields.Monetary()
    ar_custom_fee_notes = fields.Text()
    ar_filing_state_fee = fields.Monetary()
    ar_filing_state_fee_notes = fields.Text()
    ar_filing_state_tax_fee = fields.Monetary()
    ar_filing_state_convenience_fee = fields.Monetary()
    ar_filing_state_penalty = fields.Monetary()

    is_ar_filing = fields.Boolean(related='product_template_id.is_ar_filing')
    def _ar_data_from_variant(self):
        product = self.product_id
        self.write(
            dict(
                ar_state_requirements=product.ar_filing_state_requirements,
                ar_state_req_notes=product.ar_filing_state_req_notes,
                ar_custom_fee_one=product.ar_custom_fee_one,
                ar_custom_fee_notes=product.ar_custom_fee_one_notes,
                ar_filing_state_fee=product.ar_variant_filing_state_fee,
                ar_filing_state_fee_notes=product.ar_variant_filing_state_fee_notes,
                ar_filing_state_tax_fee=product.ar_variant_filing_state_tax_fee,
                ar_filing_state_convenience_fee=product.ar_variant_filing_state_convenience_fee,
                ar_filing_state_penalty=product.ar_variant_filing_state_penalty,
            )
        )

    @api.depends("product_template_id")
    def _compute_valid_jurisdiction_ids(self):
        """Compute method to get product template from product variant"""
        # Override in odoo-dev/custom-addons/cgs_entity/models/sale_order_line.py
        for record in self:
            record.product_template_id = record.product_id.product_tmpl_id

    @api.depends("jurisdiction_id", "product_template_id")
    def _compute_valid_sub_jurisdiction_ids(self):
        """Compute valid sub-jurisdictions and filing speeds based on jurisdiction"""
        # Override in odoo-dev/custom-addons/cgs_entity/models/sale_order_line.py
        for record in self:
            record.valid_sub_jurisdiction_ids = False
            record.valid_filing_speed_ids = False

    @api.depends("sub_jurisdiction_id", "product_template_id")
    def _compute_valid_jurisdiction_type_ids(self):
        """Compute valid jurisdiction types based on selected sub-jurisdiction"""
        # Override in odoo-dev/custom-addons/cgs_entity/models/sale_order_line.py
        for record in self:
            record.valid_jurisdiction_type_ids = False

    @api.depends('service_fee', 'product_uom_qty', 'discount')
    def _compute_profit(self):
        for record in self:
            # TODO: We are assuming the discount will always be a fixed value not percent,
            #  so this need to be revisited if we allow percent discounts.
            record.profit = record.service_fee  * record.product_uom_qty - record.discount

    def _get_next_number(self):
        seq = self.env['ir.sequence'].next_by_code('sale.order.line')
        return seq

    @api.onchange('product_template_id')
    def _compute_price_editable(self):
        for line in self:
            line.price_editable = False

            if self.env.user.has_group('cgs.cgs_pricing_manager'):
                line.price_editable = True

            elif line.product_template_id.categ_id and \
                    line.product_template_id.categ_id.name == PRODUCT_CATEGORY_NAME_ADJUSTMENT:
                line.price_editable = True

    # Overriding this method so that changes to uom fields(i.e. quantity), do not overwrite pricing overrides
    def product_uom_change(self):
        super(SaleOrderLine, self).product_uom_change()
        self._update_price_unit()

    def _update_sub_jurisdiction(self):
        ids = False
        if self.jurisdiction_id and self.product_template_id:
            domain = [
                {
                    "value_id": self.jurisdiction_id.id,
                    "attribute_name": JURISDICTION_ATTR_NAME
                }
            ]
            ids = self.product_template_id.get_valid_attribute_values(domain, attribute_name=SUB_JURISDICTION_ATTR_NAME)
        return ids

    def _update_jurisdiction_type(self):
        ids = False
        if self.jurisdiction_id and self.product_template_id and self.sub_jurisdiction_id:
            domain = [
                {
                    "value_id": self.jurisdiction_id.id,
                    "attribute_name": JURISDICTION_ATTR_NAME
                },
                {
                    "value_id": self.sub_jurisdiction_id.id,
                    "attribute_name": SUB_JURISDICTION_ATTR_NAME
                }
            ]
            ids = self.product_template_id.get_valid_attribute_values(domain, attribute_name=JURISDICTION_TYPE_ATTR_NAME)
        return ids
    
    def _calculate_other_costs(self):
        for line in self:
            line.state_cost = (line.base_cost or 0.0) + (line.expedite_cost or 0.0)
 

    @api.onchange('expedite_cost', 'base_cost', 'service_fee')
    def _update_price_unit(self):
        """Single source of truth for computing price_unit from cost components."""
        for line in self:
            if line.price_editable:
                line.price_unit = line.base_cost + line.expedite_cost + line.service_fee
                
        self._calculate_other_costs()  

    @api.onchange('product_template_id')
    def _compute_attribute_enabled(self):
        for record in self:
            if record.product_template_id:
                record.prod_tmpl_jurisdiction_enabled = record.product_template_id._attribute_line_enabled(
                    JURISDICTION_ATTR_NAME
                )

                record.prod_tmpl_filing_speed_enabled = record.product_template_id._attribute_line_enabled(
                    FILING_SPEED_ATTR_NAME
                )

                record.prod_tmpl_entity_enabled = record.product_template_id._attribute_line_enabled(
                    ENTITY_TYPE_ATTR_NAME
                )

                record.prod_tmpl_sub_jurisdiction_enabled = record.product_template_id._attribute_line_enabled(
                    SUB_JURISDICTION_ATTR_NAME
                )

                record.prod_tmpl_jurisdiction_type_enabled = record.product_template_id._attribute_line_enabled(
                    JURISDICTION_TYPE_ATTR_NAME
                )
            else:
                record.prod_tmpl_jurisdiction_enabled = False
                record.prod_tmpl_filing_speed_enabled = False
                record.prod_tmpl_entity_enabled = False
                record.prod_tmpl_sub_jurisdiction_enabled = False
                record.prod_tmpl_jurisdiction_type_enabled = False

    @api.onchange('country_id')
    def _onchange_country_id(self):
        res = {'domain': {'state_id': []}}
        if self.country_id:
            res['domain']['state_id'] = [('country_id', '=', self.country_id.id)]
        return res

    def _get_cost(self):
        record = self
        return record.product_id.standard_price

    def _compute_cost(self):
        for record in self:
            if record.price_editable and record.cost:
                record._update_price_unit()
            else:
                record.cost = record._get_cost()

    @api.onchange('product_template_id')
    def _compute_service_fee(self):
        for record in self:
            if record.price_editable and record.service_fee:
                record._update_price_unit()
            else:
                record.service_fee = record._get_service_fee(uom=record.product_uom.id, quantity=record.product_uom_qty or 1.0)
    
    # This ensures Total State Cost updates immediately when you edit Base Cost.
    # Note: Even when base_cost and expedite_cost are computed fields they are also editable,
    # so state_cost can’t be computed in the same method only.
    @api.depends('base_cost', 'expedite_cost')
    def _compute_state_cost(self):
        self._calculate_other_costs()

    @api.depends('product_id') 
    def _compute_other_costs(self):
        super()._compute_other_costs()
        # Note: redundant call to _calculate_other_costs() removed. 
        # Since super() updates base_cost/expedite_cost, the _compute_state_cost method 
        # (which depends on them) will automatically trigger.

    @api.onchange('product_id')
    def _onchange_product_id(self):
        # The product ID field is not changed via the order form, but by resolving a product_id (variant) once all
        # needed attributes are set.  This function will get called when the product_id is set at that point.  Leaving
        # onchange decorator in place in case that changes in the future, but has not effect for now.
        for record in self:
            if record.product_id:
                record.cost = record._get_cost()
                record.service_fee = record._get_service_fee(uom=record.product_uom.id, quantity=record.product_uom_qty or 1.0)
                record._compute_other_costs()

            # Check if the line is actually created in DB
            if record:
                # Check if the newly created product is UCC or not
                if not record.search_term_id.id and record.product_id.is_ucc_product():
                    # UCC product created. Create search term and regarding with empty values
                    search_term = self._create_empty_search_term_and_regarding(record)
                    record.search_term_id = search_term.id

    def _update_product_attributes(self, update_values):
        ptav_ids = self.product_id.product_template_attribute_value_ids

        jurisdiction_id = ptav_ids.filtered(lambda x: x.attribute_id.name == JURISDICTION_ATTR_NAME)
        if not self.jurisdiction_id and jurisdiction_id:
            update_values['jurisdiction_id'] = jurisdiction_id

        filing_speed_id = ptav_ids.filtered(lambda x: x.attribute_id.name == FILING_SPEED_ATTR_NAME)
        if not self.filing_speed_id and filing_speed_id:
            update_values['filing_speed_id'] = filing_speed_id

    @api.model_create_multi
    def create(self, vals_list):
        # Handle both single dict and list of dicts for backwards compatibility
        if isinstance(vals_list, dict):
            vals_list = [vals_list]

        results = super().create(vals_list)

        for result, vals in zip(results, vals_list):
            # If any of the cost fields are not provided, initialize them all with product values which are then
            # overridden with provided values below.
            if not vals.get('base_cost') or not vals.get('expedite_cost') or not vals.get('service_fee'):
                result._onchange_product_id()

            # Updating the cost and service fee values explicitly since they won't get saved if the user ovverrides
            # pricing with 0 when thy are created.
            update_values = {
                f: vals[f] for f in {'service_fee', 'cost', 'base_cost', 'expedite_cost'} if f in vals
            }
            result._update_product_attributes(update_values)

            if 'search_copies' in vals and vals['search_copies'] == 'yes':
                result.order_id._create_order_line(UCC_COPY, jurisdiction=result.jurisdiction_id,
                                                    search_term_id=result.search_term_id.id,
                                                    sub_jurisdiction=result.sub_jurisdiction_id,
                                                    jurisdiction_type=result.jurisdiction_type_id,
                                                    filing_speed_name=result.filing_speed_id.name)
            if len(update_values) > 0:
                result.update(update_values)

        return results

    def _get_juridsiction(self):
        jurisdiction = self.env['res.country.state']
        if self.jurisdiction_id:
            jurisdiction = self.env['res.country.state'].search([('name', '=', self.jurisdiction_id.name)], limit=1)
        return jurisdiction

    @api.model
    def _create_sale_order_line_sequence(self, ir_seq_company_name, ir_seq_name, ir_seq_prefix):
        new_company_id = self.env['res.company'].search([('name', '=', ir_seq_company_name)]).id
        self.env['ir.sequence'].create({
            'name': ir_seq_name,
            'code': 'sale.order.line',
            'prefix': ir_seq_prefix,
            'padding': 5,
            'number_increment': 1,
            'company_id': new_company_id,
        })

    @api.depends('order_id.state', 'product_template_id.subscription_type', 'subscription_end_date')
    def _compute_is_active_subscription(self):
        for record in self:
            if record.order_id.state in ['sale', 'done'] \
                    and record.product_template_id.subscription_type != 'none' \
                    and record.product_uom_qty > 0 \
                    and (record.subscription_end_date >= fields.Date.today() if record.subscription_end_date else True):
                record.is_active_subscription = True
            else:
                record.is_active_subscription = False

    # Recursive function to get the root value of sub_renewal_default in nested accounts
    def get_parent_renewal(self, account):
        if account.sub_renewal_default != SUBSCRIPTION_INHERIT_PARENT_SETTING[0]:
            return account.sub_renewal_default

        elif account.sub_renewal_default == SUBSCRIPTION_INHERIT_PARENT_SETTING[0] and not account.parent_id:
            return account.company_id.sub_renewal_default

        return self.get_parent_renewal(account.parent_id)

    @api.depends('sub_renewal_default')
    def _compute_parent_renewal(self):
        for record in self:
            if record.sub_renewal_default == SUBSCRIPTION_INHERIT_PARENT_SETTING[0]:
                parent_renewal = record.get_parent_renewal(record.account_id)
                record.parent_renewal = SUBSCRIPTION_SETTINGS[parent_renewal]
            else:
                record.parent_renewal = SUBSCRIPTION_SETTINGS[record.sub_renewal_default]

    def _check_payment_and_cancel(self):
        order = self.order_id
        if order.invoice_count > 0 or order.payment_status != 'unpaid':
            _logger.info(
                'Order line: %s from Renewal Order: %s cannot be cancelled. '
                'Payment status: %s, Invoice Count: %s',
                self.product_template_id.name, order.name,
                order.payment_status, order.invoice_count)
            return False
        else:
            self._cancel_order_line()
            _logger.info('Order line %s from Renewal Order %s has been cancelled',
                         self.product_template_id.name, order.name)
            return True

    def _cancel_order_line(self):
        self.product_uom_qty = 0
        order = self._cancel_order_if_all_order_lines_cancelled()
        if order:
            _logger.info(f'Order {self.order_id.name} has been set to Cancelled')

    def _cancel_order_if_all_order_lines_cancelled(self):
        order_lines = self.order_id.order_line
        all_lines_cancelled = all(line.product_uom_qty == 0 for line in order_lines)
        if all_lines_cancelled:
            self.order_id.action_cancel()
            return True
        return False

    def _create_empty_search_term_and_regarding(self, line):
        search_term = self.env['search.term'].create({'name': ''})
        self.env['search.term.regarding.info'].create({
            'search_term_id': search_term.id,
            'copies': 'no' if line.product_id.product_tmpl_id.name in
                              UCC_FILING_PRODUCTS else '',
        })
        return search_term

    def _send_subscription_cancel_delay_mail(self):
        template_id = self.env.ref('cgs.email_template_subscription_cancel_mp')
        config = self.env['ir.config_parameter'].sudo()
        subscription_cancel_email_to = config.get_param('cgs.cgs_config_subscription_cancel_email_to')
        return self.order_id.with_context(email_to=subscription_cancel_email_to, item_number=self.item_number, jurisdiction=self.jurisdiction_name, product_template=self.product_template_id.name).message_post_with_template(template_id.id, composition_mode='mass_post')

    def write(self, vals):
        # Track field changes if any tracked fields are being updated
        # Skip tracking if called from fulfillment to allow consolidated logging there
        skip_tracking = self.env.context.get('skip_line_tracking', False)
        track_changes = not skip_tracking and vals and set(vals.keys()) & set(self.TRACKED_FIELDS)
        if track_changes:
            old_values = self._get_tracking_values()

        res = super().write(vals)

        if {'base_cost', 'expedite_cost', 'service_fee'}.intersection(vals):
            self._update_price_unit()

        # Post tracking messages for field changes
        if track_changes:
            new_values = self._get_tracking_values()
            changes_by_order = self._detect_field_changes(old_values, new_values)
            self._post_tracking_messages(changes_by_order)

        return res

    # -------------------------------------------------------------------------
    # Field Tracking Helper Methods (GALAXY-3941)
    # -------------------------------------------------------------------------

    def _get_tracking_values(self):
        """Capture current values of tracked fields."""
        return {
            line: {f: line[f] for f in self.TRACKED_FIELDS}
            for line in self
        }

    def _format_field_value(self, field, value):
        """Format field value based on field type."""
        if field.type == 'monetary':
            return formatLang(self.env, value=value, currency_obj=self.currency_id)
        return field.convert_to_export(value, self)

    def _detect_field_changes(self, old_values, new_values):
        """Compare old and new values, return changes grouped by order."""
        changes_by_order = defaultdict(list)

        for line in self:
            old = old_values.get(line, {})
            new = new_values.get(line, {})

            line_changes = []
            for field_name in self.TRACKED_FIELDS:
                old_val = old.get(field_name)
                new_val = new.get(field_name)

                if old_val != new_val:
                    field = line._fields[field_name]
                    label = self._TRACKING_FIELD_LABELS.get(field_name) or field.string
                    old_fmt = line._format_field_value(field, old_val)
                    new_fmt = line._format_field_value(field, new_val)
                    line_changes.append((label, old_fmt, new_fmt))

            if line_changes:
                changes_by_order[line.order_id].append((line, line_changes))

        return changes_by_order

    def _build_tracking_message(self, lines_data):
        """
        Build HTML message for field changes per User Story format:
        Line Item [Item Number]:
        [Field Label]: [Old] -> [New]
        """
        line_sections = []
        for line, changes in lines_data:
            change_lines = [f"<b>Line Item {line.item_number}:</b>"]

            for label, old_val, new_val in changes:
                change_lines.append(f"{label}: {old_val} → {new_val}")

            line_sections.append("<br/>".join(change_lines))

        return "<br/><br/>".join(line_sections)

    def _build_lines_added_message(self, lines):
        """Build HTML message for added lines."""
        line_msgs = [
            f"<b>{line.item_number}</b> ({line.product_id.name or 'N/A'})"
            for line in lines
        ]
        return "<b>Order Lines Added:</b><br/>" + "<br/>".join(line_msgs)

    def _build_lines_deleted_message(self):
        """Build HTML message for deleted lines."""
        line_msgs = [
            f"<b>{line.item_number}</b> ({line.product_id.name or 'N/A'})"
            for line in self
        ]
        return "<b>Order Lines Removed:</b><br/>" + "<br/>".join(line_msgs)

    def _post_tracking_messages(self, changes_by_order):
        """Post field change messages to each order's chatter."""
        for order, lines_data in changes_by_order.items():
            if lines_data:
                body = self._build_tracking_message(lines_data)
                order.message_post(body=body)