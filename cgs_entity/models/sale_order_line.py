from datetime import date
from odoo import api, models, fields
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import JURISDICTION_ATTR_NAME, FILING_SPEED_ATTR_NAME, PRODUCT_NAME_RA_INCLUDED


class SaleOrderLine(models.Model):
    _inherit = 'sale.order.line'

    entity_id = fields.Many2one('cgs.entity', string='Entity', related='order_id.entity_id', store=True, copy=False)
    entity_company_id = fields.Many2one(related="entity_id.company_id", store=False)
    entity_account_id = fields.Many2one(related="entity_id.account_id", store=False)

    boat_id = fields.Many2one('cgs.boat', copy=False, prefecth=False)
    dba_id = fields.Many2one('cgs.entity.dba', copy=False, prefecth=False)
    agent_id = fields.Many2one(
        'res.partner',
        string='Filing Agent Name & Address',
        domain="[('cgs_type', '=', 'address'),('company_id', '=', entity_company_id)]",
        tracking=True,
        check_company=True
    )
    state_file_number = fields.Char(tracking=True)
    prior_agent_name = fields.Char(tracking=True, String='Prior Agent Name')
    prior_agent_address = fields.Many2one(
        'res.partner',
        string='Prior Agent Address',
        tracking=True,
        domain="[('parent_id', '=', entity_account_id), ('cgs_type', '=', 'address')]",
        check_company=True
    )
    registration_date = fields.Date(tracking=True)
    effective_date = fields.Date(tracking=True)
    termination_date = fields.Date(tracking=True)

    # boolean field to help query whether the renewal quote was created
    is_renewal_quoted = fields.Boolean(default=False)

    @api.onchange('product_template_id')
    def _onchange_product_template_id(self):
        self._compute_valid_jurisdiction_ids()
        if self.jurisdiction_id not in self.valid_jurisdiction_ids:
            self.jurisdiction_id = False

    def _compute_valid_jurisdiction_ids(self):
        for record in self:
            if record.product_template_id and record.prod_tmpl_jurisdiction_enabled:
                if record.prod_tmpl_entity_enabled:
                    entity_type_name = record.order_id._get_order_entity_type_name()
                    entity_ptavs = self.env["product.template.attribute.value"].search(
                        [('product_attribute_value_id.name', '=', entity_type_name),
                         ('product_tmpl_id', '=', record.product_template_id.id)]).ids
                # only jurisdiction enabled
                else:
                    entity_ptavs = []
                record.valid_jurisdiction_ids = record._get_allowed_attr_val_ids(
                    entity_ptavs,
                    JURISDICTION_ATTR_NAME
                )
            else:
                record.valid_jurisdiction_ids = False

    @api.onchange('jurisdiction_id', 'product_template_id')
    def _onchange_jurisdiction_id(self):
        self._compute_valid_sub_jurisdiction_ids()
        if self.sub_jurisdiction_id not in self.valid_sub_jurisdiction_ids:
            self.sub_jurisdiction_id = False
            self.jurisdiction_type_id = False
        if self.filing_speed_id not in self.valid_filing_speed_ids:
            self.filing_speed_id = False

    def _compute_valid_sub_jurisdiction_ids(self):
        for record in self:
            if record.product_template_id:
                if record.prod_tmpl_sub_jurisdiction_enabled:
                    record.valid_sub_jurisdiction_ids = record._update_sub_jurisdiction()
                else:
                    record.valid_sub_jurisdiction_ids = False
                if record.prod_tmpl_filing_speed_enabled:
                    # we know at this stage that jurisdiction is enabled because
                    # its changing is what's called this function

                    # case: filing speed enabled and entity type enabled
                    if record.prod_tmpl_entity_enabled:
                        entity_type_name = record.order_id._get_order_entity_type_name()
                        entity_prod_tmpl_attr_val = self.env["product.template.attribute.value"].search(
                            [('product_attribute_value_id.name', '=', entity_type_name),
                             ('product_tmpl_id', '=', record.product_template_id.id)])
                        selected_ptavs = record.jurisdiction_id.ids + entity_prod_tmpl_attr_val.ids
                    # case: filing speed enabled but entity type disabled
                    else:
                        # query for potential filing speeds based on template + jurisdiction combination without entity type
                        selected_ptavs = record.jurisdiction_id.ids

                    record.valid_filing_speed_ids = record._get_allowed_attr_val_ids(
                        selected_ptavs,
                        FILING_SPEED_ATTR_NAME
                    )
                else:
                    record.valid_filing_speed_ids = False
            else:
                # compute functions need to asign a value every time
                record.valid_filing_speed_ids = False
                record.valid_sub_jurisdiction_ids = False

    @api.onchange('sub_jurisdiction_id')
    def _onchange_sub_jurisdiction_id(self):
        self._compute_valid_jurisdiction_type_ids()
        if self.jurisdiction_type_id not in self.valid_jurisdiction_type_ids:
            self.jurisdiction_type_id = None

    def _compute_valid_jurisdiction_type_ids(self):
        for record in self:
            if record.product_template_id and record.prod_tmpl_jurisdiction_type_enabled:
                record.valid_jurisdiction_type_ids = record._update_jurisdiction_type()
            else:
                record.valid_jurisdiction_type_ids = False

    @api.onchange('product_template_id', 'jurisdiction_id', 'filing_speed_id', 'sub_jurisdiction_id', 'jurisdiction_type_id')
    def _resolve_product_id(self):
        for record in self:
            if record.product_template_id:
                combination = self._get_combination_if_valid_selections(record)
                if combination != False:
                    # when the product template has no prod templ attr lines, 
                    # odoo autocreates a variant for that template 
                    if record.product_template_id.product_variant_count > 1:
                        variant = record.product_template_id._get_variant_for_combination(combination)
                        if variant and variant.active:
                            record.update({'product_id': variant})
                            record.product_id_change()
                            record._onchange_product_id()
                        else:
                            if record.product_template_id.fulfillment_model == 'cgs.fulfillment.ucc':
                                raise ValidationError(
                                    f"The service you entered does not exist in the jurisdiction. "
                                    f"Please confirm if the service is set up properly.")
                            raise ValidationError(
                                "Product selection invalid %r Jurisdiction: %r Filing Speed: %r" % (
                                    record.product_template_id.name, record.jurisdiction_id.name,
                                    record.filing_speed_id.name))
                    else:
                        # there is only (and always) one variant in this case
                        only_variant_id = self.env['product.product'].search(
                            [
                                (
                                    'product_tmpl_id',
                                    '=',
                                    record.product_template_id.id
                                )
                            ],
                            limit=1
                        ).id

                        record.update({'product_id': only_variant_id})
                        record._onchange_product_id()

    @api.onchange('country_id')
    def _onchange_country_id(self):
        res = {'domain': {'state_id': []}}
        if self.country_id:
            res['domain']['state_id'] = [('country_id', '=', self.country_id.id)]
        return res

    def _get_allowed_attr_val_ids(self, selected_attr_val_ids, attribute_name):
        potential_tmpl_attr_vals = self._get_potential_tmpl_attr_val_ids(attribute_name)
        if potential_tmpl_attr_vals == False:
            return False
        potential_tmpl_attr_vals_ids = potential_tmpl_attr_vals.ids

        all_tmpl_attr_val_ids = selected_attr_val_ids + potential_tmpl_attr_vals_ids

        combination_len = len(selected_attr_val_ids) + 1

        self.env.cr.execute(
            "SELECT array_agg(product_template_attribute_value_id) \
            FROM product_variant_combination \
            WHERE product_product_id \
            IN (SELECT product_product_id \
                FROM product_variant_combination \
                WHERE product_template_attribute_value_id = ANY(%s) \
                GROUP BY product_product_id HAVING COUNT(*) >= %s) \
            AND product_template_attribute_value_id = ANY(%s)",
            [
                all_tmpl_attr_val_ids, combination_len, potential_tmpl_attr_vals_ids
            ]
        )

        rows = self.env.cr.fetchall()
        # https://www.psycopg.org/docs/cursor.html#cursor.fetchall normally returns a list tuples
        # array_agg lets us just grab the first list which will feature a list of ids.
        allowed_attr_val_ids = rows[0][0]

        if allowed_attr_val_ids is not None and len(allowed_attr_val_ids) == 0:
            return False
        return allowed_attr_val_ids

    def _get_potential_tmpl_attr_val_ids(self, attribute_name):
        ptavs = self.env['product.template.attribute.value'].search(
            [
                ('attribute_id.name', '=', attribute_name),
                ('product_tmpl_id', '=', self.product_template_id.id)
            ]
        )
        if len(ptavs.ids) > 0:
            return ptavs
        return False

    # unfortunately, as we add more attributes, we'll have to add each of them here as we go.
    # this is an ETC (easy to change) violation
    def _get_selected_ptavs(self):
        entity_type_name = self.order_id._get_order_entity_type_name()
        if entity_type_name != False:
            attribute_entity_type = self.env["product.template.attribute.value"].search(
                [('product_attribute_value_id.name', '=', entity_type_name),
                 ('product_tmpl_id', '=', self.product_template_id.id)])
            # this needs to be an equals, not += for the first one because we want to 
            # add these together for _get_variant_for_combination
            # we want to return something like product.template.attribute.value(x, y, z)
            selected_ptavs = attribute_entity_type

        if self.jurisdiction_id:
            selected_ptavs += self.jurisdiction_id

        if self.filing_speed_id:
            selected_ptavs += self.filing_speed_id

        if self.sub_jurisdiction_id:
            selected_ptavs += self.sub_jurisdiction_id

        if self.jurisdiction_type_id:
            selected_ptavs += self.jurisdiction_type_id

        return selected_ptavs

    def _get_selected_attr_ids(self, selected_ptavs):
        return [ptav['attribute_id']['id'] for ptav in selected_ptavs]

    def _all_enabled_ptavs_selected(self, selected_attr_ids, enabled_attr_ids):
        return all(attr_id in selected_attr_ids for attr_id in enabled_attr_ids)

    # get enabled attribute ids in a list from product tempalte

    # get selected attribute ids (not attribute values)

    # check that selected attribute values are all in enabled attribute values

    # return combination if all are selected
    def _get_combination_if_valid_selections(self, record):
        enabled_attr_ids = record.product_template_id._get_enabled_attr_val_ids()
        selected_ptavs = record._get_selected_ptavs()
        selected_attr_ids = record._get_selected_attr_ids(selected_ptavs)

        if record._all_enabled_ptavs_selected(selected_attr_ids, enabled_attr_ids):
            # everything that should be selected for this line has been, its time
            # to return the selected ptavs that we constructed in selected ptavs
            return selected_ptavs
        return False

    def _set_subscription_dates_from_unit(self, unit):

        # If the order is defined jurisdiction default the start date must be calculated for each subscription line item
        if self.order_id.subscription_start_type == 'jurisdiction_default':
            jurisdiction = self.jurisdiction_id.name.lower()
            date_order = self.order_id.date_order
            year = date_order.year
            if jurisdiction == 'delaware' and self._is_calendar_subscription():
                self._set_delaware_dates(unit, date_order)

            # Currently, other cases use the unit's filing date if known otherwise subscriptions dates added after filed
            else:
                registration_date = unit.registration_date
                if unit and registration_date:
                    if self._is_start_from_filing():
                        year = registration_date.year
                    self._set_subscription_dates(year, registration_date.month, registration_date.day)

    def _set_delaware_dates(self, unit, date_order):

        year = date_order.year

        de_renewal_open = self.env['sale.order']._is_renewal_open(self, date_order)

        if de_renewal_open:
            # orders created during renewal period will have subscription term in following cal year
            year += 1

        if self._is_start_from_filing():
            if unit.registration_date:
                # update to subscription dates must be invoked later during fulfillment when filing date in known
                self._set_subscription_dates(unit.registration_date.year, unit.registration_date.month,
                                             unit.registration_date.day)
                # override end date handling to align to calendar year for DE renewal handling
                end_date = date(year, 12, 31)
                self.subscription_end_date = end_date
        else:
            self._set_subscription_dates(year, 1, 1)

    def _set_subscription_dates(self, year, month, day):
        start_date = date(year, month, day)
        self.subscription_start_date = start_date

        if self.order_id.subscription_end_type == 'anniversary':
            self.subscription_end_date = fields.Date.add(start_date, years=1, days=-1)
        else:
            self.subscription_end_date = self.order_id.subscription_end_date

    def _is_start_from_filing(self):
        # If a new unit is being registered, and a subscription is sold in the same order the subscription dates
        # should start from when the unit was registered, because it did not exist before then
        for line in self.order_id.order_line:
            if line.jurisdiction_id and line.jurisdiction_id.name == self.jurisdiction_id.name:
                product = line.product_template_id
                if product.is_formation() or product.is_qualification():
                    return True
        return False

    def _is_auto_ar(self):
        return self.company_id._is_wwi() and self.jurisdiction_id.name == 'Delaware' and self.product_template_id._is_ar_subscription_with_filing()

    def _is_calendar_subscription(self):
        '''

        :return:
        '''
        is_wwi = self.company_id._is_wwi()
        return is_wwi

    def _is_governance_required(self):
        '''
        Governance collection is required for corp  and nonprofit entity types for DE AR filings
        :return:
        '''
        is_required = self.jurisdiction_id.name == 'Delaware' and self.entity_id.entity_type in ['Corp',
                                                                                                 'Nonprofit'] and \
                      self.product_template_id._is_ar()
        if is_required:
            for unit in self.entity_id.unit_ids:
                if unit.jurisdiction_id.name == self.jurisdiction_id.name:
                    is_required = unit._is_active()

        return is_required
