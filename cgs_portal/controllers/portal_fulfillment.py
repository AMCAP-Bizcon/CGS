from datetime import datetime, timedelta
import re

from odoo import http, fields, _
from odoo.addons.sale.controllers import portal
from odoo.exceptions import AccessError, MissingError
from odoo.http import request
from odoo.osv.expression import OR, AND
from odoo.addons.cgs.const import VALIDATION_REGEX_PHONE, VALIDATION_REGEX_ZIP


def remove_prefix(input_string, prefix):
    if prefix and input_string.startswith(prefix):
        return input_string[len(prefix):]
    return input_string


class CustomerPortal(portal.CustomerPortal):
    # These are for update pages
    MANDATORY_FULFILLMENT_ENTITY_FIELDS = ["name", "action"]
    OPTIONAL_FULFILLMENT_ENTITY_FIELDS = ["tax_contact_name", "primary_contact_name", "mailing_address_name",
                                          "tax_contact_email", "primary_contact_email", "mailing_address_email",
                                          "business_activity", "business_purpose_specific", "fiscal_month_day",
                                          "domestic_jurisdiction_id", "entity_type", "veteran_owned", "effective_date",
                                          "naics_code", "tax_contact_phone", "tax_contact_street",
                                          "tax_contact_street2", "tax_contact_city",
                                          "tax_contact_state_id", "tax_contact_zipcode",
                                          "primary_contact_phone", "primary_contact_street",
                                          "primary_contact_street2", "primary_contact_city",
                                          "primary_contact_state_id", "primary_contact_zipcode",
                                          "mailing_address_phone", "mailing_address_street",
                                          "mailing_address_street2", "mailing_address_city",
                                          "mailing_address_state_id", "mailing_address_zipcode"]
    MANDATORY_FULFILLMENT_APPOINTEE_FIELDS = ["management_structure", "action"]
    OPTIONAL_FULFILLMENT_APPOINTEE_FIELDS = ["llc_members"]
    MANDATORY_FULFILLMENT_APPOINTEE_CONTACT_FIELDS = ["action", "appointment_type"]
    OPTIONAL_FULFILLMENT_APPOINTEE_CONTACT_FIELDS = ["title", "primary_contact_name", "primary_contact_phone",
                                                     "primary_contact_street", "primary_contact_street2",
                                                     "primary_contact_city", "primary_contact_state_id",
                                                     "primary_contact_zipcode"]
    MANDATORY_FULFILLMENT_RA_FIELDS = ["name", "email", "action", "order_id", "action"]
    OPTIONAL_FULFILLMENT_RA_FIELDS = ["phone", "street", "street2", "city", "state_id", "zipcode"]
    MANDATORY_FULFILLMENT_CUSTOMER_DETAIL_FIELDS = ["primary_contact_name", "primary_contact_email",
                                                    "mailing_address_name", "mailing_address_email",
                                                    "action"]
    OPTIONAL_FULFILLMENT_CUSTOMER_DETAIL_FIELDS = ["primary_contact_phone", "primary_contact_street",
                                                   "primary_contact_street2", "primary_contact_city",
                                                   "primary_contact_state_id", "primary_contact_zipcode",
                                                   "mailing_address_phone", "mailing_address_street",
                                                   "mailing_address_street2", "mailing_address_city",
                                                   "mailing_address_state_id", "mailing_address_zipcode"]
    MANDATORY_FULFILLMENT_EIN_FIELDS = ["management_structure", "action"]
    OPTIONAL_FULFILLMENT_EIN_FIELDS = ["business_activity", "llc_members", "highest_employee_count_next_twelve_months",
                                       "responsible_party"]

    _items_per_page = 50

    # ------------------------------------------------------------
    # Fulfillment Customer Detail
    # ------------------------------------------------------------
    @http.route(['/my/partner/fulfillments/customer_detail/<int:order_id>'], type='http', methods=['POST', 'GET'],
                auth="user", website=True)
    def portal_fulfillment_customer_detail_page(self, order_id, report_type=None, access_token=None, message=False,
                                                download=False, **post):
        values = self._prepare_portal_layout_values()
        values.update({
            'error': {},
            'error_message': [],
        })
        partner_sale_order = self._partner_portal_check_access('sale.order', order_id, access_token=access_token)

        if post and request.httprequest.method == 'POST':
            if post.get('action', False) == 'cancel':
                return request.redirect(f'/my/partner/orders/{order_id}')
            error, error_message = self.form_validate(post, self.MANDATORY_FULFILLMENT_CUSTOMER_DETAIL_FIELDS,
                                                      self.OPTIONAL_FULFILLMENT_CUSTOMER_DETAIL_FIELDS)
            values.update({'error': error, 'error_message': error_message})
            values.update(post)
            if not error:
                primary_contact_values = {remove_prefix(key, 'primary_contact_'): post[key] for key in
                                          self.MANDATORY_FULFILLMENT_CUSTOMER_DETAIL_FIELDS if
                                          key.startswith('primary_contact_')}
                primary_contact_values.update({remove_prefix(key, 'primary_contact_'): post[key] for key in
                                               self.OPTIONAL_FULFILLMENT_CUSTOMER_DETAIL_FIELDS if
                                               key.startswith('primary_contact_') and key not in [
                                                   'primary_contact_zipcode']})
                primary_contact_values.update(
                    {'zip': post['primary_contact_zipcode'] if post['primary_contact_zipcode'] else False})
                mailing_address_values = {remove_prefix(key, 'mailing_address_'): post[key] for key in
                                          self.MANDATORY_FULFILLMENT_CUSTOMER_DETAIL_FIELDS if
                                          key.startswith('mailing_address_')}
                mailing_address_values.update({remove_prefix(key, 'mailing_address_'): post[key] for key in
                                               self.OPTIONAL_FULFILLMENT_CUSTOMER_DETAIL_FIELDS if
                                               key.startswith('mailing_address_') and key not in [
                                                   'mailing_address_zipcode']})
                mailing_address_values.update(
                    {'zip': post['mailing_address_zipcode'] if post['mailing_address_zipcode'] else False})

                if primary_contact_values['state_id']:
                    try:
                        primary_contact_values['state_id'] = int(primary_contact_values['state_id'])
                    except:
                        primary_contact_values['state_id'] = False
                else:
                    primary_contact_values['state_id'] = False
                if mailing_address_values['state_id']:
                    try:
                        mailing_address_values['state_id'] = int(mailing_address_values['state_id'])
                    except:
                        mailing_address_values['state_id'] = False
                else:
                    mailing_address_values['state_id'] = False

                primary_contact = partner_sale_order.ordered_for_id.child_ids.filtered(
                    lambda c: 'Primary' in [cn.name for cn in c.category_id])[:1]
                primary_contact.sudo().write(primary_contact_values)
                partner_sale_order.partner_shipping_id.sudo().write(mailing_address_values)
                request.session['message'] = 'Customer Detail updated successfully.'
                return request.redirect(f'/my/partner/orders/{order_id}')
        # To avoid needing a country selection on the form, filter by country following domain used in cgs_entity model
        states = request.env['res.country.state'].sudo().search([('country_id.name', '=', 'United States')])
        values.update({
            'message': message,
            'token': access_token,
            'bootstrap_formatting': True,
            'report_type': 'html',
            'partner_sale_order': partner_sale_order,
            'states': states,
        })
        response = request.render('cgs_portal.portal_my_fulfillment_customer_detail', values)
        response.headers['X-Frame-Options'] = 'DENY'
        return response

    # ------------------------------------------------------------
    # Fulfillment Customer Entity
    # ------------------------------------------------------------
    @http.route(['/my/partner/fulfillments/entity/<int:order_id>'], type='http', methods=['POST', 'GET'],
                auth="user", website=True)
    def portal_fulfillment_entity_page(self, order_id, report_type=None, access_token=None, message=False,
                                       download=False, **post):
        values = self._prepare_portal_layout_values()
        values.update({
            'error': {},
            'error_message': [],
        })
        partner_sale_order = self._partner_portal_check_access('sale.order', order_id, access_token=access_token)
        if post and request.httprequest.method == 'POST':
            if post.get('action', False) == 'cancel':
                return request.redirect(f'/my/partner/orders/{order_id}')
            error, error_message = self.form_validate(post, self.MANDATORY_FULFILLMENT_ENTITY_FIELDS,
                                                      self.OPTIONAL_FULFILLMENT_ENTITY_FIELDS)
            values.update({'error': error, 'error_message': error_message})
            values.update(post)
            if not error:
                # extract entity values from post
                entity_values = {key: post[key] for key in self.MANDATORY_FULFILLMENT_ENTITY_FIELDS if
                                 key not in ['action']
                                 and not key.startswith('tax_contact_')
                                 and not key.startswith('primary_contact_')
                                 and not key.startswith('mailing_address_')}
                entity_values.update({key: post[key] for key in self.OPTIONAL_FULFILLMENT_ENTITY_FIELDS if
                                      key in post and key not in ['veteran_owned', 'effective_date', 'naics_code']
                                      and not key.startswith('tax_contact_')
                                      and not key.startswith('primary_contact_')
                                      and not key.startswith('mailing_address_')})
                if entity_values['domestic_jurisdiction_id']:
                    try:
                        entity_values['domestic_jurisdiction_id'] = int(values['domestic_jurisdiction_id'])
                    except:
                        entity_values['domestic_jurisdiction_id'] = False
                else:
                    entity_values['domestic_jurisdiction_id'] = False
                filing_info_values = {key: post[key] for key in ['naics_code'] if key in post}
                try:
                    filing_info_values['veteran_owned'] = bool(post['veteran_owned'])
                except:
                    # checkbox does not post a value if not check, so default to False
                    filing_info_values['veteran_owned'] = False

                # TODO: make contact editing a reusable widget if it will be used more in the future
                # Extract contact values from post
                tax_contact_values = {remove_prefix(key, 'tax_contact_'): post[key] for key in
                                            self.MANDATORY_FULFILLMENT_ENTITY_FIELDS if
                                            key.startswith('tax_contact_')}
                tax_contact_values.update({remove_prefix(key, 'tax_contact_'): post[key] for key in
                                                 self.OPTIONAL_FULFILLMENT_ENTITY_FIELDS if
                                                 key.startswith('tax_contact_') and key not in ['tax_contact_zipcode']})
                tax_contact_values.update(
                    {'zip': post['tax_contact_zipcode'] if post['tax_contact_zipcode'] else False})
                principal_contact_values = {remove_prefix(key, 'primary_contact_'): post[key] for key in
                                            self.MANDATORY_FULFILLMENT_ENTITY_FIELDS if
                                            key.startswith('primary_contact_')}
                principal_contact_values.update({remove_prefix(key, 'primary_contact_'): post[key] for key in
                                                 self.OPTIONAL_FULFILLMENT_ENTITY_FIELDS if
                                                 key.startswith('primary_contact_') and key not in [
                                                     'primary_contact_zipcode', 'primary_contact_name',
                                                     'primary_contact_email']})
                principal_contact_values.update(
                    {'zip': post['primary_contact_zipcode'] if post['primary_contact_zipcode'] else False})
                mailing_address_values = {remove_prefix(key, 'mailing_address_'): post[key] for key in
                                          self.MANDATORY_FULFILLMENT_ENTITY_FIELDS if
                                          key.startswith('mailing_address_')}
                mailing_address_values.update({remove_prefix(key, 'mailing_address_'): post[key] for key in
                                               self.OPTIONAL_FULFILLMENT_ENTITY_FIELDS if
                                               key.startswith('mailing_address_') and key not in [
                                                   'mailing_address_zipcode', 'mailing_address_name',
                                                   'mailing_address_email']})
                mailing_address_values.update(
                    {'zip': post['mailing_address_zipcode'] if post['mailing_address_zipcode'] else False})

                if tax_contact_values['state_id']:
                    try:
                        tax_contact_values['state_id'] = int(tax_contact_values['state_id'])
                    except:
                        tax_contact_values['state_id'] = False
                else:
                    tax_contact_values['state_id'] = False
                if principal_contact_values['state_id']:
                    try:
                        principal_contact_values['state_id'] = int(principal_contact_values['state_id'])
                    except:
                        principal_contact_values['state_id'] = False
                else:
                    principal_contact_values['state_id'] = False
                if mailing_address_values['state_id']:
                    try:
                        mailing_address_values['state_id'] = int(mailing_address_values['state_id'])
                    except:
                        mailing_address_values['state_id'] = False
                else:
                    mailing_address_values['state_id'] = False

                # update entity and filing info
                partner_sale_order.entity_id.sudo().write(entity_values)
                partner_sale_order.filing_info_id.sudo().write(filing_info_values)

                # update contact addresses
                if not partner_sale_order.entity_id.tax_contact_id:
                    # new tax contact
                    new_partner_id = request.env['res.partner'].sudo().create(tax_contact_values)
                    partner_sale_order.entity_id.sudo().write({'tax_contact_id': new_partner_id.id})
                else:
                    partner_sale_order.entity_id.tax_contact_id.sudo().write(tax_contact_values)
                if not partner_sale_order.entity_id.principal_address:
                    # new principal contact
                    # name is a required field - in backend, it's set to what is typed before launching the address edit
                    principal_contact_values['name'] = partner_sale_order.entity_id.name
                    new_partner_id = request.env['res.partner'].sudo().create(principal_contact_values)
                    partner_sale_order.entity_id.sudo().write({'principal_address': new_partner_id.id})
                else:
                    partner_sale_order.entity_id.principal_address.sudo().write(principal_contact_values)

                if not partner_sale_order.entity_id.mailing_address:
                    # new mailing contact
                    mailing_address_values['name'] = partner_sale_order.entity_id.name
                    new_partner_id = request.env['res.partner'].sudo().create(mailing_address_values)
                    partner_sale_order.entity_id.sudo().write({'mailing_address': new_partner_id.id})
                else:
                    partner_sale_order.entity_id.mailing_address.sudo().write(mailing_address_values)

                request.session['message'] = 'Entity updated successfully.'
                return request.redirect(f'/my/partner/orders/{order_id}')

        # To avoid needing a country selection on the form, filter by country following domain used in cgs_entity model
        states = request.env['res.country.state'].sudo().search([('country_id.name', '=', 'United States')])
        # if entity type is editable, get selection values from entity._get_type_values()

        domestic_jurisdiction_unit = None
        for unit in partner_sale_order.entity_id.unit_ids:
            if unit.jurisdiction_id == partner_sale_order.entity_id.domestic_jurisdiction_id:
                domestic_jurisdiction_unit = unit
                break

        values.update({
            'message': message,
            'token': access_token,
            'bootstrap_formatting': True,
            'report_type': 'html',
            'partner_sale_order': partner_sale_order,
            'domestic_jurisdiction_unit': domestic_jurisdiction_unit,
            'states': states,
        })
        response = request.render('cgs_portal.portal_my_fulfillment_entity', values)
        response.headers['X-Frame-Options'] = 'DENY'
        return response

    # ------------------------------------------------------------
    # Fulfillment Appointee Details
    # ------------------------------------------------------------
    @http.route(['/my/partner/fulfillments/appointee/<int:order_id>'], type='http', methods=['POST', 'GET'],
                auth="user", website=True)
    def portal_fulfillment_appointee_page(self, order_id, report_type=None, access_token=None, message=False,
                                          download=False, **post):
        values = self._prepare_portal_layout_values()
        values.update({
            'error': {},
            'error_message': [],
        })
        partner_sale_order = self._partner_portal_check_access('sale.order', order_id, access_token=access_token)
        if post and request.httprequest.method == 'POST':
            if post.get('action', False) == 'cancel':
                return request.redirect(f'/my/partner/orders/{order_id}')
            error, error_message = self.form_validate(post, self.MANDATORY_FULFILLMENT_APPOINTEE_FIELDS,
                                                      self.OPTIONAL_FULFILLMENT_APPOINTEE_FIELDS)
            values.update({'error': error, 'error_message': error_message})
            values.update(post)
            if not error:
                filing_info_values = {}
                values = {key: post[key] for key in self.MANDATORY_FULFILLMENT_APPOINTEE_FIELDS if
                          key not in ['order_id', 'action']}
                values.update({key: post[key] for key in self.OPTIONAL_FULFILLMENT_APPOINTEE_FIELDS if key in post})
                filing_info_values.update({key: values.pop(key) for key in ['llc_members'] if key in values})
                partner_sale_order.entity_id.sudo().write(values)
                partner_sale_order.filing_info_id.sudo().write(filing_info_values)
                request.session['message'] = 'Appointees updated successfully.'
                return request.redirect(f'/my/partner/orders/{order_id}')
        # management structure values are a hard-coded list in cgs_entity model
        management_structures = [{'id': 'member', 'name': 'Member'}, {'id': 'manager', 'name': 'Manager'}]
        values.update({
            'message': message,
            'token': access_token,
            'bootstrap_formatting': True,
            'report_type': 'html',
            'partner_sale_order': partner_sale_order,
            'management_structures': management_structures,
        })
        response = request.render('cgs_portal.portal_my_fulfillment_appointee', values)
        response.headers['X-Frame-Options'] = 'DENY'
        return response

    # ------------------------------------------------------------
    # Fulfillment Appointee Contact - Add/Edit
    # ------------------------------------------------------------
    @http.route(['/my/partner/fulfillments/appointee/<int:order_id>/<int:governance_id>',
                 '/my/partner/fulfillments/appointee/<int:order_id>/add'], type='http',
                methods=['POST', 'GET'], auth="user", website=True)
    def portal_fulfillment_appointee_contact_page(self, order_id, governance_id=None, report_type=None,
                                                  access_token=None, message=False, download=False, **post):
        values = self._prepare_portal_layout_values()
        values.update({
            'error': {},
            'error_message': [],
        })
        partner_sale_order = self._partner_portal_check_access('sale.order', order_id, access_token=access_token)
        if governance_id:
            governance_id = [g for g in partner_sale_order.governance_ids if g.id == governance_id][0]
        if post and request.httprequest.method == 'POST':
            if post.get('action', False) == 'cancel':
                return request.redirect(f'/my/partner/orders/{order_id}')
            error, error_message = self.form_validate(post, self.MANDATORY_FULFILLMENT_APPOINTEE_CONTACT_FIELDS,
                                                      self.OPTIONAL_FULFILLMENT_APPOINTEE_CONTACT_FIELDS)
            values.update({'error': error, 'error_message': error_message})
            values.update(post)
            if not error:
                contact_values = {remove_prefix(key, 'primary_contact_'): post[key] for key in
                                  self.MANDATORY_FULFILLMENT_APPOINTEE_CONTACT_FIELDS if
                                  key.startswith('primary_contact_')}
                contact_values.update({remove_prefix(key, 'primary_contact_'): post[key] for key in
                                       self.OPTIONAL_FULFILLMENT_APPOINTEE_CONTACT_FIELDS if
                                       key.startswith('primary_contact_') and key not in [
                                           'primary_contact_zipcode']})
                contact_values.update(
                    {'zip': post['primary_contact_zipcode'] if post['primary_contact_zipcode'] else False})
                if contact_values['state_id']:
                    try:
                        contact_values['state_id'] = int(contact_values['state_id'])
                    except:
                        contact_values['state_id'] = False
                else:
                    contact_values['state_id'] = False

                contact_values.update(
                    {'function': post['title'] if post['title'] else False})
                governance_values = {key: post[key] for key in ['appointment_type']}
                if not governance_id:
                    # new appointee
                    new_partner_id = request.env['res.partner'].sudo().create(contact_values)
                    governance_values.update({'order_id': order_id, 'partner_id': new_partner_id.id})
                    governance_id = request.env['cgs.entity.governance'].sudo().create(governance_values)
                else:
                    # existing appointee
                    governance_id.sudo().write(governance_values)
                    governance_id.partner_id.sudo().write(contact_values)
                request.session['message'] = 'Appointee Contact updated successfully.'
                return request.redirect(f'/my/partner/orders/{order_id}')
        # To avoid needing a country selection on the form, filter by country following domain used in cgs_entity model
        states = request.env['res.country.state'].sudo().search([('country_id.name', '=', 'United States')])
        # Get appointment_types from the hard-coded selection values in the governance model field
        appointment_types = []
        for t in type(request.env['cgs.entity.governance']).appointment_type.selection:
            appointment_types.append({'id': t[0], 'name': t[1]})

        values.update({
            'message': message,
            'token': access_token,
            'bootstrap_formatting': True,
            'report_type': 'html',
            'order_id': partner_sale_order.id,
            'governance_id': governance_id,
            'appointment_types': appointment_types,
            'states': states,
        })
        response = request.render('cgs_portal.portal_my_fulfillment_appointee_contact', values)
        response.headers['X-Frame-Options'] = 'DENY'
        return response

    # ------------------------------------------------------------
    # Fulfillment Appointee Contact - Remove Appointee
    # ------------------------------------------------------------
    @http.route(['/my/partner/fulfillments/appointee/<int:order_id>/<int:governance_id>/remove'], type='json', auth="user", methods=['POST'])
    def remove_line(self, order_id, governance_id, access_token=None, **post):
        try:
            partner_sale_order = self._partner_portal_check_access('sale.order', order_id, access_token=access_token)
            governance = [g for g in partner_sale_order.governance_ids if g.id == governance_id][0]
            return governance.unlink()
        except (AccessError, MissingError):
            return request.redirect('/')

    # ------------------------------------------------------------
    # Fulfillment RA
    # ------------------------------------------------------------
    @http.route(['/my/partner/fulfillments/ra/<int:ra_unit_id>'], type='http', methods=['POST', 'GET'], auth="user",
                website=True)
    def portal_fulfillment_ra_page(self, ra_unit_id, report_type=None, access_token=None, message=False,
                                   download=False, **post):
        values = self._prepare_portal_layout_values()
        values.update({
            'error': {},
            'error_message': [],
        })
        # order id must be passed in since entity is related to multiple orders
        redirect_order_id = int(post.get('order_id', False))
        # check access rights based on order id
        order = self._partner_portal_check_access('sale.order', redirect_order_id, access_token=access_token)
        registered_agent_unit = request.env['cgs.entity.unit'].sudo().search([('id', '=', ra_unit_id)])
        if post and request.httprequest.method == 'POST':
            if post.get('action', False) == 'cancel':
                return request.redirect(f'/my/partner/orders/{redirect_order_id}')
            error, error_message = self.form_validate(post, self.MANDATORY_FULFILLMENT_RA_FIELDS,
                                                      self.OPTIONAL_FULFILLMENT_RA_FIELDS)
            values.update({'error': error, 'error_message': error_message})
            values.update(post)
            if not error:
                values = {key: post[key] for key in self.MANDATORY_FULFILLMENT_RA_FIELDS if
                          key not in ['order_id', 'action']}
                values.update({key: post[key] for key in self.OPTIONAL_FULFILLMENT_RA_FIELDS if
                               key in post and key not in ['zipcode']})
                values.update({'zip': post['zipcode'] if post['zipcode'] else False})
                if values['state_id']:
                    try:
                        values['state_id'] = int(values['state_id'])
                    except:
                        values['state_id'] = False
                else:
                    values['state_id'] = False
                if not registered_agent_unit.ra_id:
                    # new registered agent
                    ra = request.env['res.partner'].sudo().create(values)
                    registered_agent_unit.sudo().write({'ra_id': ra.id})
                else:
                    # update existing registered agent
                    registered_agent_unit.ra_id.sudo().write(values)
                if redirect_order_id:
                    request.session['message'] = 'Registered Agent updated successfully.'
                    return request.redirect(f'/my/partner/orders/{redirect_order_id}')
        # To avoid needing a country selection on the form, filter by country following domain used in cgs_entity model
        states = request.env['res.country.state'].sudo().search([('country_id.name', '=', 'United States')])
        # if entity type is editable, get selection values from entity._get_type_values()

        values.update({
            'message': message,
            'token': access_token,
            'bootstrap_formatting': True,
            'report_type': 'html',
            'partner': registered_agent_unit.ra_id,
            'states': states,
        })
        response = request.render('cgs_portal.portal_my_fulfillment_ra', values)
        response.headers['X-Frame-Options'] = 'DENY'
        return response

    # ------------------------------------------------------------
    # Fulfillment EIN
    # ------------------------------------------------------------
    @http.route(['/my/partner/fulfillments/ein/<int:order_id>'], type='http', methods=['POST', 'GET'],
                auth="user", website=True)
    def portal_fulfillment_ein_page(self, order_id, report_type=None, access_token=None, message=False,
                                    download=False, **post):
        values = self._prepare_portal_layout_values()
        values.update({
            'error': {},
            'error_message': [],
        })
        partner_sale_order = self._partner_portal_check_access('sale.order', order_id, access_token=access_token)
        if post and request.httprequest.method == 'POST':
            if post.get('action', False) == 'cancel':
                return request.redirect(f'/my/partner/orders/{order_id}')
            error, error_message = self.form_validate(post, self.MANDATORY_FULFILLMENT_EIN_FIELDS,
                                                      self.OPTIONAL_FULFILLMENT_EIN_FIELDS)
            values.update({'error': error, 'error_message': error_message})
            values.update(post)
            if not error:
                filing_info_values = {}
                entity_values = {key: post[key] for key in self.MANDATORY_FULFILLMENT_EIN_FIELDS if
                                 key not in ['order_id', 'action']}
                entity_values.update({key: post[key] for key in self.OPTIONAL_FULFILLMENT_EIN_FIELDS if
                                      key in post and key not in ['llc_members',
                                                                  'highest_employee_count_next_twelve_months',
                                                                  'responsible_party']})
                filing_info_values.update(
                    {key: values.pop(key) for key in
                     ['llc_members', 'highest_employee_count_next_twelve_months', 'responsible_party'] if
                     key in values})
                partner_sale_order.entity_id.sudo().write(entity_values)
                partner_sale_order.filing_info_id.sudo().write(filing_info_values)
                request.session['message'] = 'EIN updated successfully.'
                return request.redirect(f'/my/partner/orders/{order_id}')
        # management structure values are a hard-coded list in cgs_entity model
        management_structures = [{'id': 'member', 'name': 'Member'}, {'id': 'manager', 'name': 'Manager'}]
        values.update({
            'message': message,
            'token': access_token,
            'bootstrap_formatting': True,
            'report_type': 'html',
            'partner_sale_order': partner_sale_order,
            'management_structures': management_structures,
        })
        response = request.render('cgs_portal.portal_my_fulfillment_ein', values)
        response.headers['X-Frame-Options'] = 'DENY'
        return response

    # ------------------------------------------------------------
    # Helper functions
    # ------------------------------------------------------------
    def form_validate(self, data, required_fields, optional_fields):
        error = dict()
        error_message = []

        # Validation
        for field_name in required_fields:
            if not data.get(field_name):
                error[field_name] = 'missing'

        # error message for empty required fields
        if [err for err in error.values() if err == 'missing']:
            error_message.append(_('Some required fields are empty.'))

        unknown = [k for k in data if
                   k not in required_fields + optional_fields]
        if unknown:
            error['common'] = 'Unknown field'
            error_message.append("Unknown field '%s'" % ','.join(unknown))

        # phone number validation for fields whose name contains 'phone'
        for field_name in data:
            if 'phone' in field_name:
                # validate phone
                if re.search(VALIDATION_REGEX_PHONE, data[field_name]) is not None:
                    error[field_name] = 'invalid'
                    error_message.append(f'Invalid phone number for {field_name}.')
                elif not data[field_name] == '' and not 10 <= len(data[field_name]) <= 30:
                    error[field_name] = 'invalid'
                    error_message.append(f'Phone number {field_name} must be 10 to 30 characters.')

        # zip code validation for fields whose name contains 'zip'
        for field_name in data:
            if 'zip' in field_name:
                # validate zip
                if not data[field_name] == '' and re.search(VALIDATION_REGEX_ZIP, data[field_name]) is None:
                    error[field_name] = 'invalid'
                    error_message.append(f'Invalid zip code for {field_name}.')

        return error, error_message
