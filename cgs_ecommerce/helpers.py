import json

from odoo.http import Response

from .constants import CGS_ADDRESS_TYPE, CGS_CONTACT_TYPE, \
CGS_ACCOUNT_TYPE, PRODUCT_TEMPLATE_NOT_FOUND_ERROR_MSG, PRODUCT_VARIANT_NOT_FOUND_ERROR_MSG, ROUTINE_FILING_SPEED, Contact, ProductData
from werkzeug.wrappers import Response
from odoo.exceptions import UserError
from decimal import Decimal
from logging import Logger
from datetime import date
from odoo.addons.cgs.const import (
    ENTITY_TYPE_ATTR_NAME,
    FILING_SPEED_ATTR_NAME,
    JURISDICTION_ATTR_NAME,
    JURISDICTION_TYPE_ATTR_NAME,
    SUB_JURISDICTION_ATTR_NAME,
)

PRODUCT_ATTR_MAPPING = {
    ENTITY_TYPE_ATTR_NAME: "entity_type",
    JURISDICTION_ATTR_NAME: "jurisdiction_name",
    FILING_SPEED_ATTR_NAME: "filing_speed_name",
    SUB_JURISDICTION_ATTR_NAME: "sub_jurisdiction_name",
    JURISDICTION_TYPE_ATTR_NAME: "jurisdiction_type_name",
}

##################################
# Order of Helpers:              #
#                                #
# Product Variant Pricing        #
# Account/Contact/Payment method #
# Order Related                  #
# Misc                           #
##################################

###################################
# Product Variant Pricing Helpers #
###################################
def get_currency_value_in_lowest_common_denomination(amount:float) -> int:
    amount_as_lcd_unrounded = amount * 100
    return int(round(amount_as_lcd_unrounded))

def get_product_variants_and_prices(request, product_names, pricelist_name, company_name):
    variant_data = []
    for product_name in product_names:
        product_variant_ids = get_product_variant_ids_from_template_and_company_name(
            request=request,
            product_name=product_name,
            company_name=company_name
        )

        if len(product_variant_ids) == 0:
            product_variant_ids = get_product_variant_ids_from_template_name(
                request=request,
                product_name=product_name,
            )

        for product_variant_id in product_variant_ids:
            product_variant = request.env['product.product'].sudo().browse(product_variant_id)

            cost_in_lowest_common_denomination = get_currency_value_in_lowest_common_denomination(
                product_variant.standard_price
            )

            pricelist_item_for_variant = get_pricelist_item_for_product_variant_and_pricelist(
                request=request,
                product_variant_id=product_variant_id,
                pricelist_name=pricelist_name
            )
            if len(pricelist_item_for_variant) > 0:
                service_fee_in_lowest_common_denomination = get_currency_value_in_lowest_common_denomination(
                    pricelist_item_for_variant.price_surcharge
                )

                variant = {
                    'product': product_name,
                    'stateCost': cost_in_lowest_common_denomination,
                    'tatDays': product_variant.tat,
                    'serviceFee': service_fee_in_lowest_common_denomination,
                    'totalPrice': cost_in_lowest_common_denomination + service_fee_in_lowest_common_denomination,
                    'fees': {}
                }
                if product_variant.filing_speed_name and product_variant.filing_speed_name != ROUTINE_FILING_SPEED:
                    # lookup routine variant
                    routine_variant_search_criteria = [
                        ('product_tmpl_id', '=', product_variant.product_tmpl_id.id),
                        ('filing_speed_name', '=', ROUTINE_FILING_SPEED),
                    ]

                    if product_variant.jurisdiction_name is not '':
                        routine_variant_search_criteria.append(
                            ('jurisdiction_name', '=', product_variant.jurisdiction_name)
                        )
                    
                    if product_variant.entity_type_name is not '':
                        routine_variant_search_criteria.append(
                            ('entity_type_name', '=', product_variant.entity_type_name)
                        )

                    routine_variant = request.env['product.product'].sudo().search(routine_variant_search_criteria)
                    routine_cost_in_lowest_common_denomination = get_currency_value_in_lowest_common_denomination(
                        routine_variant.standard_price
                    )
                    routine_variant_pricelist_item = get_pricelist_item_for_product_variant_and_pricelist(
                        product_variant_id=routine_variant.id,
                        pricelist_name=pricelist_name,
                        request=request
                    )
                    routine_service_fee_in_lowest_common_denomination = get_currency_value_in_lowest_common_denomination(
                        routine_variant_pricelist_item.price_surcharge
                    )

                    priority_and_expedite_fee = (cost_in_lowest_common_denomination - routine_cost_in_lowest_common_denomination) + \
                    (service_fee_in_lowest_common_denomination - routine_service_fee_in_lowest_common_denomination)
                    variant['fees']['priorityFee'] = priority_and_expedite_fee


                variant_attribute_values = {}
                if product_variant.jurisdiction_name is not '':
                    variant_attribute_values['jurisdiction'] = product_variant.jurisdiction_name
                
                if product_variant.entity_type_name is not '':
                    variant_attribute_values['entityType'] = product_variant.entity_type_name
                
                if product_variant.filing_speed_name:
                    variant_attribute_values['filingSpeed'] = product_variant.filing_speed_name
                
                variant['variantAttributeValues'] = variant_attribute_values

                variant_data.append(variant)

    return variant_data

def get_product_variant_ids_from_template_and_company_name(request, product_name, company_name):
    product_variant_ids = request.env['product.product'].sudo().search(
        [
            ('name', '=', product_name),
            ('company_id.name', '=', company_name)
        ]
    ).ids
    return product_variant_ids

def get_product_variant_ids_from_template_name(request, product_name):
    product_variant_ids = request.env['product.product'].sudo().search(
        [
            ('name', '=', product_name),
        ]
    ).ids
    return product_variant_ids

def get_pricelist_item_for_product_variant_and_pricelist(request, product_variant_id, pricelist_name):
    pricelist_item_for_variant = request.env['product.pricelist.item'].sudo().search(
        [
            ('product_id', '=', product_variant_id),
            ('applied_on', '=', '0_product_variant'),
            ('pricelist_id.name', '=', pricelist_name),
        ],
        limit=1
    )
    return pricelist_item_for_variant

def query_pricelist_by_name(request, pricelist_name):
    pricelist = request.env['product.pricelist'].sudo().search(
        [('name', '=', pricelist_name)],
        limit=1
    )
    return pricelist

def query_pricelist_items(request, company_id, limit, offset):
    pricelist_items = request.env['product.pricelist.item'].sudo().search(
        [
            ('company_id', '=', company_id)
        ],
        offset=offset,
        limit=limit
    )
    return pricelist_items

##########################################
# Account/Contact/Payment method Helpers #
##########################################
def query_account_by_name(request, name, email):
    account = request.env['res.partner'].sudo().search(
        [
            ('name', '=', name),
            ('cgs_type', '=', CGS_ACCOUNT_TYPE)
        ]
    )
    # handling cases where we can’t find a normal ecommerce account
    # but a legacy one exists with the an already-used email address.
    if len(account) == 0:
        account = request.env['res.partner'].sudo().search(
            [
                ('email', '=', email),
                ('cgs_type', '=', CGS_ACCOUNT_TYPE)
            ]
        )
    
    account = account[0] if len(account) > 1 else account
    return account

def create_account(
        request,
        name,
        email,
        size,
        business_unit_id,
        pricelist,
        account_manager_id
    ):
    # what do if account already exists?
    account = request.env['res.partner'].sudo().with_company(business_unit_id).create({
        'name': name,
        'size': size,
        'cgs_type': CGS_ACCOUNT_TYPE,
        'email': email,
        'company_id': business_unit_id,
        'user_id': account_manager_id,
        'property_product_pricelist': pricelist.id
        # need something regarding pricelist here
    })
    return account

def find_or_create_contacts(
        request,
        contacts:[Contact],
        business_unit_id,
        account_id=None
    ):
    ids = []
    for contact_data in contacts:
        contact = query_contact(
            request=request,
            first_name=contact_data.firstName,
            last_name=contact_data.lastName,
            email=contact_data.email,
            account_id=account_id,
            company_name=contact_data.companyName
        )
        if contact:
            contact_id = contact.id
        else:
            contact_id = create_contact(
                request=request,
                first_name=contact_data.firstName,
                last_name=contact_data.lastName,
                street=contact_data.addressLine1,
                street2=contact_data.addressLine2,
                city=contact_data.city,
                country_name=contact_data.country,
                country_code=contact_data.countryCode,
                region_name=contact_data.state,
                region_code=contact_data.stateCode,
                postal_code=contact_data.zip,
                account_id=account_id,
                business_unit_id=business_unit_id,
                company_name=contact_data.companyName,
            ).id
        ids.append(contact_id)
    return ids

def create_contact(
        request, 
        business_unit_id,
        account_id=None,
        first_name=None,
        last_name=None,
        company_name=None,
        email=None,
        phone=None,
        street=None,
        street2=None,
        postal_code=None,
        city=None,
        region_name=None,
        region_code=None,
        country_name=None,
        country_code=None,
        category_id=None,
        is_company=False,
    ):

    params = compose_contact_data(
        request=request,
        account_id=account_id,
        first_name=first_name,
        last_name=last_name,
        email=email,
        phone=phone,
        street=street,
        street2=street2,
        postal_code=postal_code,
        city=city,
        region_name=region_name,
        region_code=region_code,
        country_name=country_name,
        country_code=country_code,
        category_id=category_id,
        is_company=is_company,
        company_name=company_name,
        business_unit_id=business_unit_id,
    )

    contact = request.env['res.partner'].sudo().create(params)

    return contact

def compose_contact_data(
        request,
        account_id,
        first_name,
        last_name,
        email,
        phone,
        street,
        street2,
        postal_code,
        city,
        region_name,
        region_code,
        country_name,
        country_code,
        category_id,
        is_company,
        company_name,
        business_unit_id,
    ):
    if first_name and last_name:
        name = first_name + ' ' + last_name
    elif company_name:
        name = company_name
    else:
        raise UserError('No valid name set passed in.')
    

    params = {
        'cgs_type': CGS_CONTACT_TYPE,
        'name': name,
        'is_company': is_company,
        'company_id': business_unit_id,
    }

    if account_id:
        params['parent_id'] = account_id
    if first_name:
        params['first_name'] = first_name
    if last_name:
        params['last_name'] = last_name
    if email:
        params['email'] = email
    if category_id:
        params['category_id'] = [category_id]
    if street:
        params['street'] = street
    if street2:
        params['street2'] = street2
    if postal_code:
        params['zip'] = postal_code
    if city:
        params['city'] = city
    if country_code:
        country = request.env['res.country'].sudo().search(
            [('code', '=', country_code)]
        )
        if not country:
            region = request.env['res.country'].sudo().create({
                'name': country_name,
                'code': country_code
            })
        params['country_id'] = country.id
        if region_code:
            region = request.env['res.country.state'].sudo().search(
                [
                    ('country_id', '=', country.id),
                    '|', ('code', '=', region_code),
                    ('name', '=', region_name)
                ]
            )
            if not region:
                region = request.env['res.country.state'].sudo().create({
                    'country_id': country.id,
                    'name': region_name,
                    'code': region_code
                })
                #raise UserError('No region with name ' + region_name + ' for country ' + country_name)
            params['state_id'] = region.id
    if phone:
        params['phone'] = phone
    return params

def query_contact(request, first_name, last_name, account_id=None, email=None, category_id=None, company_name=None, phone=None):
    criteria = [
            ('cgs_type', '=', CGS_CONTACT_TYPE)
        ]
    if account_id:
        criteria.append(('parent_id', '=', account_id))
    if email:
        # need case where not all lower case too. this or that...
        criteria.append(('email', 'ilike', email))
    else:
        if first_name and last_name:
            criteria.append(('first_name', '=', first_name))
            criteria.append(('last_name', '=', last_name))
        elif company_name:
            criteria.append(('name', '=', company_name))

    if category_id:
        criteria.append(('category_id', '=', category_id))

    if phone:
        criteria.append(('phone', '=', phone))


    contact = request.env['res.partner'].sudo().search(
        criteria,
        limit=1
    )
    return contact

def update_contact(request, found_contact, business_unit_id, contact_data:Contact, account_id, category_id=None, is_company=False):
    params = compose_contact_data(
        request=request,
        account_id=account_id,
        first_name=contact_data.firstName,
        last_name=contact_data.lastName,
        email=contact_data.email,
        phone=contact_data.phone,
        street=contact_data.addressLine1,
        street2=contact_data.addressLine2,
        postal_code=contact_data.zip,
        city=contact_data.city,
        region_name=contact_data.state,
        region_code=contact_data.stateCode,
        country_name=contact_data.country,
        country_code=contact_data.countryCode,
        category_id=category_id,
        is_company=is_company,
        company_name=contact_data.companyName,
        business_unit_id=business_unit_id,
    )
    found_contact.write(params)

def browse_res_partner(request, contact_id):
    contact = request.env['res.partner'].sudo().browse(contact_id)
    return contact

def query_payment_acquirer_id(request, provider, business_unit_id):
    acquirer = request.env['payment.acquirer'].sudo().search(
        [
            ('provider', '=', provider),
            ('company_id', '=', business_unit_id)
        ],
        limit=1
    )
    return acquirer.id

def create_moto_stripe_payment_wizard(
        request,
        account_id,
        payment_intent_id,
        business_unit_id,
        acquirer_id
    ):
    stripe_payment_wizard = request.env['payment.stripe'].sudo().create({
        'le_partner_id': account_id,
        'le_intent_id': payment_intent_id,
        'le_use_existing_card': False,
        # want to save details
        'le_save_details': True,
        'company_id': business_unit_id,
        'le_payment_acquirer_id': acquirer_id,
    })
    return stripe_payment_wizard

def retrieve_payment_intent(stripe, payment_intent_id):
    payment_intent = stripe.PaymentIntent.retrieve(
        payment_intent_id,
    )
    return payment_intent

def attach_stripe_payment_method_to_customer(stripe, payment_intent):
    stripe.PaymentMethod.attach(
        payment_intent.payment_method,
        customer=payment_intent.customer
    )

def create_moto_stripe_payment_token(stripe_payment_wizard, payment_intent, account_id):
    # we need to set the following to call create_payment_token
    stripe_payment_wizard.le_payment_method_ref = payment_intent['payment_method']
    stripe_payment_wizard.le_customer_ref = payment_intent['customer']
    # currently using account, might want to use invoice contact (!)
    stripe_payment_wizard.le_card_holder_partner_id = account_id

    stripe_payment_wizard.create_payment_token()


#########################
# Order Related helpers #
#########################
def query_cgs_filing_info_resource(request, order_id):
    cgs_filing_info_for_order = request.env['cgs.filing.info'].sudo().search(
        [
            ('order_id', '=', order_id),
        ],
        limit=1
    )
    return cgs_filing_info_for_order

def query_company(request, company_name):
    company = request.env['res.company'].sudo().search(
        [
            ('name', '=', company_name),
        ],
        limit=1
    )
    return company

def query_company_pricelists(request, company_id):
    pricelists = request.env['product.pricelist'].sudo().search(
        [
            ('company_id', '=', company_id),
        ]
    )
    return pricelists

def create_sale_order(
        request, 
        pricelist_id,
        account_contact_id,
        delivery_contact_id,
        invoice_contact_id,
        entity_name,
        account_id,
        entity_id,
        company_id,
        account_manager_id,
        external_order_id,
    ):
    sale_order = request.env['sale.order'].sudo().create({
        'pricelist_id': pricelist_id,
        'partner_shipping_ids': [delivery_contact_id],
        'partner_invoice_ids': [invoice_contact_id],
        'ro_entity_name': entity_name,
        'partner_id': account_contact_id,
        'entity_id': entity_id,
        'ordered_for_id': account_id,
        'company_id': company_id,
        'waiting_for_ecommerce': True,
        'user_id': account_manager_id,
        'external_order_id': external_order_id,
    })
    return sale_order

def query_sale_order_by_external_id (request, external_id):
    sale_order = request.env['sale.order'].sudo().search(
        [('external_order_id', '=', external_id)],
        limit=1
    )
    if len(sale_order) > 0:
        return sale_order.id
    return None

def create_sale_order_lines(request, products, order, _logger:Logger):
    for product in products:
        create_sale_order_line(request, order, product, _logger)


def create_sale_order_line(request, order, order_line_data:ProductData, _logger:Logger):
        # query for product variant from attribute values.
        # get_record_name_by_xml_id cant be called from request.env context.
        product_template = request.env.ref(
            order_line_data.product_template_external_id
        )
        if product_template:
            attributeValuesByType = order_line_data.productAttributes
            variant = query_product_variant(request, product_template, attributeValuesByType)
            
            if variant:
                currency_id = order.currency_id
                sale_order_line = request.env['sale.order.line'].sudo().with_company(order.company_id.id).create({
                    'product_id': variant.id,
                    'product_uom_qty': order_line_data.quantity,
                    'order_id': order.id,
                    'price_editable': True,
                    'price_subtotal': convert_int_currency_val_to_normal_numeration(
                        currency_id, order_line_data.total_price
                    ),
                    'price_total': convert_int_currency_val_to_normal_numeration(
                        currency_id, order_line_data.total_price
                    ),
                    'price_unit': convert_int_currency_val_to_normal_numeration(
                        currency_id, order_line_data.state_cost + order_line_data.service_fee,
                    ),
                    'base_cost': convert_int_currency_val_to_normal_numeration(
                        currency_id, order_line_data.state_cost,
                    ),
                    'service_fee': convert_int_currency_val_to_normal_numeration(
                        currency_id, order_line_data.service_fee,
                    )
                })
            else:
                raise UserError(PRODUCT_VARIANT_NOT_FOUND_ERROR_MSG + ' ' + order_line_data.name)
        else:
            raise UserError(PRODUCT_TEMPLATE_NOT_FOUND_ERROR_MSG + ' ' + order_line_data.name)

def convert_monetary_field_to_integer(currency, field):
    decimal_places = currency.decimal_places
    return int(field * 10 ** decimal_places)

# convert cents (int) to cringe dollars
def convert_int_currency_val_to_normal_numeration (currency, lcd_amount):
    decimal_places = currency.decimal_places
    return Decimal(lcd_amount) / (10 ** decimal_places)

def query_product_variant(request, product_template, attributeValuesByType):
    kwargs = {'product_name': product_template.name}
    if attributeValuesByType:
        for attribute_name, attribute_value_name in attributeValuesByType.items():
            if attribute_name in PRODUCT_ATTR_MAPPING:
                kwargs[PRODUCT_ATTR_MAPPING[attribute_name]] = attribute_value_name
    return request.env['sale.order'].sudo()._get_product(**kwargs)
        
def query_entity(request, entity_name, account_id, jurisdiction, state_file_number=None):

    # Initialize the search parameters with account ID.
    entity_search_params = [
        ('account_id.id', '=', account_id),
    ]

    # If state file number is provided, query the "cgs.entity.unit" model.
    if state_file_number:
        entity_search_params.append(('state_file_number', '=', state_file_number))
        entity_search_params.append(('jurisdiction_id', '=', jurisdiction))
        unit = request.env['cgs.entity.unit'].sudo().search(entity_search_params)
        # Retrieve the corresponding entity from the entity_id field.
        entity = unit.entity_id if unit else None

    if state_file_number is None or entity is None:
        # If only entity name is provided, query the "cgs.entity" model.
        entity_search_params = [
            ('account_id.id', '=', account_id),
            ('name', '=', entity_name),
        ]
        entity = request.env['cgs.entity'].sudo().search(entity_search_params)

    return entity

def create_entity(
        request,
        entity_name,
        entity_type,
        account_id,
        business_unit_id
    ):
    entity = request.env['cgs.entity'].sudo().create({
        'name': entity_name,
        'account_id': account_id,
        'entity_type': entity_type,
        'notes': '',
    })
    return entity

def create_entity_address(request, entity_address_data, account_id, business_unit_id):
    state_id = query_state(request, entity_address_data.state).id
    country_id = query_country(request, entity_address_data.country).id
    address = request.env['res.partner'].sudo().create({
        'cgs_type': CGS_ADDRESS_TYPE,
        'street': entity_address_data.addressLine1,
        'street2': entity_address_data.addressLine2,
        'city': entity_address_data.city,
        'state_id': state_id,
        'country_id': country_id,
        'parent_id': account_id,
        'zip': entity_address_data.zip,
        'name':'',
        'company_id': business_unit_id,
    })
    return address

def query_for_existing_ownership_class(
        request,
        ownership_class_name,
        entity_id
    ):
    ownership_class = request.env['cgs.entity.ownership.classification'].sudo().search(
        [
            ('name', '=', ownership_class_name),
            ('entity_id.id', '=', entity_id)
        ]
    )
    return ownership_class


def create_ownership_class(
        request,
        ownership_class_name,
        entity_id,
        par_value,
        authorized_shares_count,
        issued_shares_count,
    ):
    entity_ownership_model = request.env['cgs.entity.ownership.classification']

    new_classification = entity_ownership_model.sudo().create({
        'entity_id': entity_id,
        'name': ownership_class_name,
        'par_value': par_value,
        'units_shares_authorized': authorized_shares_count,
        'units_shares_issued': issued_shares_count
    })
    return new_classification.id

def create_entity_ownership(
        request,
        entity_id,
        owners_contact_data:[Contact],
        ownership_class_name,
        business_unit_id,
        par_value,
        authorized_shares_count,
        issued_shares_count,
        account_id,
    ):
    
    ownership_class = query_for_existing_ownership_class(
        request=request,
        ownership_class_name=ownership_class_name,
        entity_id=entity_id
    )

    if ownership_class:
        ownership_class_id = ownership_class.id
    else:
        ownership_class_id = create_ownership_class(
            request=request,
            ownership_class_name=ownership_class_name,
            entity_id=entity_id,
            par_value=par_value,
            authorized_shares_count=authorized_shares_count,
            issued_shares_count=issued_shares_count
        )

    for owner_contact_data in owners_contact_data:
        owner_contact = create_contact(
            request=request,
            business_unit_id=business_unit_id,
            first_name=owner_contact_data.firstName,
            last_name=owner_contact_data.lastName,
            company_name=owner_contact_data.companyName,
            street=owner_contact_data.addressLine1,
            street2=owner_contact_data.addressLine2,
            city=owner_contact_data.city,
            region_name=owner_contact_data.state,
            region_code=owner_contact_data.stateCode,
            postal_code=owner_contact_data.zip,
            country_name=owner_contact_data.country,
            country_code=owner_contact_data.countryCode,
            account_id=account_id,
        )
        owner_contact.write({
            'cgs_type': 'owner'
        })


        today_date_string = date.today().isoformat()
        if owner_contact_data.firstName is not None:
            owner_type = 'person'
        else:
            owner_type = 'company'

        request.env['cgs.entity.ownership'].sudo().create({
            'entity_id': entity_id,
            'classification_id': ownership_class_id,
            'owner_id': owner_contact.id,
            'date_issued': today_date_string,
            'percentage': owner_contact_data.ownershipPercent,
            'owner_type': owner_type
        })


# why did odoo go with states and not regions ?
def query_state(request, name):
    state = request.env['res.country.state'].sudo().search(
        [
            ('name', '=', name),
        ]
    )
    return state

def query_country(request, name):
    country = request.env['res.country'].sudo().search(
        [
            ('name', '=', name),
        ]
    )
    return country

def update_moto_payment_wizard_w_order_data(
        moto_payment_wizard,
        order,
        payment_description
    ):
    moto_payment_wizard.le_amount = order.amount_total
    moto_payment_wizard.le_partner_id = order.partner_id.id
    moto_payment_wizard.le_street = order.partner_id.street
    moto_payment_wizard.le_postcode = order.partner_id.zip
    moto_payment_wizard.le_manual_name_on_card = order.partner_id.name
    moto_payment_wizard.le_email = order.partner_id.email
    moto_payment_wizard.le_mobile = order.partner_id.mobile
    moto_payment_wizard.le_sale_id = order.id
    moto_payment_wizard.currency_id = order.currency_id.id
    moto_payment_wizard.le_form_validated = True
    moto_payment_wizard.le_description = payment_description

################
# Misc Helpers #
################
def json_response(response_body={}, status=200):
    response = Response(
        json.dumps(response_body),
        status=status,
        headers={'Content-Type': 'application/json'},
    )
    return response

def query_res_partner_category(request, category_name):
    categories = request.env['res.partner.category'].sudo().search([
        ('name', '=', category_name)
    ])
    category = categories and categories[0] or False
    return category

def reconcile_payment_with_invoice(first_invoice, payment):
    domain = [
        ('parent_state', '=', 'posted'),
        ('account_internal_type', 'in', ('receivable', 'payable')),
        ('reconciled', '=', False),
    ]
    payment_lines = payment.line_ids.filtered_domain(domain)
    for account in payment_lines.account_id:
        (payment_lines + first_invoice.line_ids).filtered_domain([('account_id', '=', account.id), ('reconciled', '=', False)])\
            .reconcile()

def create_governance_relations(
        request,
        partner_ids,
        order_id,
        company_id,
        entity_id,
        appointment_type,
        title=""
    ):
    for partner_id in partner_ids:
        create_governance_relation(
            request=request,
            order_id=order_id,
            partner_id=partner_id,
            company_id=company_id,
            entity_id=entity_id,
            appointment_type=appointment_type,
            title=title
        )

def create_governance_relation(
        request,
        order_id,
        partner_id,
        company_id,
        entity_id,
        appointment_type,
        title=""
    ):
    governance_id = request.env['cgs.entity.governance'].sudo().create({
        'partner_id': partner_id,
        'order_id': order_id,
        'company_id': company_id,
        'entity_id': entity_id,
        'appointment_type': appointment_type,
        'title': title
    })
    return governance_id

def extract_pricing_and_product_data_from_pricelists(request, offset, limit, company_id):
    pricelist_rules = []
    items = query_pricelist_items(
        request=request,
        company_id=company_id,
        limit=limit,
        offset=offset
    )
    for item in items:
        variant_and_price_data = extract_pricelist_rule_data(request, item)
        pricelist_rules.append(variant_and_price_data)
            
    return pricelist_rules

def extract_pricelist_rule_data(request, item):
    service_fee_lcd = get_currency_value_in_lowest_common_denomination(
                item.price_surcharge
            )
    variant_and_price_data = {
        'pricelistName': item.pricelist_id.name,
        'pricelistId': item.pricelist_id.id,
        'serviceFee': service_fee_lcd,
        'fees': {},
        'discountAmount': item.price_discount, # percentage always ?
        'appliedOn': item.applied_on,
    }

    if len(item.base_pricelist_id) > 0:
        variant_and_price_data['basePricelistId'] = item.base_pricelist_id.id

    if hasattr(item, 'price_fixed'):
        variant_and_price_data['fixedTotalPrice'] = get_currency_value_in_lowest_common_denomination(item.price_fixed) # takes precedence?

    if len(item.product_tmpl_id) > 0:
        variant_and_price_data['product'] = item.product_tmpl_id.name
        variant_and_price_data['product_template_external_id'] = item.product_tmpl_id.get_external_id()[item.product_tmpl_id.id]

    # want product information related to pricelist item if applicable
    if len(item.product_id) > 0:
        product_variant = product_variant = request.env['product.product'].sudo().browse(item.product_id.id)
        state_cost_lcd = get_currency_value_in_lowest_common_denomination(
                    product_variant.standard_price
                )

        variant_attribute_values = {}
        if product_variant.jurisdiction_name is not '':
            variant_attribute_values['jurisdiction'] = product_variant.jurisdiction_name
        if product_variant.entity_type_name is not '':
            variant_attribute_values['entityType'] = product_variant.entity_type_name
        if product_variant.filing_speed_name:
            variant_attribute_values['filingSpeed'] = product_variant.filing_speed_name
        variant_and_price_data['variantAttributeValues'] = variant_attribute_values

        variant_and_price_data['stateCost'] = state_cost_lcd
        variant_and_price_data['product'] = product_variant.name
        variant_and_price_data['product_template_external_id'] = product_variant.product_tmpl_id.get_external_id()[product_variant.product_tmpl_id.id]
        variant_and_price_data['tatDays'] = product_variant.tat

                
        if product_variant.filing_speed_name and product_variant.filing_speed_name != ROUTINE_FILING_SPEED:
                    # lookup routine variant
            routine_variant_search_criteria = [
                        ('product_tmpl_id', '=', product_variant.product_tmpl_id.id),
                        ('filing_speed_name', '=', ROUTINE_FILING_SPEED),
                    ]
            if product_variant.jurisdiction_name is not '':
                routine_variant_search_criteria.append(
                            ('jurisdiction_name', '=', product_variant.jurisdiction_name)
                        )
            if product_variant.entity_type_name is not '':
                routine_variant_search_criteria.append(
                            ('entity_type_name', '=', product_variant.entity_type_name)
                        )
            routine_variant = request.env['product.product'].sudo().search(routine_variant_search_criteria)
                    
            if routine_variant:
                routine_state_cost = get_currency_value_in_lowest_common_denomination(
                            routine_variant.standard_price
                        )
                routine_variant_pricelist_item = get_pricelist_item_for_product_variant_and_pricelist(
                            product_variant_id=routine_variant.id,
                            pricelist_name=item.pricelist_id.name,
                            request=request
                        )
                routine_service_fee_in_lowest_common_denomination = get_currency_value_in_lowest_common_denomination(
                            routine_variant_pricelist_item.price_surcharge
                        )

                        # we're calculating the difference in cost between the routine variant and the expedited variant.
                priority_and_expedite_fee = (state_cost_lcd - routine_state_cost) + \
                        (service_fee_lcd - routine_service_fee_in_lowest_common_denomination)
                variant_and_price_data['fees']['priorityFee'] = priority_and_expedite_fee
    return variant_and_price_data

def query_user_id_by_email(request, email):
    user = request.env['res.users'].sudo().search([('login', '=', email)], limit=1)
    if user:
        return user.id
    else:
        raise "No account manager found!"