import json
import logging
from datetime import datetime

from odoo import models
from odoo.addons.cgs.const import PRODUCT_ID_QUALIFICATION, PRODUCT_ID_COGS, \
    PRODUCT_NAME_RA, PRODUCT_NAME_AR_OPT_IN
from odoo.addons.cgs_partner_integration.const import CONTACT_TYPE_ACCOUNT, SIZE, \
    STATES, SERVICE_LEVELS, FILING_TYPE, COMPANY, CONTACT_TYPE_PRINCIPAL, \
    CONTACT_TYPE_MAILING, ADD_ON_OA, SSN, ANCILLARY_JURISDICTION_DATA, COUNTY, \
    ADD_ON_IR, FISCAL_YEAR, TAX_CONTACT, TAX, PRODUCT_TYPES, \
    ADD_ON_EIN, ADD_ON_SCORP, ADD_ON_KIT, CONTACT_TYPE_PRIMARY, \
    ENTITY_TYPE, LIABILITY_SELECTION, CONTACT_TYPE_OWNERSHIP

_logger = logging.getLogger(__name__)

class CgsPartner(models.Model):
    _name = "cgs.partner"
    _description = "cgs partners api integration"
    _inherit = ['cgs.filing.service']

    def create_resource(self, data, company_id, account_manager_id, parent_account_id):
        self = self.with_company(company_id)
        account_manager = self.env['res.users'].search([('id', '=', account_manager_id)])
        default_company = self.env['res.company'].search([('id', '=', company_id)])

        # Create account if it doesn't exist
        account = self.env['res.partner'].search([('id', '=', parent_account_id)])
        new_account = self.create_account(data, default_company, account_manager, account)
        # Create contact for account
        primary_contact = self.create_contact(data, new_account, default_company, account_manager)
        # Create Entity
        entity = self.create_entity(data, default_company, new_account, account, primary_contact)
        # Create Order
        order = self.create_order(data, default_company, new_account, entity, account_manager, account)
        # Create Governance
        self.create_governance(data['entity']['contacts'], order, default_company, new_account)
        # Create Stocks
        self.create_stocks(data['entity'], entity, default_company, new_account)

        return order

    def create_account(self, data, default_company, account_manager, parent_account):
        contact = False
        account_contact = None
        primary_contact = None
        account = None
        existing_account_found = False

        for orderContact in data["orderContact"]:
            if orderContact['contactType'] == CONTACT_TYPE_ACCOUNT:
                account_contact = orderContact
            if orderContact['contactType'] == CONTACT_TYPE_PRIMARY:
                primary_contact = orderContact

        if account_contact and primary_contact:
            account = self.env['res.partner'].search(
                [('email', '=', account_contact['emailAddress']),
                 ('cgs_type', '=', 'account'), ('parent_id', '=', parent_account.id)])
            if account:
                existing_account_found = True
                _logger.info(f"Account with id {account.id} used")
            else:
                primary = self.env['res.partner'].search([('email', '=', account_contact['emailAddress']),
                                                          ('cgs_type', '=', 'contact'),
                                                          ('category_id.name', 'ilike', 'primary'),
                                                          ('parent_id.parent_id', '=', parent_account.id)])
                if primary:
                    account = primary.parent_id
                    existing_account_found = True
                    _logger.info(f"Account with id {account.id} used")
                else:
                    primary = self.env['res.partner'].search([('email', '=', primary_contact['emailAddress']),
                                                              ('cgs_type', '=', 'contact'),
                                                              ('category_id.name', 'ilike', 'primary'),
                                                              ('parent_id.parent_id', '=', parent_account.id)])
                    if primary:
                        account = primary.parent_id
                        existing_account_found = True
                        _logger.info(f"Account with id {account.id} used")
                    else:
                        contact = account_contact

        if not account_contact and primary_contact:
            account = self.env['res.partner'].search(
                [('email', '=', primary_contact['emailAddress']), ('cgs_type', '=', 'account'), ('parent_id', '=', parent_account.id)])
            if account:
                existing_account_found = True
                _logger.info(f"Account with id {account.id} used")
            else:
                primary = self.env['res.partner'].search([('email', '=', primary_contact['emailAddress']),
                                                          ('cgs_type', '=', 'contact'),
                                                          ('category_id.name', 'ilike', 'primary'),
                                                          ('parent_id.parent_id', '=', parent_account.id)])
                if primary:
                    account = primary.parent_id
                    existing_account_found = True
                    _logger.info(f"Account with id {account.id} used")
                else:
                    contact = primary_contact

        if not existing_account_found:
            is_company = False
            if contact['type'] == COMPANY:
                is_company = True
                name = contact['companyName']
            else:
                name = contact['firstName']
                if 'middleName' in contact and contact['middleName'] != '':
                    name += ' ' + contact['middleName']
                if 'lastName' in contact and contact['lastName'] != '':
                    name += ' ' + contact['lastName']
            country = self.env['res.country'].search(
                [('code', '=', contact['country'] if 'country' in contact else "")], limit=1)
            state = self.env['res.country.state'].search(
                [('code', '=', contact['state'] if 'state' in contact else ""), ('country_id', '=', country.id)])
            account = self.env['res.partner'].with_company(default_company['id']).with_context(_partners_skip_fields_sync=True).create({
                'parent_id': parent_account.id,
                'name': name,
                'street': contact['address1'] if 'address1' in contact else "",
                'street2': contact['address2'] if 'address2' in contact else "",
                'city': contact['city'] if 'city' in contact else "",
                'state_id': state.id,
                'zip': contact['zip'] if 'zip' in contact else "",
                'country_id': country.id,
                'cgs_type': "account",
                'company_id': default_company['id'],
                'size': SIZE,
                'user_id': account_manager.id,
                'function': contact['title'] if 'title' in contact else "",
                'externalPartnerAccountId': data['partnerAccountId'] if 'partnerAccountId' in data else "",
                'is_company': is_company,
                'email': contact["emailAddress"] if 'emailAddress' in contact else "",
                'property_product_pricelist': parent_account.property_product_pricelist.id
            })
            account.write({
                'display_name': account.name
            })
            _logger.info(f"Account created with id {account.id}")

        return account

    def create_contact(self, data, account, default_company, account_manager):
        primary = None
        for contact in data["orderContact"]:
            is_company = False
            if contact['contactType'] != CONTACT_TYPE_ACCOUNT:
                country = self.env['res.country'].search([('code', '=', contact['country'] if 'country' in contact else "")], limit=1)
                category_name = contact['contactType'][0] + contact['contactType'][1:].lower()
                find_category = self.env['res.partner.category'].search([('name', '=', category_name)], limit=1)
                if not find_category:
                    category = self.env['res.partner.category'].create({
                            'name': category_name
                    })
                else:
                    category = find_category
                if contact['type'] == COMPANY:
                    is_company = True
                    name = contact['companyName']
                else:
                    name = contact['firstName']
                    if 'middleName' in contact and contact['middleName'] != '':
                        name += ' ' + contact['middleName']
                    if 'lastName' in contact and contact['lastName'] != '':
                        name += ' ' + contact['lastName']
                state = self.env['res.country.state'].search(
                    [('code', '=', contact['state'] if 'state' in contact else ""), ('country_id', '=', country.id)])
                account_contact = self.env['res.partner'].search(
                    [('parent_id', '=', account.id), ('email', '=', contact['emailAddress']),
                     ('cgs_type', '=', 'contact')])
                if account_contact:
                    _logger.info(f"Partner already exists with id {account_contact.id}")
                else:
                    account_contact = self.env['res.partner'].with_context(_partners_skip_fields_sync=True).create({
                        'parent_id': account.id,
                        'email': contact["emailAddress"] if 'emailAddress' in contact else "",
                        'cgs_type': "contact",
                        'name': name,
                        'category_id': category,
                        'company_id': default_company['id'],
                        'street': contact['address1'] if 'address1' in contact else "",
                        'street2': contact['address2'] if 'address2' in contact else "",
                        'city': contact['city'] if 'city' in contact else "",
                        'state_id': state.id,
                        'zip': contact['zip'] if 'zip' in contact else "",
                        'country_id': country.id,
                        'user_id': account_manager.id,
                        'phone': contact['phoneNumber'] if 'phoneNumber' in contact else "",
                        'function': contact['title'] if 'title' in contact else "",
                        'first_name': contact['firstName'] if 'firstName' in contact else "",
                        'last_name': contact['lastName'] if 'lastName' in contact else "",
                        'is_company': is_company
                    })
                    account_contact.write({
                        'display_name': account_contact.name,
                    })
                    _logger.info(f"Primary contact created with id {account_contact.id}")
                if category_name.lower() == 'primary':
                    primary = account_contact
        return primary

    def create_entity(self, data, default_company, account, parent_account, primary_contact):
        entity_data = data['entity']
        principal_address = None
        mailing_address = None
        tax_partner = None
        responsible_party = None
        cpu_entity_id = entity_data['cpuEntityID'] if 'cpuEntityID' in entity_data else None
        entity_country_code = 'US'

        for business_address_data in data['entity']['ppoBusinessAddress']:
            address = self.create_business_address(business_address_data, entity_data, default_company, account)
            if business_address_data['type'] == CONTACT_TYPE_PRINCIPAL:
                principal_address = address
                entity_country_code = business_address_data['country']
            if business_address_data['type'] == CONTACT_TYPE_MAILING:
                mailing_address = address
        if TAX_CONTACT in entity_data:
            tax_data = entity_data[TAX_CONTACT]
            tax_partner = self.process_contact(tax_data, default_company, account)
            responsible_party = tax_partner
        tax_category = self.env.ref("cgs.tax")
        ein_category = self.env.ref("cgs.ein")

        if tax_partner and tax_category not in tax_partner.category_id:
            tax_partner.category_id += tax_category
        if responsible_party and ein_category not in responsible_party.category_id:
            responsible_party.category_id += ein_category

        entity = None
        if cpu_entity_id:
            entity = self.env['cgs.entity'].search(
                [('id', '=', cpu_entity_id), ('account_id', '=', account.id)])
        if not entity:
            entity = self.env['cgs.entity'].search(
                [('name', '=', entity_data['entityName']), ('entity_type', '=', ENTITY_TYPE[entity_data['entityType']] if 'entityType' in entity_data else ""),
                 ('account_id.parent_id', '=', parent_account.id), ('company_id', '=', default_company.id),
                 ('account_id', '=', account.id)])
        domestic_state = entity_data['jurisdiction']
        if entity_data['filingType'] == 'FOREIGN' and not data['productType'] == PRODUCT_ID_QUALIFICATION:
            domestic_state = entity_data.get('domestic_jurisdiction', None)


        domestic_jurisdiction = self.env['res.country.state'].search([
            ('code', '=', domestic_state), ('country_id.code', '=', entity_country_code)])
        unit_id_with_existing_file_number = None
        if 'stateFileNumber' in entity_data:
            unit_id_with_existing_file_number = self.env['cgs.entity.unit'].search(
                [('jurisdiction_id', '=', domestic_jurisdiction.id),
                 ('account_id', '=', account.id),
                 ('state_file_number', '=', entity_data['stateFileNumber'])])
        if unit_id_with_existing_file_number:
            entity = unit_id_with_existing_file_number.entity_id
            _logger.info(f"Found entity unit with same file number, existing entity with id {entity.id} used")
        elif not entity:
            country = self.env['res.country'].search([('code', '=', 'US')], limit=1)
            domestic_jurisdiction = self.env['res.country.state'].search([
                ('code', '=', domestic_state), ('country_id', '=', country.id)])
            ssn = ""
            if ANCILLARY_JURISDICTION_DATA in data:
                for jurisdiction_data in data['ancillaryJurisdictionData']:
                    if SSN in jurisdiction_data['data'][0]:
                        ssn = jurisdiction_data['data'][0]['ssn']

            fiscal_year = entity_data.get('fiscalYear', False) or FISCAL_YEAR
            fiscal_year_end_month = str(fiscal_year.split("/")[0]).zfill(2)
            fiscal_year_end_day = str(fiscal_year.split("/")[1]).zfill(2)
            email_address = ""
            for contact in data["orderContact"]:
                if contact['contactType'] == CONTACT_TYPE_PRIMARY:
                    if 'emailAddress' in contact:
                        email_address = contact['emailAddress']
            entity = self.env['cgs.entity'].create({
                'account_id': account['id'],
                'name': entity_data['entityName'] if 'entityName' in entity_data else "",
                'entity_type': ENTITY_TYPE[entity_data['entityType']] if 'entityType' in entity_data else "",
                'email_address': email_address,
                'principal_address': principal_address.id,
                'mailing_address': mailing_address.id,
                'tax_contact_id': tax_partner.id if tax_partner else None,
                'business_activity': entity_data['principleBusinessActivity'] if 'principleBusinessActivity' in entity_data else "",
                'management_structure': entity_data['structureType'].lower() if 'structureType' in entity_data else "",
                'externalPartnerEntityId': entity_data['partnerEntityId'] if 'partnerEntityId' in entity_data else "",
                'ssn': ssn,
                'domestic_jurisdiction_id': domestic_jurisdiction.id,
                'responsible_party_contact_id': responsible_party.id if responsible_party else None,
                'fiscal_year_end_month': fiscal_year_end_month,
                'fiscal_year_end_day':fiscal_year_end_day,
            })

            _logger.info(f"Entity created with id {entity.id}")
        else:
            _logger.info(f"Entity already exists with id {entity.id}")

        exist_domestic = bool(domestic_jurisdiction and entity.unit_ids.filtered_domain([('jurisdiction_id', '=', domestic_jurisdiction.id)]))
        if not exist_domestic and domestic_state and not unit_id_with_existing_file_number and entity_data['filingType'] == 'FOREIGN' and not data['productType'] == PRODUCT_ID_QUALIFICATION: 
            entity._create_entity_unit(domestic_jurisdiction.id)

        if data['entity'].get("ein"):
            entity.write({'fein': data['entity']['ein']})
        return entity

    def create_order(self, data, default_company, account, entity, account_manager, parent_account):
        delivery_contact_ids = self.env['res.partner'].search([('parent_id', '=', account['id']), ('cgs_type', '=', 'contact'),
                                                               ('category_id', '=',
                                                                self.env['res.partner.category'].search(
                                                                    [('name', '=', 'Primary')], limit=1)['name'])],
                                                              limit=1
                                                              )
        invoice_contact_ids = self.env['res.partner'].search([('parent_id', '=', parent_account.id),
                                                              ('cgs_type', '=', 'contact'),
                                                              ('category_id', '=',
                                                               self.env['res.partner.category'].search(
                                                                   [('name', '=', 'Primary')], limit=1)['name'])],
                                                            limit=1)
        # Process expected by date
        expected_date = None
        if 'orderExpectedCompletionDate' in data:
            expected_date = datetime.strptime(data['orderExpectedCompletionDate'], "%Y-%m-%d")
        order_values = {
            # 'partner_id': parent_account.id,
            'partner_id': invoice_contact_ids.id,
            'ordered_for_id': account.id,
            'partner_invoice_ids': invoice_contact_ids.ids,
            'partner_shipping_ids': delivery_contact_ids.ids,
            'partner_invoice_id': invoice_contact_ids.id,
            'partner_shipping_id': invoice_contact_ids.id,
            'entity_id': entity.id,
            'subscription_start_type': "jurisdiction_default",
            'subscription_start_date': False,
            'subscription_end_type': "anniversary",
            'subscription_end_date': False,
            'order_line': [],
            'company_id': default_company['id'],
            'user_id': account_manager.id,
            'partner_order_id': data['requestId'] if 'requestId' in data else "",
            'partner_webhook_url': data['webhookURL'] if 'webhookURL' in data else "",
            'matter_number': str(data["partnerOrderId"]) if 'partnerOrderId' in data else "",
            'date_expected': expected_date
        }
        if account.property_product_pricelist:
            order_values['pricelist_id'] = account.property_product_pricelist.id

        order_id = self.env['sale.order'].create(order_values)
        if data.get("orderNotes", False):
            order_id.message_post(body=data.get("orderNotes"), message_type="comment")
        # Handle FQ order lines creation
        if data['productType'] == PRODUCT_ID_QUALIFICATION:
            self.create_qualification_and_addon_order_lines_for_fq(data, order_id)
            order_id.action_confirm(order_source='api')
            self.create_business_address_for_fq(data, order_id, default_company, account)
            self.create_registered_agent_and_update_unit_for_fq(data, order_id, default_company, account)
        else:
            self.create_order_line(data, order_id, entity)
            order_id.action_confirm(order_source='api')

        has_ra = False


        for line in order_id.order_line:
            formation_fullfilment = line.fulfillment_workflow_id
            formation_fullfilment_unit = self.env['cgs.fulfillment.unit'].search([('id', '=', formation_fullfilment.subtask_id)])
            if formation_fullfilment.product_template_id == self.env.ref(data['productType']):
                entity_data = data['entity']
                dateCoverageBeganDate = ""
                if 'dateCoverageBeganDate' in entity_data and entity_data['dateCoverageBeganDate'] != "":
                    dateCoverageBeganDate = datetime.strptime(entity_data['dateCoverageBeganDate'], '%Y-%m-%d')

                formation_fullfilment_unit.write(
                    {
                        'business_purpose_specific': entity_data['businessPurposeSpecific'] if 'businessPurposeSpecific' in entity_data else "",
                        'alternative_name': entity_data['alternativeName'] if 'alternativeName' in entity_data else "",
                        'members_married': entity_data['membersMarried'] if 'membersMarried' in entity_data else "",
                        'llc_members': entity_data['memberCount'] if 'memberCount' in entity_data and entity_data['memberCount'] > 0 else len(entity_data['contacts']),
                        'liability_of_members': LIABILITY_SELECTION[entity_data['liabilityOfMembers']] if 'liabilityOfMembers' in entity_data else "not_liable_for_debts",
                        'custom_liability_of_members': entity_data['customLiabilityOfMembers'] if 'customLiabilityOfMembers' in entity_data else "",
                        'highest_employee_count_next_twelve_months': entity_data['highestEmployeeCountNextTwelveMonths'] if 'highestEmployeeCountNextTwelveMonths' in entity_data else 0,
                        'veteran_owned': entity_data['veteranOwned'] if 'veteranOwned' in entity_data else False,
                        'naics_code': entity_data['naicsCode'] if 'naicsCode' in entity_data else "",
                        'hire_within_twelve_months': entity_data['hireWithinTwelveMonths'] if 'hireWithinTwelveMonths' in entity_data else False,
                        'vehicle_55k_Pounds': entity_data['vehicle55kPounds'] if 'vehicle55kPounds' in entity_data else False,
                        'gambling': entity_data['gambling'] if 'gambling' in entity_data else False,
                        'alcohol_tobacco_firearm': entity_data['alcoholTobaccoFirearm'] if 'alcoholTobaccoFirearm' in entity_data else False,
                        'business_license_required': entity_data['businessLicenseRequired'] if 'businessLicenseRequired' in entity_data else False,
                        'multi_member_llc': entity_data['multiMemberLLC'] if 'multiMemberLLC' in entity_data else False,
                        'first_wages_date': entity_data['firstWagesDate'] if 'firstWagesDate' in entity_data else "",
                        'agriculture_employees_count_next_twelve_months': entity_data['agricultureEmployeesCountNextTwelveMonths'] if 'agricultureEmployeesCountNextTwelveMonths' in entity_data else 0,
                        'other_employees_count_next_twelve_months': entity_data['otherEmployeesCountNextTwelveMonths'] if 'otherEmployeesCountNextTwelveMonths' in entity_data else 0,
                        'is_employee_tax_liability_1000_dollars': entity_data['isEmployeeTaxLiability1000Dollars'] if 'isEmployeeTaxLiability1000Dollars' in entity_data else False,
                        'is_w2_expected_in_next_twelve_months': entity_data['isW2ExpectedInNextTwelveMonths'] if 'isW2ExpectedInNextTwelveMonths' in entity_data else False,
                        'workersCompensationOption': entity_data['workersCompensationOption'] if 'workersCompensationOption' in  entity_data else False,
                        'insuranceCompanyName': entity_data['insuranceCompanyName'] if 'insuranceCompanyName' in  entity_data else "",
                        'policyNumber': entity_data['policyNumber'] if 'policyNumber' in  entity_data else "",
                        'dateCoverageBeganDate': dateCoverageBeganDate
                    }
                )
            if not has_ra and formation_fullfilment_unit and formation_fullfilment_unit.need_ra_address():
                has_ra = True
        self.add_to_unit(entity, data, default_company, account, has_ra)
        return order_id

    def create_order_line(self, data, order_id, entity):
        jurisdiction = STATES[data['entity']['jurisdiction']]
        product_type = self.env.get_record_name_by_xml_id(data['productType'])

        jurisdiction_ptav_id = self.env['product.template.attribute.value'].search(
            [
                ('attribute_id.name', '=', 'Jurisdiction'),
                ('name', '=', jurisdiction),
                ('product_tmpl_id.name', '=', product_type)
            ]
        )
        serviceLevel = SERVICE_LEVELS[data['serviceLevel']]
        filing_speed_ptav_id = self.env['product.template.attribute.value'].search(
            [
                ('attribute_id.name', '=', 'Filing Speed'),
                ('name', '=', serviceLevel),
                ('product_tmpl_id.name', '=', product_type)
            ]
        )

        due_date = data['entity']['dueDate'] if 'dueDate' in data['entity'] else ""

        order_line = order_id._create_order_line(product_name=product_type, entity=entity,
                                                                  jurisdiction=jurisdiction_ptav_id,
                                                                  filing_speed=filing_speed_ptav_id)

        if product_type in [
            PRODUCT_TYPES['AR_OneTimeFiling'],
            PRODUCT_TYPES['AARS_Subscription']
        ]:
            order_line.due_date = due_date

        order_line_product_type = product_type

        if 'addOn' in data:
            for addOn in data['addOn']:
                product_type = self.env.get_record_name_by_xml_id(addOn)
                if not product_type:
                    continue
                if addOn == PRODUCT_NAME_RA:
                    order_id._create_order_line(product_type, entity, jurisdiction=jurisdiction_ptav_id)
                elif addOn == ADD_ON_EIN:
                    order_id._create_order_line(product_type, entity)
                elif addOn == ADD_ON_SCORP:
                    order_id._create_order_line(product_type)
                elif addOn == ADD_ON_OA:
                    order_id._create_order_line(product_type)
                elif addOn == ADD_ON_KIT:
                    order_id._create_order_line(product_type)
                elif addOn == PRODUCT_NAME_AR_OPT_IN:
                    ar = order_id._create_order_line(product_type, entity, jurisdiction=jurisdiction_ptav_id)
                    if order_line_product_type ==  PRODUCT_TYPES["AR_OneTimeFiling"]:
                        ar.due_date = due_date
                elif addOn == ADD_ON_IR:
                    order_id._create_order_line(product_type, entity, jurisdiction=jurisdiction_ptav_id)
                else:
                    order_id._create_order_line(product_type, entity, jurisdiction=jurisdiction_ptav_id, filing_speed=filing_speed_ptav_id)

    def create_qualification_and_addon_order_lines_for_fq(self, payload, order):
        entity = order.entity_id
        order_service_level = SERVICE_LEVELS[payload['serviceLevel']] if 'serviceLevel' in payload else ""
        if 'addOn' in payload:
            for addOn in payload['addOn']:
                if addOn == PRODUCT_ID_COGS:
                    product = order._get_product(product_unique_id=PRODUCT_ID_COGS, entity=entity, jurisdiction_name=STATES[payload['entity']['jurisdiction']])
                    order._create_order_line(product_name=product.name, product=product)
        for fq in payload['entity']['foreignQualifications']:
            # Create lines only for foreign filing
            if fq['filingType'] == 'FOREIGN':
                fq_service_level = SERVICE_LEVELS['EXPEDITE'] if (order_service_level == SERVICE_LEVELS['EXPEDITE']
                                                                  and fq['serviceLevel'] == SERVICE_LEVELS['EXPEDITE']) \
                    else SERVICE_LEVELS[fq['serviceLevel'].upper()]

                product = order._get_product(product_unique_id=PRODUCT_ID_QUALIFICATION, entity=entity,
                                                 jurisdiction_name=STATES[fq['jurisdiction']], filing_speed_name=fq_service_level)
                order._create_order_line(product_name=product.name, product=product)
                if 'addOn' in payload:
                    for addOn in payload['addOn']:
                        if addOn == PRODUCT_NAME_RA:
                            product=order._get_product(product_unique_id=PRODUCT_NAME_RA, entity=entity,
                                                 jurisdiction_name=STATES[fq['jurisdiction']])
                            order._create_order_line(product_name=product.name, product=product)
                        # Create AR line for each foreign qualification
                        if addOn == PRODUCT_NAME_AR_OPT_IN:
                            product = order._get_product(product_unique_id=PRODUCT_NAME_AR_OPT_IN, entity=entity,
                                                         jurisdiction_name=STATES[fq['jurisdiction']])
                            order._create_order_line(product_name=product.name, product=product)
            else:
                _logger.info(f"The filing type for qualification in {fq['jurisdiction']} "
                         f"is not foreign. Skipping order line creation for entity {order.entity_id.name}")

    def create_business_address_for_fq(self, payload, order, company, account):
        values = {}
        units = order.entity_id.unit_ids
        for qualification in payload['entity']['foreignQualifications']:
            fq_unit = self._get_fq_unit(qualification.get('jurisdiction', ""), units)
            _logger.info(f"Fetching unit of entity {order.entity_id.id} in {qualification.get('jurisdiction')} for address updation: {fq_unit.id}")
            # Check if business address exists for each qualification, else fallback to
            # entity's business address if it exists
            business_address = qualification.get('ppoBusinessAddress') or payload['entity'].get('ppoBusinessAddress', [])
            if business_address:
                for address in business_address:
                    new_address = self.create_business_address(address, payload['entity'], company, account)
                    if address['type'] == CONTACT_TYPE_PRINCIPAL:
                        values['principal_address'] = new_address
                    if address['type'] == CONTACT_TYPE_MAILING:
                        values['mailing_address'] = new_address
                    fq_unit.write(values)
            else:
                _logger.info(f"No business address exist for "
                             f"the qualification: {qualification['jurisdiction']} or the entity: {order.entity_id.name}")

    def create_registered_agent_and_update_unit_for_fq(self, payload, order, company, account):
        values = {}
        units = order.entity_id.unit_ids
        for qualification in payload['entity']['foreignQualifications']:
            values['effective_date'] = qualification.get('effectiveDate', '')
            fq_unit = self._get_fq_unit(qualification.get('jurisdiction', ""), units)
            if qualification.get('agent'):
                _logger.info(f"Fetching unit of entity {order.entity_id.id} in {qualification.get('jurisdiction')} for agent updation: {fq_unit.id}")
                if PRODUCT_NAME_RA not in payload.get("addOn", []):
                    values['ra_id'] = self.create_registered_agent(qualification['agent'], company, account)
                    _logger.info(f"Payload doesnt contain RA addon. Created and assigned new RA: {values['ra_id']} ")
            else:
                _logger.info(f"No agent data exist for qualification"
                             f" in {qualification['jurisdiction']} for entity {order.entity_id.name}")
            fq_unit.write(values)

    def add_to_unit(self, entity, data, default_company, account, has_ra=None):
        unit_id = entity.unit_ids.filtered(
            lambda unit: unit.jurisdiction_id.code == data['entity']['jurisdiction']
        )[:1]
        values = {}
        agent_data = data['entity'].get('agent')
        agent_partner = self.create_registered_agent(agent_data, default_company, account, has_ra)
        if agent_partner:
            values["ra_id"] = agent_partner.id
        if ANCILLARY_JURISDICTION_DATA in data:
            for jurisdiction_data in data['ancillaryJurisdictionData']:
                if COUNTY in jurisdiction_data['data'][0]:
                    values['county'] = jurisdiction_data['data'][0][COUNTY]
                    break
        unit_id.write(values)
        self.create_prior_registered_agent(data, unit_id, default_company, account)

    def create_governance(self, contacts, order, company, account):
        allowed_appointment_types = ['director', 'manager', 'member', 'officer', 'managing_member']
        for contact in contacts:
            if contact:
                partner = self.process_contact(contact, company, account)
                if contact.get('contactType').lower() in allowed_appointment_types:
                    self.env['cgs.entity.governance'].create({
                        'partner_id': partner.id,
                        'order_id': order.id,
                        'company_id': company.id,
                        'entity_id': order.entity_id.id,
                        'account_id': account.id,
                        'appointment_type': contact['contactType'].lower() if 'contactType' in contact else ""
                    })
                else:
                    _logger.warning(f"Invalid appointment type: {contact.get('contactType')}. Skipping insertion")

    def create_prior_registered_agent(self, data, unit_id, default_company, account):
        entity_data = data['entity']
        prior_registered_agent_address = None
        prior_registered_agent_name = ''
        if 'priorRegisteredAgentAddress' in entity_data and entity_data['priorRegisteredAgentAddress']:
            prior_registered_agent = entity_data['priorRegisteredAgentAddress']
            country = self.env['res.country'].search(
                [('code', '=', prior_registered_agent['country'] if 'country' in prior_registered_agent else "")],
                limit=1)
            state = self.env['res.country.state'].search(
                [('code', '=', prior_registered_agent['state'] if 'state' in prior_registered_agent else ""),
                 ('country_id', '=', country.id)])
            category_name = 'address'
            find_category = self.env['res.partner.category'].search([('name', '=', category_name)], limit=1)
            if not find_category:
                category = self.env['res.partner.category'].create({
                    'name': category_name
                })
            else:
                category = find_category
            prior_registered_agent_address = self.env['res.partner'].with_context(_partners_skip_fields_sync=True).create({
                'parent_id': account.id,
                'name': entity_data['entityName'],
                'cgs_type': 'address',
                'street': prior_registered_agent['address1'] if 'address1' in prior_registered_agent else "",
                'street2': prior_registered_agent['address2'] if 'address2' in prior_registered_agent else "",
                'city': prior_registered_agent['city'] if 'city' in prior_registered_agent else "",
                'state_id': state.id,
                'zip': prior_registered_agent['zip'] if 'zip' in prior_registered_agent else "",
                'country_id': country.id,
                'company_id': default_company.id,
                'category_id': category
            })
        if 'priorRegisteredAgentName' in entity_data:
            prior_registered_agent_name = entity_data['priorRegisteredAgentName']
        unit_id.write({
            'prior_registered_agent_name': prior_registered_agent_name,
            'prior_registered_agent_address': prior_registered_agent_address.id if prior_registered_agent_address else None,
            'state_file_number': entity_data['stateFileNumber'] if 'stateFileNumber' in entity_data else "",
            'registration_date': entity_data['filingDate'] if 'filingDate' in entity_data else "",
        })

    def _get_partners_data(self, company_id, account_manager_id):
        count = 0
        _logger.info('Starting fetch of partner api message')
        messages = self._get_partner_messages()
        messages_count = len(messages)
        _logger.info(f'Received {messages_count} partner api messages')
        if messages:
            for message in messages:
                message_id = message.get('MessageId', None)
                _logger.info(f'Starting order creation for partner api message id {message_id}')
                data = self._get_data(message["Body"])
                try:
                    parent_account = self.env['res.partner'].search([('number', '=', data['partnerId'])])
                    if not parent_account:
                        raise Exception('Partner not found')
                    _logger.info(f"Payload for the order is: {data}")
                    order = self.create_resource(data, company_id, account_manager_id, parent_account.id)
                    self.env.cr.commit()
                    order_data = order._get_order(event='order-confirmed')
                    line_details = order_data['details']
                    fulfillment = None
                    for order_line in order.order_line:
                        fulfillment_workflow = order_line.fulfillment_workflow_id
                        if fulfillment_workflow:
                            fulfillment = fulfillment_workflow
                            break
                    order_data = fulfillment._get_subtask()._get_order_data(fulfillment, order_data)
                    order_data['details'] = line_details
                    order._send_to_event_bridge(order_data)
                    if data['productType'] in [PRODUCT_NAME_RA, PRODUCT_NAME_AR_OPT_IN]:
                        order_data['eventType'] = 'complete'
                        order._send_to_event_bridge(order_data)
                    self._delete_partner_message(message['ReceiptHandle'])
                    count += 1
                    _logger.info(f'Created order {order.name} for partner order id {order.partner_order_id}')
                except Exception as e:
                    self.env.cr.rollback()
                    data['errorMessage'] = str(e)
                    self._send_create_order_error(json.dumps(data))
                    self._delete_partner_message(message['ReceiptHandle'])
                    _logger.exception(f"Error processing order, {e}")
        _logger.info('Processing of inbound partner API messages complete')

    def update_resource(self, data, company_id, account_manager_id, parent_account_id):
        account_manager = self.env['res.users'].search([('id', '=', account_manager_id)])
        default_company = self.env['res.company'].search([('id', '=', company_id)])
        order_id = self.env['sale.order'].search(
            [
                ('partner_order_id', '=', data['requestId']),
                ('company_id', '=', default_company.id),
                ('user_id', '=', account_manager.id)
            ]
        )
        if order_id:
            # Update Account
            order_id.ordered_for_id.update_account(data)
            # Update Contact
            order_id.partner_shipping_ids.update_contact(data)
            # Update Entity
            entity = order_id.entity_id.update_entity(data)
            # Update Order
            order_id.update_order(data, order_id)
            # Create Order Line
            self.create_order_line(data, order_id, entity)
            # Update Order Line
            for line in order_id.order_line:
                if line.product_uom_qty != 0:
                    formation_fullfilment = line.fulfillment_workflow_id
                    formation_fullfilment_unit = self.env['cgs.fulfillment.unit'].search([('id', '=', formation_fullfilment.subtask_id)])
                    formation_fullfilment_unit.update_fulfillment_unit(data)
            # Update Entity Unit
            for unit_id in order_id.entity_id.unit_ids:
             unit_id.update_entity_unit(data)
            # Update Governance
            order_id.entity_id.governance_ids.update_governance(data['entity']['contacts'])
            _logger.info(f'Updated order {order_id.name} for partner order id {order_id.partner_order_id}')

        else:
            order_id = self.create_resource(data, company_id, account_manager_id, parent_account_id)
            _logger.info(f'Created order {order_id.name} for partner order id {order_id.partner_order_id}')

        return order_id

    def _get_update_order_data(self, company_id, account_manager_id, parent_account_id):
        count = 0
        _logger.info('Starting fetch of partner api message')
        messages = self._get_order_update_messages()
        messages_count = len(messages)
        _logger.info(f'Received {messages_count} partner api messages')
        if messages:
            for message in messages:
                message_id = message.get('MessageId', None)
                _logger.info(f'Starting order update for partner api message id {message_id}')
                data = self._get_data(message["Body"])
                try:
                    order = self.update_resource(data, company_id, account_manager_id, parent_account_id)
                    order_data = order._get_order(event='order-pending')
                    order._send_to_event_bridge(order_data)
                    self._delete_order_update_message(message['ReceiptHandle'])
                    self.env.cr.commit()
                    count += 1
                    _logger.info(f'Updated order {order.name} for partner order id {order.partner_order_id}')
                except Exception as e:
                    self.env.cr.rollback()
                    data['errorMessage'] = str(e)
                    self._send_create_order_error(json.dumps(data))
                    self._delete_order_update_message(message['ReceiptHandle'])
                    _logger.exception(f"Error processing order update, {e}")
        _logger.info('Processing of inbound partner API messages complete')

    def _get_cancel_order_data(self, company_id):
        count = 0
        _logger.info('Starting fetch of partner api message')
        messages = self._get_order_cancel_messages()
        messages_count = len(messages)
        _logger.info(f'Received {messages_count} partner api messages')
        if messages:
            for message in messages:
                message_id = message.get('MessageId', None)
                _logger.info(f'Starting order cancel for partner api message id {message_id}')
                data = self._get_data(message["Body"])
                try:
                    order = self._cancel_order(data, company_id)
                    self._delete_order_cancel_message(message['ReceiptHandle'])
                    self.env.cr.commit()
                    count += 1
                    _logger.info(f'Cancelled order {order.name} for partner order id {order.partner_order_id}')
                except Exception as e:
                    self.env.cr.rollback()
                    _logger.exception(f"Error processing order cancellation, {e}")
        _logger.info('Processing of inbound partner API messages complete')

    def _cancel_order(self, data, company_id):
        default_company = self.env['res.company'].search([('id', '=', company_id)])
        order_id = self.env['sale.order'].search(
            [
                ('partner_order_id', '=', data['requestId']),
                ('company_id', '=', default_company.id),
            ]
        )
        if order_id:
            order_id.action_cancel()
            _logger.info(f'Cancelled order {order_id.name} for partner order id {order_id.partner_order_id}')
        else:
            _logger.info(f'Order not found')

        return order_id

    # TODO This code needs to be refactored for ownership data model when the partner api accepts stock info
    def create_stocks(self, entity_data, entity, company, account):
        if "stocks" in entity_data:
            stock_data = entity_data['stocks']
            for stock in stock_data:
                ownership_classification = self.env['cgs.entity.ownership.classification'].create({
                    'entity_id': entity.id,
                    'name': stock.get('ownership_class', ''),
                    'series': stock.get('ownership_series', ''),
                    'par_value': stock.get('ownership_par_value', 0.0),
                    'units_shares_authorized': stock.get('ownership_authorized_units_shares', 0),
                    'units_shares_issued': stock.get('ownership_issued_units_shares', 0),
                })
                ownership_contacts = [
                    contact for contact in entity_data['contacts']
                    if contact['contactType'] == CONTACT_TYPE_OWNERSHIP and contact.get('ownership_series', '') == stock.get('ownership_series', '')
                ]
                for contact in ownership_contacts:
                    owner_contact = self.process_contact(contact, company, account)
                    self.env['cgs.entity.ownership'].create({
                        'entity_id': entity.id,
                        'classification_id': ownership_classification.id,
                        'owner_id': owner_contact.id,
                        'units_shares_issued': contact.get('ownership_issued_units_shares', 0),
                        'status': contact.get('ownership_status', '').lower(),
                        'percentage': contact.get('ownership_percentage', 0.0),
                        'owner_type': contact.get('type', '').lower(),
                        'date_issued': contact['ownership_date_issued'] if contact.get('ownership_date_issued', None) else None,
                        'date_canceled': contact['ownership_date_canceled'] if contact.get('ownership_date_canceled', None) else None,
                        'nationality': contact.get('ownership_nationality', ''),
                        'tax_id': contact.get('ownership_tax_id', ''),
                        'notes': contact.get('ownership_notes', '')
                    })


    # Helper functions for FQ processing
    def create_registered_agent(self, agent_data, default_company, account, has_ra=None):
        if not has_ra and agent_data:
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
            partner = self.env['res.partner'].search([
                ('parent_id', '=', account.id),
                ('cgs_type', '=', 'address'),
                ('email', '=', agent_data.get('emailAddress', '')),
                ('street', '=', agent_data.get('address1', '')),
                ('street2', '=', agent_data.get('address2', '')),
                ('city', '=', agent_data.get('city', '')),
                ('zip', '=', agent_data.get('zip', '')),
                ('state_id', '=', state.id),
                ('country_id', '=', country.id),
            ])
            if not partner:
                agent_number = agent_data.get("agentNumber", "")
                partner = self.env['res.partner'].with_context(_partners_skip_fields_sync=True).create({
                      'is_company': is_company,
                      'email': agent_data['emailAddress'] if 'emailAddress' in agent_data else "",
                      'cgs_type': "address",
                      'name': name,
                      'company_id': default_company.id,
                      'zip': agent_data['zip'] if 'zip' in agent_data else "",
                      'city': agent_data['city'] if 'city' in agent_data else "",
                      'street': agent_data['address1'] if 'address1' in agent_data else "",
                      'street2': agent_data['address2'] if 'address2' in agent_data else "",
                      'state_id': state.id,
                      'county': agent_data.get("county", ""),
                      'agent_number': agent_number,
                      'country_id': country.id,
                      'phone': agent_data['phoneNumber'] if 'phoneNumber' in agent_data and agent_data['phoneNumber'] != 'null' else "",
                      'parent_id': account.id,
                      'first_name': agent_data['firstName'] if 'firstName' in agent_data else "",
                      'last_name': agent_data['lastName'] if 'lastName' in agent_data else "",
                      'function': agent_data['title'] if 'title' in agent_data else "",
                      'category_id': category
                  })
            else:
                _logger.info(f"Partner already exists with id {partner.id}")
            return partner
        else:
            _logger.info(f'No agent data passed in or RA is already present')

    def process_contact(self, contact_data, company, account):
        country = self.env['res.country'].search(
            [('code', '=', contact_data['country'] if 'country' in contact_data else "")], limit=1)

        state = self.env['res.country.state'].search(
            [('code', '=', contact_data['state'] if 'state' in contact_data else ""), ('country_id', '=', country.id)])
        is_company = False
        cgs_type = 'appointee'
        if contact_data['contactType'] == TAX:
            cgs_type = 'contact'
        elif contact_data['contactType'] == CONTACT_TYPE_OWNERSHIP:
            cgs_type = 'owner'

        if contact_data['type'] == COMPANY:
            is_company = True
            name = contact_data['companyName']
        else:
            name = contact_data['firstName']
            if 'middleName' in contact_data and contact_data['middleName'] != '':
                name += ' ' + contact_data['middleName']
            if 'lastName' in contact_data and contact_data['lastName'] != '':
                name += ' ' + contact_data['lastName']
        category_name = contact_data['contactType'][0] + contact_data['contactType'][1:].lower()
        find_category = self.env['res.partner.category'].search([('name', '=', category_name)], limit=1)
        if not find_category:
            category = self.env['res.partner.category'].create({
                'name': category_name
            })
        else:
            category = find_category
        partner = None
        email = contact_data['emailAddress'] if 'emailAddress' in contact_data else ""
        if email:
            partner = self.env['res.partner'].search(
                [('parent_id', '=', account.id), ('email', '=', contact_data['emailAddress'].lower()),
                 ('cgs_type', '=', cgs_type)])

        if not partner:
            partner = self.env['res.partner'].with_context(_partners_skip_fields_sync=True).create({
                'is_company': is_company,
                'email': email,
                'cgs_type': cgs_type,
                'name': name,
                'company_id': company.id,
                'zip': contact_data['zip'] if 'zip' in contact_data else "",
                'city': contact_data['city'] if 'city' in contact_data else "",
                'street': contact_data['address1'] if 'address1' in contact_data else "",
                'street2': contact_data['address2'] if 'address2' in contact_data else "",
                'state_id': state.id,
                'country_id': country.id,
                'phone': contact_data['phoneNumber'] if 'phoneNumber' in contact_data and contact_data[
                    'phoneNumber'] != 'null' else "",
                'parent_id': account.id,
                'first_name': contact_data['firstName'] if 'firstName' in contact_data else "",
                'last_name': contact_data['lastName'] if 'lastName' in contact_data else "",
                'function': contact_data['title'] if 'title' in contact_data else "",
                'category_id': category
            })
            partner.write({
                'display_name': partner.name,
            })
        else:
            _logger.info(f"Partner already exists with id {partner.id}")
        return partner

    def create_business_address(self, principal_address_data, entity_data, default_company, account):
        country = self.env['res.country'].search(
            [('code', '=', principal_address_data['country'] if 'country' in principal_address_data else "")], limit=1)
        state = self.env['res.country.state'].search(
            [('code', '=', principal_address_data['state'] if 'state' in principal_address_data else ""),
             ('country_id', '=', country.id)])
        category_name = principal_address_data['type'][0] + principal_address_data['type'][1:].lower()
        find_category = self.env['res.partner.category'].search([('name', '=', category_name)], limit=1)
        if not find_category:
            category = self.env['res.partner.category'].create({
                'name': category_name
            })
        else:
            category = find_category
        address = self.env['res.partner'].with_context(_partners_skip_fields_sync=True).create({
            'parent_id': account.id,
            'name': entity_data['entityName'],
            'cgs_type': 'address',
            'street': principal_address_data['address1'] if 'address1' in principal_address_data else "",
            'street2': principal_address_data['address2'] if 'address2' in principal_address_data else "",
            'city': principal_address_data['city'] if 'city' in principal_address_data else "",
            'state_id': state.id,
            'zip': principal_address_data['zip'] if 'zip' in principal_address_data else "",
            'country_id': country.id,
            'company_id': default_company.id,
            'category_id': category
        })
        return address

    def _get_fq_unit(self, jurisdiction, units):
        foreign_jurisdiction = self.env['res.country.state'].search(
            [
                ('name', '=', STATES[jurisdiction]),
                ('country_id.code', '=', 'US')
            ]
        )
        return units.filtered(lambda u: u.filing_type == 'foreign' and u.jurisdiction_id == foreign_jurisdiction)
