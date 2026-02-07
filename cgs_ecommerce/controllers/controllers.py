import json
import stripe
from types import SimpleNamespace
import time

import logging

from odoo import http
from odoo.exceptions import UserError, ValidationError
from odoo.http import request
from odoo.tools import date_utils
from ..helpers import attach_stripe_payment_method_to_customer, \
    create_account, \
    create_contact, create_entity_ownership, create_governance_relation, \
    extract_pricing_and_product_data_from_pricelists, find_or_create_contacts, create_entity, create_entity_address, \
    create_governance_relations, create_moto_stripe_payment_token, \
    create_moto_stripe_payment_wizard, create_sale_order, create_sale_order_lines, \
    query_sale_order_by_external_id, \
    get_currency_value_in_lowest_common_denomination, get_pricelist_item_for_product_variant_and_pricelist, \
    get_product_variants_and_prices, json_response, query_account_by_name, query_cgs_filing_info_resource, \
    query_company, query_company_pricelists, \
    query_contact, query_entity, query_payment_acquirer_id, query_pricelist_by_name, query_pricelist_items, \
    query_res_partner_category, query_user_id_by_email, \
    reconcile_payment_with_invoice, retrieve_payment_intent, update_contact, \
    update_moto_payment_wizard_w_order_data, query_state
from ..constants import COMPANY_NOT_FOUND_ERROR_MSG, DEFAULT_OWNERSHIP_CLASS_NAME, DEFAULT_PAYMENT_PROVIDER_NAME, DIRECTOR_GOVERNANCE_TYPE,\
    ECOMM_PAYMENT_DESCRIPTION, MANAGER_GOVERNANCE_TYPE, MEMBER_GOVERNANCE_TYPE,\
    OFFICER_GOVERNANCE_TYPE, ORDER_NOT_FOUND_ERROR_MSG, PRESIDENT_TITLE, PRICELIST_NOT_FOUND_ERROR_MSG,\
    PRIMARY_RES_PARTNER_CATEGORY, BILLING_RES_PARTNER_CATEGORY, ROUTINE_FILING_SPEED, SECRETARY_TITLE, \
    SMALL_ACCOUNT_SIZE, TREASURER_TITLE, VICE_PRESIDENT_TITLE, CreateAccountPaymentMethodRequest, CreateAccountRequest, Contact,\
    CreateOrderRequest, FinalizeOrderRequest

# from le_stripe_moto_payments import create_paymen
_logger = logging.getLogger(__name__)

class CgsEcommerceApi(http.Controller):
    @http.route(
        '/cgs/pricelists/<string:pricelistName>',
        auth="user",
        methods=['GET'],
        csrf=False,
    )
    def get_variant_pricing_by_pricelist_name_and_template_names(self, pricelistName=None):
        product_names = request.httprequest.args.getlist('productNames')
        company_name = request.httprequest.args.get('companyName')
        _logger.info("Querying product variants and pricing for " + company_name + \
                      " and products " + ' '.join(product_names))
        response_body = {
            'variants': get_product_variants_and_prices(
                request,
                product_names=product_names,
                pricelist_name=pricelistName,
                company_name=company_name
            )
        }
        _logger.info("Found variants and pricing data.")

        return json_response(response_body)

    @http.route(
        '/cgs/companies/<string:business_unit_name>/pricing',
        auth="user",
        methods=['GET'],
        csrf=False,
    )
    def get_business_pricelists(self, business_unit_name=None, page=1, pageSize=10, **kwargs):
        try:
            business_unit = query_company(request=request, company_name=business_unit_name)
            if business_unit.id is False:
                _logger.error('Failed to query business unit.')
                response_body = {
                    'errors': COMPANY_NOT_FOUND_ERROR_MSG,
                    'success': False
                }
                return response_body

            # Manually calculate offset and limit for pagination
            page_size = int(pageSize)
            page = int(page)
            offset = (page - 1) * page_size
            pricing_rules = extract_pricing_and_product_data_from_pricelists(
                request=request, offset=offset, limit=page_size, company_id=business_unit.id
            )

            _logger.info("Querying product variants and pricing for " + business_unit_name)
            response_body = {
                'pricelistRules': pricing_rules,
                'pagination': {
                    'page': page,
                    'page_size': page_size,
                }
            }
            _logger.info("Found variants and pricing data.")

            return json_response(response_body)
        except Exception as e:
            _logger.exception(e)
            return json_response({'errors': 'Unknown Error.', 'success': False}, 502)

    @http.route('/cgs/accounts', auth="user")
    def get_account(self):
        email = request.httprequest.args.get('email')
        _logger.info("Querying account with email " + email)
        account = query_account_by_name(request, name=email, email=email)

        if account:
            account_raw_data = account.read()[0]
            _logger.info("Found and read account.")
            return json.dumps({
                'result': {
                    'account': account_raw_data,
                    'success': True,
                }
            }, default=date_utils.json_default)
        return json.dumps({
            'message': 'Account not found.',
            'success': False
        })


    @http.route('/cgs/accounts', type='json', auth="user", methods=['POST'], csrf=False)
    def create_account(self, account_data:CreateAccountRequest):
        """
        Endpoint to create a new res.partner account.

        :param post_data: JSON data from the POST request containing account details.
        :return: JSON response indicating the success or failure of the operation.
        """
        _logger.info("Creating account for email " + account_data.email)
        try:
            # email as name is requirement from Jeff/Drew
            account = create_account(
                request,
                name=account_data.email,
                email=account_data.email,
                size=account_data.size,
            )
            if account:
                account_id = account.id
                _logger.info("Created account.")
                return {
                    'success': True,
                    'account_id': account_id,
                    'errors': ''
                }
            return {
                'success': False
            }
        except Exception as e:
            _logger.error('Failed to create account.')
            _logger.error(str(e))
            return {
                'errors': str(e),
                'sucess': False
            }

    @http.route('/cgs/accounts/<int:account_id>/contacts', auth="user")
    def get_contact(self, account_id):
        first_name = request.httprequest.args.get('firstName')
        last_name = request.httprequest.args.get('lastName')
        _logger.info("Querying contact for with account id of " + str(account_id) \
                    + " and first name of " + first_name + " and last name of " + last_name)
        contact = query_contact(
            request,
            first_name=first_name,
            last_name=last_name,
            account_id=account_id
        )

        if contact:
            contact_raw_data = contact.read()[0]
            _logger.info("Found and read contact.")
            return json.dumps({
                'result': {
                    'contact': contact_raw_data,
                    'success': True,
                }
            }, default=date_utils.json_default)
        return json.dumps({
            'message': 'Contact not found.',
            'success': False
        })

    @http.route(
            '/cgs/accounts/<int:account_id>/contacts',
            type='json',
            auth="user",
            methods=['POST'],
            csrf=False
        )
    def create_contact(self, account_id, contact_data:Contact):
        _logger.info("Creating contact with account id of " + str(account_id) + " and first name of " \
                     + contact_data.firstName + " and last name of " + contact_data.lastName)
        try:
            primary_res_partner_category = query_res_partner_category(
                request,
                PRIMARY_RES_PARTNER_CATEGORY
            )
            primary_contact = query_contact(
                request,
                contact_data.firstName,
                contact_data.lastName,
                account_id,
                category_id=primary_res_partner_category.id
            )
            if primary_contact:
                _logger.info("Creating primary contact.")
                contact = create_contact(
                    request,
                    first_name=contact_data.firstName,
                    last_name=contact_data.lastName,
                    email=contact_data.email,
                    street=contact_data.addressLine1,
                    street2=contact_data.addressLine2,
                    city=contact_data.city,
                    postal_code=contact_data.zip,
                    country_name=contact_data.country,
                    region_name=contact_data.state,
                    account_id=account_id,

                )
                _logger.info("Created primary contact.")
            else:
                _logger.info("Creating regular contact.")
                contact = create_contact(
                    request,
                    first_name=contact_data.firstName,
                    last_name=contact_data.lastName,
                    email=contact_data.email,
                    street=contact_data.addressLine1,
                    street2=contact_data.addressLine2,
                    city=contact_data.city,
                    postal_code=contact_data.zip,
                    country_name=contact_data.country,
                    region_name=contact_data.state,
                    account_id=account_id,
                    category_id=primary_res_partner_category.id
                )
                _logger.info("Created regular contact.")
            return {
                'success': True,
                'contact_id': contact.id
            }
        except Exception as e:
            _logger.error('Failed to create contact.')
            _logger.error(str(e))
            return {
                'success': False,
                'errors': str(e)
            }

    @http.route(
            ['/cgs/accounts/<int:account_id>/payment_methods'],
            type='json',
            auth="user",
            methods=['POST'],
            csrf=False
            )
    def create_account_payment_method(
        self,
        account_id,
        payment_method_data:CreateAccountPaymentMethodRequest
        ):
        _logger.info('Creating payment method for account ' + str(account_id))
        try:
            stripe_payment_wizard = create_moto_stripe_payment_wizard(
                request,
                account_id,
                payment_method_data.paymentIntentId
            )
            _logger.info('Created wizard resource.')

            try:
                stripe.api_key = stripe_payment_wizard.get_stripe_secret_key()
                payment_intent = retrieve_payment_intent(
                    stripe,
                    payment_method_data.paymentIntentId
                )
                _logger.info('Retrieved payment intent.')
                attach_stripe_payment_method_to_customer(
                    stripe,
                    payment_intent
                )
                _logger.info('Attatched payment method to customer IN stripe.')

                create_moto_stripe_payment_token(
                    stripe_payment_wizard,
                    payment_intent,
                    account_id
                )
                _logger.info('Attatched payment method to customer IN odoo.')
                return {}
            except stripe.error.InvalidRequestError as e:
                _logger.error('Failed to create payment method.')
                _logger.error(str(e))
                response_body = {
                    'errors': e.error.message
                }
                return response_body
        except Exception as e:
            _logger.error('Failed to create payment method.')
            _logger.error(str(e))
            # failed to create moto payment wizard
            response_body = {
                'errors': e
            }
            return response_body

    @http.route(
            ['/cgs/orders/<int:order_id>/finalize'],
            type='json',
            auth='user',
            methods=['PATCH'],
            csrf=False
    )
    def finalize_order(self, order_id, order_data:FinalizeOrderRequest):
        _logger.info(order_data)
        _logger.info('Finalizing ecommerce order id: ' + str(order_id))
        # query or create delivery contact
        order = request.env['sale.order'].sudo().browse(order_id)
        if order:
            _logger.info('Found ecommerce order.')
            account_id = order.ordered_for_id.id
            business_unit_id = order.company_id.id
            request.env.company=order.company_id
            entity_id = order.entity_id.id


            _logger.info('Updating entity.')
            try:
                entity = request.env['cgs.entity'].sudo().browse(entity_id)
                entity_updates = {}
                if order_data.ein:
                    entity_updates.update({'fein': order_data.ein})
                if order_data.principalActivity:
                    entity_updates.update({'business_activity': order_data.principalActivity})
                if order_data.entityAddress:
                    address_id = create_entity_address(
                        request,
                        order_data.entityAddress,
                        account_id,
                        business_unit_id=business_unit_id
                    ).id
                    if address_id:
                        entity_updates.update({'principal_address': address_id})
                        entity_updates.update({'mailing_address': address_id})
                        state_id = query_state(request, order_data.entityAddress.state).id
                        entity_updates.update({'domestic_jurisdiction_id': state_id})
                if order_data.ssn:
                    entity_updates.update({'ssn': order_data.ssn})
                if order_data.managementStructure == "manager":
                    entity_updates.update({'management_structure': 'manager'})
                elif order_data.managementStructure == "member":
                    entity_updates.update({'management_structure': 'member'})
                if entity_updates:
                    entity.write(entity_updates)
                    _logger.info('Updated entity.')
            except Exception as e:
                # rollback because we tried to write to db
                request.env.cr.rollback()
                _logger.error('Failed to update entity.')
                _logger.error(str(e))
                response_body = {
                    'errors': e,
                    'success': False
                }
                return response_body

            # stock info piece
            _logger.info('Creating stock info.')
            owner_contacts = order_data.owners
            if len(order_data.members) > 0:
                owner_contacts = order_data.members
            try:
                create_entity_ownership(
                    request=request,
                    entity_id=entity_id,
                    owners_contact_data=owner_contacts,
                    ownership_class_name=DEFAULT_OWNERSHIP_CLASS_NAME,
                    business_unit_id=business_unit_id,
                    par_value=order_data.parValue,
                    authorized_shares_count=order_data.numTotalShares,
                    issued_shares_count=order_data.numIssuedShares,
                    account_id=account_id
                )
                _logger.info('Created stock info.')
            except Exception as e:
                # rollback because we tried to write to db
                request.env.cr.rollback()
                _logger.error('Failed to create director.')
                _logger.error(str(e))
                response_body = {
                    'errors': e,
                    'success': False
                }
                return response_body

            try:
                _logger.info('Creating directors...')
                if len(order_data.directors):
                    partner_ids = find_or_create_contacts(
                        request=request,
                        contacts=order_data.directors,
                        business_unit_id=business_unit_id,
                        account_id=account_id
                    )

                    create_governance_relations(
                        request=request,
                        order_id=order.id,
                        company_id=business_unit_id,
                        entity_id=entity_id,
                        appointment_type=DIRECTOR_GOVERNANCE_TYPE,
                        partner_ids=partner_ids
                    )
                    _logger.info('Updated directors...')
            except UserError as e:
                # rollback because we tried to write to db
                request.env.cr.rollback()
                _logger.error('Failed to create director.')
                _logger.error(str(e))
                response_body = {
                    'errors': e,
                    'success': False
                }
                return response_body

            try:
                _logger.info('Creating managers...')
                if len(order_data.managers):
                    partner_ids = find_or_create_contacts(
                        request=request,
                        contacts=order_data.managers,
                        business_unit_id=business_unit_id,
                        account_id=account_id
                    )

                    create_governance_relations(
                        request=request,
                        order_id=order.id,
                        company_id=business_unit_id,
                        entity_id=entity_id,
                        appointment_type=MANAGER_GOVERNANCE_TYPE,
                        partner_ids=partner_ids
                    )
                    _logger.info('Created managers...')
            except UserError as e:
                # rollback because we tried to write to db
                request.env.cr.rollback()
                _logger.error('Failed to create manager.')
                _logger.error(str(e))
                response_body = {
                    'errors': e,
                    'success': False
                }
                return response_body

            try:
                _logger.info('Creating members...')
                if len(order_data.members):
                    partner_ids = find_or_create_contacts(
                        request=request,
                        contacts=order_data.members,
                        business_unit_id=business_unit_id,
                        account_id=account_id
                    )

                    create_governance_relations(
                        request=request,
                        order_id=order.id,
                        company_id=business_unit_id,
                        entity_id=entity_id,
                        appointment_type=MEMBER_GOVERNANCE_TYPE,
                        partner_ids=partner_ids
                    )
                    _logger.info('Created members.')
            except UserError as e:
                # rollback because we tried to write to db
                request.env.cr.rollback()
                _logger.error('Failed to create member.')
                _logger.error(str(e))
                response_body = {
                    'errors': e,
                    'success': False
                }
                return response_body

            try:
                officer_contact_ids = []
                if order_data.president:
                    _logger.info('Querying president.')
                    president_contact = query_contact(
                        request=request,
                        first_name=order_data.president.firstName,
                        last_name=order_data.president.lastName,
                        email=order_data.president.email,
                        account_id=account_id
                    )
                    if president_contact:
                        president_contact_id = president_contact.id
                        _logger.info('Found existing president.')
                    else:
                        president_contact_id = create_contact(
                            request=request,
                            first_name=order_data.president.firstName,
                            last_name=order_data.president.lastName,
                            street=order_data.president.addressLine1,
                            street2=order_data.president.addressLine2,
                            city=order_data.president.city,
                            postal_code=order_data.president.zip,
                            region_name=order_data.president.state,
                            region_code=order_data.president.stateCode,
                            country_name=order_data.president.country,
                            country_code=order_data.president.countryCode,
                            business_unit_id=business_unit_id,
                            account_id=account_id,
                        ).id
                        _logger.info('Created president contact.')
                    create_governance_relation(
                        request=request,
                        order_id=order_id,
                        partner_id=president_contact_id,
                        company_id=business_unit_id,
                        entity_id=entity_id,
                        appointment_type=OFFICER_GOVERNANCE_TYPE,
                        title=PRESIDENT_TITLE
                    )

                if order_data.vicePresident:
                    _logger.info('Querying vice president.')
                    vice_president_contact = query_contact(
                        request=request,
                        first_name=order_data.vicePresident.firstName,
                        last_name=order_data.vicePresident.lastName,
                        email=order_data.vicePresident.email,
                        account_id=account_id
                    )
                    if vice_president_contact:
                        vice_president_contact_id = vice_president_contact.id
                        _logger.info('Found existing vice president.')
                    else:
                        vice_president_contact_id = create_contact(
                            request=request,
                            first_name=order_data.vicePresident.firstName,
                            last_name=order_data.vicePresident.lastName,
                            street=order_data.vicePresident.addressLine1,
                            street2=order_data.vicePresident.addressLine2,
                            city=order_data.vicePresident.city,
                            postal_code=order_data.vicePresident.zip,
                            region_name=order_data.vicePresident.state,
                            region_code=order_data.vicePresident.stateCode,
                            country_name=order_data.vicePresident.country,
                            country_code=order_data.vicePresident.countryCode,
                            business_unit_id=business_unit_id,
                            account_id=account_id,
                        ).id

                        _logger.info('Created vice president contact.')
                    create_governance_relation(
                        request=request,
                        order_id=order_id,
                        partner_id=vice_president_contact_id,
                        company_id=business_unit_id,
                        entity_id=entity_id,
                        appointment_type=OFFICER_GOVERNANCE_TYPE,
                        title=VICE_PRESIDENT_TITLE
                    )

                if order_data.treasurer:
                    _logger.info('Querying treasurer.')
                    treasurer_contact = query_contact(
                        request=request,
                        first_name=order_data.treasurer.firstName,
                        last_name=order_data.treasurer.lastName,
                        email=order_data.treasurer.email,
                        account_id=account_id
                    )
                    if treasurer_contact:
                        treasurer_contact_id = treasurer_contact.id
                        _logger.info('Found existing treasurer.')
                    else:
                        treasurer_contact_id = create_contact(
                            request=request,
                            first_name=order_data.treasurer.firstName,
                            last_name=order_data.treasurer.lastName,
                            street=order_data.treasurer.addressLine1,
                            street2=order_data.treasurer.addressLine2,
                            city=order_data.treasurer.city,
                            postal_code=order_data.treasurer.zip,
                            region_name=order_data.treasurer.state,
                            region_code=order_data.treasurer.stateCode,
                            country_name=order_data.treasurer.country,
                            country_code=order_data.treasurer.countryCode,
                            business_unit_id=business_unit_id,
                            account_id=account_id,
                        ).id
                        _logger.info('Created treasurer contact.')
                    create_governance_relation(
                        request=request,
                        order_id=order_id,
                        partner_id=treasurer_contact_id,
                        company_id=business_unit_id,
                        entity_id=entity_id,
                        appointment_type=OFFICER_GOVERNANCE_TYPE,
                        title=TREASURER_TITLE
                    )

                if order_data.secretary:
                    _logger.info('Querying secretary.')
                    secretary_contact = query_contact(
                        request=request,
                        first_name=order_data.secretary.firstName,
                        last_name=order_data.secretary.lastName,
                        email=order_data.secretary.email,
                        account_id=account_id
                    )
                    if secretary_contact:
                        secretary_contact_id = secretary_contact.id
                        _logger.info('Found existing secretary.')
                    else:
                        secretary_contact_id = create_contact(
                            request=request,
                            first_name=order_data.secretary.firstName,
                            last_name=order_data.secretary.lastName,
                            street=order_data.secretary.addressLine1,
                            street2=order_data.secretary.addressLine2,
                            city=order_data.secretary.city,
                            postal_code=order_data.secretary.zip,
                            region_name=order_data.secretary.state,
                            region_code=order_data.secretary.stateCode,
                            country_name=order_data.secretary.country,
                            country_code=order_data.secretary.countryCode,
                            business_unit_id=business_unit_id,
                            account_id=account_id,
                        ).id
                        _logger.info('Created secretary contact.')
                    create_governance_relation(
                        request=request,
                        order_id=order_id,
                        partner_id=secretary_contact_id,
                        company_id=business_unit_id,
                        entity_id=entity_id,
                        appointment_type=OFFICER_GOVERNANCE_TYPE,
                        title=SECRETARY_TITLE
                    )
                _logger.info('Created governance relations for officers.')
            except UserError as e:
                # rollback because we tried to write to db
                request.env.cr.rollback()
                _logger.error('Failed to create officers.')
                _logger.error(str(e))
                response_body = {
                    'errors': e,
                    'success': False
                }
                return response_body

            try:
                _logger.info('Creating ecommerce invoices.')
                invoices = order._create_invoices()
                first_invoice = invoices[0]
                _logger.info('Created ecommerce invoices.')

                _logger.info('Reconciling ecommerce order payment.')
                payment = request.env['account.payment'].sudo().search([(
                    'payment_transaction_id', '=', order.transaction_ids.id
                )])
                reconcile_payment_with_invoice(first_invoice, payment)
                _logger.info('Reconciled ecommerce order payment.')
            except Exception as e:
                # rollback because we tried to write to db
                request.env.cr.rollback()
                _logger.error('Failed to create invoice or reconcile payment.')
                _logger.error(str(e))
                response_body = {
                    'errors': e,
                    'success': False
                }
                return response_body

            try:
                units = request.env['cgs.entity.unit'].sudo().search(
                    [('entity_id', '=', order.entity_id.id)]
                )
                # we used to update state file numbers based on ecommerce data

                if order_data.altRegisteredAgentAddress:
                    _logger.info('Creating alternate registered agent address for entity units.')
                    alt_registered_agent_contact = create_contact(
                        request=request,
                        company_name=order_data.altRegisteredAgentAddress.companyName,
                        first_name=order_data.altRegisteredAgentAddress.firstName,
                        last_name=order_data.altRegisteredAgentAddress.lastName,
                        street=order_data.altRegisteredAgentAddress.addressLine1,
                        street2=order_data.altRegisteredAgentAddress.addressLine2,
                        city=order_data.altRegisteredAgentAddress.city,
                        postal_code=order_data.altRegisteredAgentAddress.zip,
                        region_name=order_data.altRegisteredAgentAddress.state,
                        region_code=order_data.altRegisteredAgentAddress.stateCode,
                        country_name=order_data.altRegisteredAgentAddress.country,
                        country_code=order_data.altRegisteredAgentAddress.countryCode,
                        is_company=order_data.altRegisteredAgentAddress.isCompany,
                        business_unit_id=business_unit_id,
                    )

                    for unit in units:
                        unit.write({'ra_id': alt_registered_agent_contact.id})

                    _logger.info('Created alternate registered agent address for entity units.')

                # query cgs_filing_info_resource
                # conditionally set arbitrary fields 
                _logger.info('Handling CGS Filing Info piece. (Currently just number of employees and responsible party)')
                cgs_filing_info = query_cgs_filing_info_resource(
                    request=request,
                    order_id=order_id
                )
                if order_data.numberOfEmployees:
                    cgs_filing_info.write({'expected_employees': order_data.numberOfEmployees})
                    cgs_filing_info.write({'highest_employee_count_next_twelve_months': order_data.numberOfEmployees})
                    _logger.info('Updated employees data on fulfillment resources.')

                ein_category = request.env.ref("cgs.ein")
                if order_data.ss4ResponsiblePartyContact:
                    responsible_party_contact = query_contact(
                        request=request,
                        first_name=order_data.ss4ResponsiblePartyContact.firstName,
                        last_name=order_data.ss4ResponsiblePartyContact.lastName,
                        email=order_data.ss4ResponsiblePartyContact.email,
                        phone=order_data.ss4ResponsiblePartyContact.phone,
                        account_id=account_id
                    )
                    if not responsible_party_contact:
                        responsible_party_contact = create_contact(
                            request=request,
                            first_name=order_data.ss4ResponsiblePartyContact.firstName,
                            last_name=order_data.ss4ResponsiblePartyContact.lastName,
                            email=order_data.ss4ResponsiblePartyContact.email,
                            phone=order_data.ss4ResponsiblePartyContact.phone,
                            street=order_data.ss4ResponsiblePartyContact.addressLine1,
                            street2=order_data.ss4ResponsiblePartyContact.addressLine2,
                            city=order_data.ss4ResponsiblePartyContact.city,
                            postal_code=order_data.ss4ResponsiblePartyContact.zip,
                            region_name=order_data.ss4ResponsiblePartyContact.state,
                            region_code=order_data.ss4ResponsiblePartyContact.stateCode,
                            country_name=order_data.ss4ResponsiblePartyContact.country,
                            country_code=order_data.ss4ResponsiblePartyContact.countryCode,
                            business_unit_id=business_unit_id,
                            account_id=account_id,
                        )
                        _logger.info('Created responsible party contact.')
                else:
                    responsible_party_contact = order.partner_id
                if ein_category not in responsible_party_contact.category_id:
                    responsible_party_contact.category_id += ein_category
                entity.responsible_party_contact_id = responsible_party_contact.id

                if len(order_data.members) > 0:
                    cgs_filing_info.write({'llc_members': len(order_data.members)})
                _logger.info('Done with CGS Filing Info piece.')

                order.order_line.fulfillment_workflow_id.filtered_domain([("status", "=", "waiting_for_client")]).status = "ready"
                order.waiting_for_ecommerce = False
            except Exception as e:
                # rollback because we tried to write to db
                request.env.cr.rollback()
                _logger.error('Failed to update fulfilment data.')
                _logger.error(str(e))
                response_body = {
                    'errors': e,
                    'success': False
                }
                return response_body

            return {
                'success': True,
                'errors': ''
            }
        else:
            _logger.error('Failed to create alternate registered agent address for entity units.')
            return {
                'success': False,
                'errors': ORDER_NOT_FOUND_ERROR_MSG
            }


    @http.route(
        ['/cgs/orders'],
        type='json',
        auth="user",
        methods=['POST'],
        csrf=False
    )
    def create_order(self, order_data:CreateOrderRequest):
        _logger.info(order_data)
        start_time = time.time()
        # query account by email (where account name is invoice email)
        _logger.info('Creating order.')
        _logger.info('Querying business unit.')
        business_unit = query_company(
            request,
            company_name=order_data.businessName
        )
        if business_unit.id is False:
            _logger.error('Failed to query business unit.')
            response_body = {
                'errors': COMPANY_NOT_FOUND_ERROR_MSG,
                'success': False
            }
            return response_body

        # TODO need a company default account manager 
        # for each company
        # which should b a field on the user or company resource.
        _logger.info('Querying account manager.')
        account_mananger_id = query_user_id_by_email(
            request,
            order_data.accountManagerEmail,
        )
        if account_mananger_id is None:
            response_body = {
                'errors': COMPANY_NOT_FOUND_ERROR_MSG,
                'success': False
            }
            return response_body
        
        _logger.info('Found user with email.')

        request.env.company = business_unit
        request.env.company_id = business_unit.id

        _logger.info('Querying pricelist.')
        pricelist = query_pricelist_by_name(
            request,
            order_data.pricelistName
        )
        if pricelist is None:
            _logger.error('Failed to query pricelist name.')
            response_body = {
                'errors': PRICELIST_NOT_FOUND_ERROR_MSG,
                'success': False
            }
            return response_body
        _logger.info('Found pricelist.')

        account_contact_params = order_data.accountContact
        _logger.info('Querying account.')
        account = query_account_by_name(
            request=request,
            name=account_contact_params.email,
            email=account_contact_params.email,
        )
        if account:
            account_id = account.id
            _logger.info('Found existing account.')
        else:
            try:
                _logger.info('Creating account.')
                account_id = create_account(
                    request,
                    account_contact_params.email,
                    account_contact_params.email,
                    SMALL_ACCOUNT_SIZE,
                    business_unit_id=business_unit.id,
                    pricelist=pricelist,
                    account_manager_id=account_mananger_id
                ).id
                _logger.info('Created account.')
            except Exception as e:
                # rollback because we tried to write to db
                request.env.cr.rollback()
                _logger.error('Failed to create invoice account for ecommerce order.')
                _logger.error(str(e))
                response_body = {
                    'errors': str(e),
                    'success': False
                }
                return response_body

        _logger.info('Querying account contact.')
        account_contact = query_contact(
            request,
            first_name=account_contact_params.firstName,
            last_name=account_contact_params.lastName,
            email=account_contact_params.email,
            account_id=account_id
        )
        try:
            if account_contact:
                account_contact_id = account_contact.id
                _logger.info('Found account contact.')

                _logger.info('Updating account contact.')
                update_contact(
                    request=request,
                    found_contact=account_contact,
                    contact_data=account_contact_params,
                    account_id=account_id,
                    business_unit_id=business_unit.id
                )
                _logger.info('Updated account contact.')
            else:
                _logger.info('Creating account contact.')
                primary_res_partner_category = query_res_partner_category(
                    request, PRIMARY_RES_PARTNER_CATEGORY
                )
                account_contact_id = create_contact(
                    request,
                    first_name=account_contact_params.firstName,
                    last_name=account_contact_params.lastName,
                    email=account_contact_params.email,
                    phone=account_contact_params.phone,
                    street=account_contact_params.addressLine1,
                    street2=account_contact_params.addressLine2,
                    city=account_contact_params.city,
                    postal_code=account_contact_params.zip,
                    country_name=account_contact_params.country,
                    country_code=account_contact_params.countryCode,
                    region_name=account_contact_params.state,
                    region_code=account_contact_params.stateCode,
                    category_id=primary_res_partner_category.id,
                    account_id=account_id,
                    business_unit_id=business_unit.id
                ).id
                _logger.info('Created account contact.')
        except Exception as e:
            # rollback because we tried to write to db
            request.env.cr.rollback()
            _logger.error('Failed to create account contact for ecommerce order.')
            _logger.error(str(e))
            response_body = {
                'errors': str(e),
                'success': False
            }
            return response_body

        invoice_contact_params = order_data.invoiceContact
        _logger.info('Querying invoice contact.')
        invoice_contact = query_contact(
            request,
            first_name=invoice_contact_params.firstName,
            last_name=invoice_contact_params.lastName,
            email=invoice_contact_params.email,
            account_id=account_id
        )
        try:
            if invoice_contact:
                _logger.info('Found invoice contact.')

                _logger.info('Updating invoice contact.')
                invoice_contact_id = invoice_contact.id
                update_contact(
                    request=request,
                    found_contact=invoice_contact,
                    contact_data=invoice_contact_params,
                    account_id=account_id,
                    business_unit_id=business_unit.id
                )
                _logger.info('Updated invoice contact.')
            else:
                _logger.info('Creating invoice contact.')
                invoice_contact_id = create_contact(
                    request,
                    first_name=invoice_contact_params.firstName,
                    last_name=invoice_contact_params.lastName,
                    email=invoice_contact_params.email,
                    phone=invoice_contact_params.phone,
                    street=invoice_contact_params.addressLine1,
                    street2=invoice_contact_params.addressLine2,
                    city=invoice_contact_params.city,
                    postal_code=invoice_contact_params.zip,
                    country_name=invoice_contact_params.country,
                    country_code=invoice_contact_params.countryCode,
                    region_name=invoice_contact_params.state,
                    region_code=invoice_contact_params.stateCode,
                    account_id=account_id,
                    business_unit_id=business_unit.id
                ).id
                _logger.info('Created invoice contact.')
        except ValidationError as e:
            # rollback because we tried to write to db
            request.env.cr.rollback()
            _logger.error('Failed to create invoice contact for ecommerce order.')
            _logger.error(str(e))
            response_body = {
                'errors': str(e),
                'success': False
            }
            return response_body

        delivery_contact_params = order_data.deliveryContact
        delivery_contact_id = None
        if delivery_contact_params:
            _logger.info('Querying delivery contact.')
            delivery_contact = query_contact(
                request,
                first_name=delivery_contact_params.firstName,
                last_name=delivery_contact_params.lastName,
                email=delivery_contact_params.email,
                account_id=account_id
            )
            try:
                if delivery_contact:
                    _logger.info('Found delivery contact.')

                    _logger.info('Updating delivery contact.')
                    delivery_contact_id = delivery_contact.id
                    update_contact(
                        request=request,
                        found_contact=delivery_contact,
                        contact_data=delivery_contact_params,
                        account_id=account_id,
                        business_unit_id=business_unit.id
                    )
                    _logger.info('Updated delivery contact.')
                else:
                    _logger.info('Creating delivery contact.')
                    delivery_contact_id = create_contact(
                        request,
                        first_name=delivery_contact_params.firstName,
                        last_name=delivery_contact_params.lastName,
                        company_name=delivery_contact_params.companyName,
                        street=delivery_contact_params.addressLine1,
                        street2=delivery_contact_params.addressLine2,
                        city=delivery_contact_params.city,
                        region_name=delivery_contact_params.state,
                        region_code=delivery_contact_params.stateCode,
                        country_name=delivery_contact_params.country,
                        country_code=delivery_contact_params.countryCode,
                        account_id=account_id,
                        business_unit_id=business_unit.id
                    ).id
                    _logger.info('Created delivery contact.')
            except ValidationError as e:
                # rollback because we tried to write to db
                request.env.cr.rollback()
                _logger.error('Failed to create delivery contact for ecommerce order.')
                _logger.error(str(e))
                response_body = {
                    'errors': str(e),
                    'success': False
                }
                return response_body
        else:
            delivery_contact_id = invoice_contact_id

        # query or create entity
        entity_name = order_data.entityName
        entity_type = order_data.entityType
        _logger.info('Querying entity.')
        entity_state_id = query_state(request, order_data.entityJurisdiction).id
        entity = query_entity(
            request,
            entity_name,
            account_id,
            entity_state_id,
            order_data.stateFileNumber,
        )
        if entity:
            entity_id = entity.id
            _logger.info('Found entity.')
        else:
            try:
                _logger.info('Creating ecommerce order entity.')
                entity = create_entity(
                    request,
                    entity_name,
                    entity_type,
                    account_id,
                    business_unit_id=business_unit.id
                )
                entity_id = entity.id
                _logger.info('Created ecommerce order entity.')
            except Exception as e:
                # rollback because we tried to write to db
                request.env.cr.rollback()
                _logger.error('Failed to create entity for ecommerce order.')
                _logger.error(str(e))
                response_body = {
                    'errors': e,
                    'success': False
                }
                return response_body


        try:
            _logger.info('Creating ecommerce sale order.')
            order = create_sale_order(
                request,
                pricelist_id=pricelist.id,
                account_contact_id=account_contact_id,
                delivery_contact_id=delivery_contact_id,
                invoice_contact_id=invoice_contact_id,
                entity_name=entity_name,
                account_id=account_id,
                entity_id=entity_id,
                company_id=business_unit.id,
                account_manager_id=account_mananger_id,
                external_order_id=order_data.externalOrderId,
            )
            _logger.info('Created ecommerce sale order.')
        except Exception as e:
            # rollback because we tried to write to db
            request.env.cr.rollback()
            _logger.error('Failed to create ecommerce sale order.')
            _logger.error(str(e))
            response_body = {
                'errors': e,
                'sucess': False
            }
            return response_body

        products = order_data.products
        try:
            _logger.info('Creating ecommerce sale order lines.')
            create_sale_order_lines(
                request,
                products,
                order,
                _logger
            )
            _logger.info('Created ecommerce sale order lines.')
        except UserError as e:
            # rollback because we tried to write to db
            request.env.cr.rollback()
            _logger.error('Failed to create ecommerce sale order line.')
            _logger.error(str(e))
            response_body = {
                'errors': e,
                'success': False
            }
            return response_body

        try:
            _logger.info('Querying payment acquirer.')
            payment_aquirer_id = query_payment_acquirer_id(
                request=request,
                provider=DEFAULT_PAYMENT_PROVIDER_NAME,
                business_unit_id=business_unit.id,
            )
            _logger.info('Found payment acquirer.')

            _logger.info('Creating moto payment wizard.')
            stripe_payment_wizard = create_moto_stripe_payment_wizard(
                request,
                account_id,
                order_data.paymentId,
                business_unit.id,
                acquirer_id=payment_aquirer_id
            )
            _logger.info('Created moto payment wizard.')

            try:
                _logger.info('Retrieving payment intent.')
                stripe.api_key = stripe_payment_wizard.get_stripe_secret_key()
                payment_intent = retrieve_payment_intent(
                    stripe,
                    order_data.paymentId
                )
                _logger.info('Retrieved payment intent.')

                _logger.info('Attaching payment method to customer IN stripe.')
                attach_stripe_payment_method_to_customer(
                    stripe,
                    payment_intent
                )
                _logger.info('Attatched payment method to customer IN stripe.')

                _logger.info('Attaching payment method to customer IN Odoo.')
                create_moto_stripe_payment_token(
                    stripe_payment_wizard,
                    payment_intent,
                    account_id
                )
                _logger.info('Attatched payment method to customer IN odoo.')

                _logger.info('Creating payment.')
                update_moto_payment_wizard_w_order_data(
                    stripe_payment_wizard,
                    order,
                    ECOMM_PAYMENT_DESCRIPTION
                )
                fee = stripe_payment_wizard.get_transaction_fee()
                transaction_id = stripe_payment_wizard.create_done_transaction_record(fee)
                stripe_payment_wizard.write({'le_transaction_id': transaction_id})

                payment_id = stripe_payment_wizard.create_posted_payment_record()
                request.env['payment.transaction'].sudo().browse(transaction_id).write({'payment_id': payment_id})
                _logger.info('Created payment.')
            except stripe.error.InvalidRequestError as e:
                # rollback because we tried to write to db
                request.env.cr.rollback()
                _logger.error('Failed to create payment method.')
                _logger.error(str(e))
                response_body = {
                    'errors': e.error.message
                }
                return response_body
        except Exception as e:
            # rollback because we tried to write to db
            request.env.cr.rollback()
            _logger.error('Failed to create payment method.')
            _logger.error(str(e))
            # failed to create moto payment wizard
            response_body = {
                'errors': e
            }
            return response_body

        try:
            _logger.info('Creating order notes.')
            order_note_str = ''
            for note in order_data.notes:
                order_note_str += note + '<br>'
            order.message_post(body=order_note_str)
            _logger.info('Created order note.')
        except Exception as e:
            # rollback because we tried to write to db
            request.env.cr.rollback()
            _logger.error('Failed to log order note.')
            _logger.error(str(e))
            response_body = {
                'errors': e
            }
            return response_body

        try:
            _logger.info('Posting ecommerce order.')
            order.action_confirm()
            _logger.info('Posted ecommerce order.')

            _logger.info('Setting ecommerce fulfillment lines as waiting for client.')
            order.order_line.fulfillment_workflow_id.filtered_domain([("status", "=", "ready")]).status = "waiting_for_client"
            _logger.info('Set ecommerce fulfillment lines as waiting for client.')
        except Exception as e:
            # rollback because we tried to write to db
            request.env.cr.rollback()
            _logger.error('Failed to post the order.')
            _logger.error(str(e))
            response_body = {
                'errors': e
            }
            return response_body

        response_body = {
            'order_id': order.id,
            'order_name': order.name,
            'success': True,
        }
        end_time = time.time()  # End timing
        duration = end_time - start_time  # Calculate duration
        _logger.info(f"Created sale order in {duration} seconds.")
        return response_body
    
    @http.route(
        ['/cgs/orders/<string:external_order_id>'],
        auth="user",
        methods=['GET'],
        csrf=False
    )
    def get_sale_order(self, external_order_id):
        _logger.info('Querying sale order with ecommerce id: ' + external_order_id)
        sale_order_id = query_sale_order_by_external_id(
            request,
            external_order_id,
        )
        if sale_order_id != None:
            _logger.info('Found ecommerce order.')
            return json_response({
                'order_id': sale_order_id,
                'success': True,
            })
        _logger.info('Failed to retrieve order id for ecommerce order.')
        return json_response({
            'success': False
        })