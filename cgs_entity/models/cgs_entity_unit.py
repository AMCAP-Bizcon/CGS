import json
import logging
from datetime import date, datetime

from odoo import api, models, fields, registry
from odoo.addons.cgs.const import CRITERIA_CONTACT, PRODUCT_NAME_RA, ENTITY_UNIT_STATUSES
from odoo.addons.cgs_partner_integration.const import COMPANY, ANCILLARY_JURISDICTION_DATA, COUNTY, FILING_TYPE
from odoo.exceptions import ValidationError
import requests
import boto3
_logger = logging.getLogger(__name__)


class EntityUnit(models.Model):
    _name = 'cgs.entity.unit'
    _description = 'Entity Unit'
    _inherit = ['mail.activity.mixin', 'mail.thread']
    _check_company_auto = True

    _sql_constraints = [('unique_jurisdiction_entity', 'unique(entity_id, jurisdiction_id)',
                         'Please ensure only one unit is defined per jurisdiction for this entity.')]

    @api.constrains('state_file_number', 'account_id', 'jurisdiction_id', 'status')
    def _contrains_file_number(self):
        for unit in self:
            if unit.state_file_number:
                count = self.search_count(
                    [('jurisdiction_id', '=', unit.jurisdiction_id.id), ('id', '!=', unit.id), ('status', '=', 'active'),
                     ('account_id', '=', unit.account_id.id), ('state_file_number', '=', unit.state_file_number)])
                if count > 0:
                    raise ValidationError(
                        f'A unit with file number {unit.state_file_number} in {unit.jurisdiction_name} '
                        f'already exists for account {unit.account_id.name}')

    @api.constrains('status', 'entity_id', 'jurisdiction_id')
    def _contrains_jurisdiction(self):
        for unit in self:
            count = self.search_count(
                [('jurisdiction_id', '=', unit.jurisdiction_id.id), ('id', '!=', unit.id), ('status', '=', 'active'),
                 ('entity_id', '=', unit.entity_id.id)])
            if count > 0:
                raise ValidationError(
                    f'A unit in {unit.jurisdiction_name} already exists for account {unit.account_id.name}')

    name = fields.Char(compute='_compute_name')

    entity_id = fields.Many2one('cgs.entity', string='Entity', required=True, ondelete='cascade')
    entity_type = fields.Selection(related='entity_id.entity_type', store=True)

    company_id = fields.Many2one(related='entity_id.company_id', string='Company', store=True, readonly=False)

    account_id = fields.Many2one(related="entity_id.account_id", store=True)

    forced_name = fields.Char(tracking=True)

    status = fields.Selection(default='active', required=True, selection=ENTITY_UNIT_STATUSES, tracking=True)

    jurisdiction_id = fields.Many2one('res.country.state', string='Jurisdiction', required=True, tracking=True)
    jurisdiction_name = fields.Char(related='jurisdiction_id.name', string='Jurisdiction')
    country_id = fields.Many2one(related="jurisdiction_id.country_id", store=True)

    ra_id = fields.Many2one('res.partner', string='Filing RA Name & Address', domain="[('cgs_type', '=', 'address'),('company_id', '=', company_id)]", tracking=True, check_company=True)
    sos_ra_id = fields.Many2one('res.partner', string='SOS RA Name & Address', domain="[('cgs_type', '=', 'address'),('company_id', '=', company_id)]", tracking=True, check_company=True)
    # XXX: Keep track of which was the last order handling the RA information.
    last_ra_sale_order = fields.Many2one("sale.order")

    state_file_number = fields.Char(tracking=True)

    registration_date = fields.Date(tracking=True)
    effective_date = fields.Date(tracking=True)
    termination_date = fields.Date(tracking=True)
    next_filing_date = fields.Date(tracking=True)

    filing_type = fields.Selection(required=True, selection=[
        ('domestic', 'Domestic'),
        ('foreign', 'Foreign'),
        ('special_agent', 'Special Agent'),
        ('unknown', 'Unknown')
    ], tracking=True)

    notes = fields.Char(tracking=True)

    legacy_id = fields.Char(tracking=True, string='Legacy ID')

    ar = fields.Char(string='AR', compute='_compute_subscriptions', store=True)
    ra = fields.Char(string='RA', compute='_compute_subscriptions', store=True)

    dba_ids = fields.One2many('cgs.entity.dba', 'entity_id')

    county = fields.Char(tracking=True)

    prior_registered_agent_name = fields.Char(tracking=True, String='Prior Registered Agent Name')

    prior_registered_agent_address = fields.Many2one('res.partner', string='Prior Registered Agent Address', tracking=True,
                                      domain="[('parent_id', '=', account_id), ('cgs_type', '=', 'address')]")

    cid = fields.Char(tracking=True, string='CID')

    pin = fields.Char(tracking=True, string='PIN')

    principal_address = fields.Many2one('res.partner', string='Principal Address', tracking=True,
                                        domain="[('parent_id', '=', account_id), ('cgs_type', '=', 'address')]")
    mailing_address = fields.Many2one('res.partner', string='Mailing Address', tracking=True,
                                      domain="[('parent_id', '=', account_id), ('cgs_type', '=', 'address')]")

    ar_applicable = fields.Selection(string="AR Applicable",selection=[
        ('yes', 'Yes'),
        ('no', 'No'),
        ('unknown', 'Unknown')
    ], tracking=True)
    next_filing_date_updated_on = fields.Date(tracking=True)
    fetch_new_filing_date = fields.Boolean(default=False)
    agent_service_ids = fields.Many2many(
        'sale.order.line',
        compute='_compute_agent_services',
        readonly=False,
        store=False
    )

    @api.depends('entity_id')
    def _compute_agent_services(self):
        for record in self:
            record.agent_service_ids = self.env['sale.order.line'].search([
                ('is_active_subscription', '=', True),
                ('agent_id', '!=', False),
                ('fulfillment_workflow_id.entity_unit_id', '=', record.id)
            ])

    @api.onchange('next_filing_date')
    def _onchange_next_filing_date(self):
        for record in self:
            record.next_filing_date_updated_on = date.today()
            if record.next_filing_date:
                record.ar_applicable = 'yes'
            else:
                record.ar_applicable = ''

    def _is_domestic(self):
        return self.filing_type == 'domestic'

    def _is_ra_active(self):
        return self.ra == 'Y'

    def __recompute_units_subscription_status(self, cr, units):
        for unit in units:
            unit._compute_subscriptions()
            cr.commit()

    def __recompute_incorrect_unit_subscription_status(self, product_type, current_status, cr, batch_size):
        if batch_size < 1:
            return batch_size
        if product_type == 'ra':
            product_name = '%registered agent%'
        elif product_type == 'ar':
            product_name = '%annual report%'
        else:
            return batch_size
        active_units_query = """
        SELECT DISTINCT f_w.entity_unit_id FROM cgs_fulfillment_workflow as f_w
              JOIN sale_order_line as s_o_l on f_w.order_line_id = s_o_l.id
              JOIN sale_order as s_o on s_o_l.order_id = s_o.id
              JOIN product_product as pdt on pdt.id = s_o_l.product_id
              JOIN product_template as p_t on p_t.id = pdt.product_tmpl_id
                  WHERE s_o.state in ('sale', 'done') AND p_t.subscription_type != 'none'
                      AND s_o_l.subscription_end_date > CURRENT_DATE AND p_t.fulfillment_model != 'cgs.fulfillment.ucc'
                      AND LOWER(p_t.name) LIKE '%(product_name)s' AND s_o_l.product_uom_qty > 0
                      GROUP BY f_w.entity_unit_id HAVING count(f_w.entity_unit_id) > 0
                      """ % {'product_name': product_name}
        params = {
            'type': product_type,
            'current_status': current_status,
            'active_units_query': active_units_query,
            'batch_size': batch_size,
            'condition': 'NOT IN' if current_status == 'Y' else 'IN'
        }
        query = """
        SELECT unit.id FROM cgs_entity_unit as unit
            WHERE unit.status = 'active' AND unit.%(type)s = '%(current_status)s' 
            AND id %(condition)s (%(active_units_query)s)
            LIMIT %(batch_size)s""" % params

        cr.execute(query)
        unit_ids = cr.fetchall()
        unit_ids_list = [unit[0] for unit in unit_ids]
        units = self.browse(unit_ids_list)
        self.__recompute_units_subscription_status(cr, units)
        _logger.info("Recomputed %(product)s subscription status for %(count)s active units which were marked as "
                     "%(current_status)s"
                     % {'product': product_type, 'count': len(units), 'current_status': current_status})
        return batch_size - len(units)

    def __recompute_inactive_units_with_incorrect_subscription_status_true(self, cr, batch_size):
        if batch_size < 1:
            return []
        inactive_units = self.search([('status', '!=', 'active'),
                                      '|', ('ar', '=', 'Y'),
                                      ('ra', '=', 'Y')], limit=batch_size)
        for unit in inactive_units:
            unit.update({'ar': 'N', 'ra': 'N'})
            cr.commit()

        _logger.info("Corrected subscription statuses for %d inactive units which were marked as Y"
                     % len(inactive_units))

    @api.model
    def _update_subscription_status(self, batch_size=10000):
        # This function is intended to get called from a scheduled process to update subscription status based on
        # dates, since the subscription can expire without a field modification we can not update this with a
        # dependency on related fields
        cr = registry(self._cr.dbname).cursor()
        try:
            batch_size = self.__recompute_incorrect_unit_subscription_status(product_type="ra", current_status="N",
                                                                             cr=cr, batch_size=batch_size)
            batch_size = self.__recompute_incorrect_unit_subscription_status(product_type="ar", current_status="N",
                                                                             cr=cr, batch_size=batch_size)
            self.__recompute_inactive_units_with_incorrect_subscription_status_true(cr=cr, batch_size=batch_size)
        except Exception as e:
            cr.rollback()
            _logger.info(f'exception updating subscription statuses - {e}')
        finally:
            cr.close()

    def _get_subscriptions(self, include_quote=False, ra_only=False,  order_by=None, min_sub_end_date=None, include_cancelled_lines=True):
        domain = [('entity_id', '=', self.entity_id.id),
                  ('order_id', 'in', self.entity_id.order_ids.ids),
                  ('jurisdiction_id.name', '=', self.jurisdiction_id.name),
                  ('product_template_id.subscription_type', '!=', 'none')]

        if include_quote:
            domain += [('order_id.state', 'in', ['draft', 'sent', 'sale', 'done'])]
        else:
            domain += [('order_id.state', 'in', ['sale', 'done'])]

        if ra_only:
            domain += [('product_template_id', '=', self.env.ref(PRODUCT_NAME_RA).id)]

        if min_sub_end_date:
            # Ignoring cancelled lines as well.
            domain += [('product_uom_qty', '>', 0), ('subscription_end_date', '>', min_sub_end_date)]

        if not include_cancelled_lines:
            domain += [('product_uom_qty', '>', 0)]

        subscriptions = self.env['sale.order.line'].search(domain, order=order_by)

        return subscriptions

    def _compute_subscriptions(self):
        for unit in self:
            today = date.today()
            subscriptions = unit._get_subscriptions(min_sub_end_date=today)
            if not unit.ar:
                unit.ar = 'N'
            if not unit.ra:
                unit.ra = 'N'
            for subscription in subscriptions:
                if subscription.product_template_id._is_ar():
                    unit.ar = 'Y'
                elif subscription.product_template_id._is_ra():
                    unit.ra = 'Y'

    @api.onchange('filing_type')
    def _onchange_filing_type(self):
        if self.filing_type == 'domestic':
            return {'warning': {'title': 'Warning',
                                'message': 'Please note, defining a domestic unit will update the entity\'s domestic '
                                           'jurisdiction field if there is only one domestic unit defined.  If there '
                                           'are multiple domestic units defined, please ensure the correct one is '
                                           'selected as the domestic jurisdiction.'}}

    @api.onchange('country_id')
    def _onchange_country_id(self):
        """Updates the domain for 'jurisdiction_id' based on the country associated
        with the entity's domestic jurisdiction or the account's country.
        If no country is found, it returns all jurisdictions.

        """
        country = self.entity_id.domestic_jurisdiction_id.country_id \
            if self.entity_id and self.entity_id.domestic_jurisdiction_id else self.account_id.country_id
        return {'domain': {'jurisdiction_id': [('country_id', '=', country.id)] if country else []}}

    @api.depends('entity_id', 'jurisdiction_id')
    def _compute_name(self):
        for unit in self:
            unit.name = unit.entity_id.display_name + ' : ' + unit.jurisdiction_id.display_name

    def write(self, vals):
        if "state_file_number" in vals:
            for record in self:
                record.log_state_file_number_change(vals["state_file_number"])
        if 'registration_date' in vals:
            # Find units that don't currently have a registration date but are receiving one
            units_without_reg_date = self.filtered(lambda u: not u.registration_date)
            result = super(EntityUnit, self).write(vals)
            # Update subscription dates only for units that just received their first registration date
            if units_without_reg_date:
                units_without_reg_date._update_subscription_dates()
        else:
            result = super(EntityUnit, self).write(vals)
        return result

    def log_state_file_number_change(self, new_value):
        self.ensure_one()
        message = self._get_state_file_number_message(new_value)
        self._log_state_file_number_change(**message)

    def _get_state_file_number_message(self, new_value):
        self.ensure_one()
        message = f"""<p>Unit: {self.display_name} State File Number changed</p>
            <ul class="o_Message_trackingValues">
                <li>
                    <div role="group" class="o_Message_trackingValue">
                        <div class="o_Message_trackingValueFieldName o_Message_trackingValueItem">State File Number:</div>
                        <div class="o_Message_trackingValueOldValue o_Message_trackingValueItem">{self.state_file_number or '<i>empty</i>'}</div>
                        <div title="Changed" role="img" class="o_Message_trackingValueSeparator o_Message_trackingValueItem fa fa-long-arrow-right"></div>
                        <div class="o_Message_trackingValueNewValue o_Message_trackingValueItem">{new_value or '<i>empty</i>'}</div>
                    </div>
                </li>
            </ul>"""
        return {
            "body": message
        }

    def _log_state_file_number_change(self, **kwargs):
        self.ensure_one()
        self.entity_id.message_post(**kwargs)

    def _update_subscription_dates(self):
        for unit in self:
            subscriptions = self.env['sale.order.line'].sudo().search([('entity_id', '=', unit.entity_id.id),
                                                                       ('jurisdiction_id.name', '=',
                                                                        unit.jurisdiction_id.name),
                                                                       ('subscription_start_date', '=', False),
                                                                       ('order_id.state', 'in', ['sale', 'done']),
                                                                       ('product_template_id.subscription_type', '=',
                                                                        'periodic')])
            for line in subscriptions:
                # Since unit was not previously active/registered, subscriptions will start from reg date
                line._set_subscription_dates_from_unit(unit)

    def _is_pending(self):
        return self.status == 'pending'

    def _set_active(self):
        self.update({'status': 'active'})

    def _is_active(self):
        if self.status == 'active':
            return True
        return False

    def update_entity_unit(self, data):
        agent_data = data['entity']['agent']
        country = self.env['res.country'].search([('code', '=', agent_data['country'] if 'country' in agent_data else "")], limit=1)
        state = self.env['res.country.state'].search(
            [('code', '=', agent_data['state'] if 'state' in agent_data else ""), ('country_id', '=', country.id)])
        is_company = False
        if agent_data['type'] == COMPANY:
            is_company = True
            name = agent_data['companyName']
        else:
            name = agent_data['firstName']
            if 'middleName' in agent_data and agent_data['middleName'] != '':
                name += ' ' + agent_data['middleName']
            if 'lastName' in agent_data and agent_data['lastName'] != '':
                name += ' ' + agent_data['lastName']
        category_name = agent_data['contactType'][0] + agent_data['contactType'][1:].lower()
        find_category = self.env['res.partner.category'].search([('name', '=', category_name)], limit=1)
        if not find_category:
            category = self.env['res.partner.category'].create({
                'name': category_name
            })
        else:
            category = find_category
        county = ""
        if ANCILLARY_JURISDICTION_DATA in data:
            for jurisdiction_data in data['ancillaryJurisdictionData']:
                if COUNTY in jurisdiction_data['data'][0]:
                    county = jurisdiction_data['data'][0][COUNTY]
        agent_no = agent_data.get('agentNumber', '')
        values = {
            'is_company': is_company,
            'email': agent_data['emailAddress'] if 'emailAddress' in agent_data else "",
            'name': name,
            'zip': agent_data['zip'] if 'zip' in agent_data else "",
            'city': agent_data['city'] if 'city' in agent_data else "",
            'street': agent_data['address1'] if 'address1' in agent_data else "",
            'street2': agent_data['address2'] if 'address2' in agent_data else "",
            'state_id': state.id,
            'county': agent_data.get("county", ""),
            'agent_number': agent_no,
            'country_id': country.id,
            'phone': agent_data['phoneNumber'] if 'phoneNumber' in agent_data else "" ,
            'first_name': agent_data['firstName'] if 'firstName' in agent_data else "",
            'last_name': agent_data['lastName'] if 'lastName' in agent_data else "",
            'function': agent_data['title'] if 'title' in agent_data else "",
            'category_id': category
        }
        self.ra_id.update(values)
        self.write({
            'filing_type': FILING_TYPE[data['entity']['filingType']],
            'county': county,
        })
