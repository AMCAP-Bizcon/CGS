from odoo import models, fields, api
from datetime import datetime
from odoo.addons.cgs_partner_integration.const import ANCILLARY_JURISDICTION_DATA, SSN, CONTACT_TYPE_PRINCIPAL, CONTACT_TYPE_MAILING, FISCAL_YEAR, MANAGEMENT_STRUCTURE, FILING_TYPE, ENTITY_TYPE
class EntityEntity(models.Model):
    _inherit = 'cgs.entity'

    externalPartnerEntityId = fields.Char()
    def _get_entity_json(self, order_data, entity_unit_id):
        fiscal_year = ""
        state_file_number = ''
        filing_date = ''
        ein = ''
        prior_registered_agent_name = ''
        prior_registered_agent_address = {}
        coa_filing_date = ''
        if self.fein:
            ein = self.fein
        if entity_unit_id and entity_unit_id.state_file_number:
            state_file_number = entity_unit_id.state_file_number
        if entity_unit_id and entity_unit_id.registration_date:
            filing_date = entity_unit_id.registration_date.strftime('%m/%d/%Y')
        if self.fiscal_month_day:
            fiscal_year = self.fiscal_month_day
        if entity_unit_id and entity_unit_id.prior_registered_agent_name:
            prior_registered_agent_name = entity_unit_id.prior_registered_agent_name
        if entity_unit_id and entity_unit_id.prior_registered_agent_address:
            prior_registered_agent_address = entity_unit_id.prior_registered_agent_address._get_partner_json(is_ppo_address=True)
        responsible_party = None
        if self.responsible_party_contact_id:
            responsible_party = self.responsible_party_contact_id._get_partner_json()
        entity_data = {
            "jurisdiction": self.domestic_jurisdiction_id.code if self.domestic_jurisdiction_id else "",
            "structureType": MANAGEMENT_STRUCTURE[self.management_structure] if self.management_structure else "",
            "filingType": "",
            "entityName": self.name if self.name else "",
            "entityType": self.entity_type if self.entity_type else "",
            "principleBusinessActivity": "",
            "businessPurposeSpecific": self.business_purpose_specific if self.business_purpose_specific else "",
            "contacts": [],
            "agent": {},
            "ppoBusinessAddress": [],
            "partnerEntityId": self.externalPartnerEntityId if self.externalPartnerEntityId else "",
            "naicsCode": "",
            "fiscalYear": fiscal_year,
            "alternativeName": "",
            "businessLicenseRequired": self.business_license_required if self.business_license_required else False,
            "fileNumber": state_file_number,
            "filingDate": filing_date,
            "ein": ein,
            "priorRegisteredAgentName": prior_registered_agent_name,
            "priorRegisteredAgentAddress": prior_registered_agent_address,
            "coaFilingDate": coa_filing_date,
            "failedEntityName": self.failed_entity_name if self.failed_entity_name else "",
            "arSubscriptionStartDate": "",
            "arSubscriptionEndDate": "",
            "raSubscriptionStartDate": "",
            "raSubscriptionEndDate": "",
            "dueDate": "",
            "authorizedShares": "",
            "isMoreThanOneClass": False,
            "responsibleParty": responsible_party
        }
        county_data = ""
        # Populate Agent data
        if entity_unit_id:
            entity_data['filingType'] = list(FILING_TYPE.keys())[list(FILING_TYPE.values()).index(entity_unit_id.filing_type)] if entity_unit_id.filing_type else ""
        if entity_unit_id and entity_unit_id.ra_id:
            entity_data['agent'] = entity_unit_id.ra_id._get_partner_json()
        if entity_unit_id and entity_unit_id.county:
            county_data = entity_unit_id.county
            
        if self.principal_address:
            principal_address = self.principal_address._get_partner_json(is_ppo_address=True)
            principal_address['type'] = CONTACT_TYPE_PRINCIPAL
            entity_data['ppoBusinessAddress'].append(principal_address)

        if self.mailing_address:
            mailing_address = self.mailing_address._get_partner_json(is_ppo_address=True)
            mailing_address['type'] = CONTACT_TYPE_MAILING
            entity_data['ppoBusinessAddress'].append(mailing_address)
        if self.tax_contact_id:
            tax_contact = self.tax_contact_id._get_partner_json()
            tax_contact['contactType'] = self.env.ref("cgs.tax").name.upper()
            entity_data['contacts'].append(tax_contact)
        # Populate county data
        if county_data:
            order_data['ancillaryJurisdictionData'].append(
                {
                    "jurisdiction": self.domestic_jurisdiction_id.code if self.domestic_jurisdiction_id else "",
                    "data": [
                        {
                            "county": county_data
                        }
                    ]
                })

        # Populate CID and PIN
        if entity_unit_id:
            if entity_unit_id.cid and entity_unit_id.pin:
                order_data["CID"] = entity_unit_id.cid
                order_data["PIN"] = entity_unit_id.pin

        #  Populate SSN data
        ssn = self.ssn
        if ssn:
            order_data['ancillaryJurisdictionData'].append(
                {
                    "jurisdiction": "EIN",
                    "data": [
                        {
                            "ssn": ssn
                        }
                    ]
                })

        if self.ownership_classification_ids:
            self._get_entity_ownership_info(entity_data)
            entity_data['ownership'] = []
            for ownership_classification_id in self.ownership_classification_ids:
                entity_data['ownership'].append(ownership_classification_id._get_ownership_json_for_automation())

        return entity_data

    def _get_entity_ownership_info(self, entity_data):
        units_authorized_shares = 0
        ownership_classification_ids = self.ownership_classification_ids
        if len(ownership_classification_ids) > 1:
            entity_data['isMoreThanOneClass'] = True
        for record in ownership_classification_ids:
            units_authorized_shares += record.units_shares_authorized
        entity_data['authorizedShares'] = units_authorized_shares

    def update_entity(self, data):
        entity_data = data['entity']
        for principal_address_data in entity_data['ppoBusinessAddress']:
            country = self.env['res.country'].search([('code', '=', principal_address_data['country'] if 'country' in principal_address_data else "")], limit=1)
            state = self.env['res.country.state'].search(
                [('code', '=', principal_address_data['state'] if 'state' in principal_address_data else ""), ('country_id', '=', country.id)])
            category_name = principal_address_data['type'][0] + principal_address_data['type'][1:].lower()
            find_category = self.env['res.partner.category'].search([('name', '=', category_name)], limit=1)
            if not find_category:
                category = self.env['res.partner.category'].create({
                    'name': category_name
                })
            else:
                category = find_category
            address_values = {
                'name': principal_address_data['type'] + " " + 'ADDRESS' if 'type' in principal_address_data else "",
                'street': principal_address_data['address1'] if 'address1' in principal_address_data else "",
                'street2': principal_address_data['address2'] if 'address2' in principal_address_data else "",
                'city': principal_address_data['city'] if 'city' in principal_address_data else "",
                'state_id': state.id,
                'zip': principal_address_data['zip'] if 'zip' in principal_address_data else "",
                'country_id': country.id,
                'category_id': category,
            }
            if principal_address_data['type'] == CONTACT_TYPE_PRINCIPAL:
                self.principal_address.update(address_values)
            if principal_address_data['type'] == CONTACT_TYPE_MAILING:
                self.mailing_address.update(address_values)
        ssn = ""
        if ANCILLARY_JURISDICTION_DATA in data:
            for jurisdiction_data in data['ancillaryJurisdictionData']:
                if SSN in jurisdiction_data['data'][0]:
                    ssn = jurisdiction_data['data'][0]['ssn']
        fiscal_year = entity_data.get('fiscalYear', False) or FISCAL_YEAR
        fiscal_year_end_month = str(fiscal_year.split("/")[0]).zfill(2)
        fiscal_year_end_day = str(fiscal_year.split("/")[1]).zfill(2)
        entity_values = {
            'name': entity_data['entityName'] if 'entityName' in entity_data else "",
            'entity_type': ENTITY_TYPE[entity_data['entityType']] if 'entityType' in entity_data else "",
            'business_activity': entity_data['principleBusinessActivity'] if 'principleBusinessActivity' in entity_data else "",
            'management_structure': entity_data['structureType'].lower() if 'structureType' in entity_data else "",
            'externalPartnerEntityId': entity_data['partnerEntityId'] if 'partnerEntityId' in entity_data else "",
            'ssn': ssn,
            'fiscal_year_end_month': fiscal_year_end_month,
            'fiscal_year_end_day': fiscal_year_end_day,
        }
        self.update(entity_values)
        return self
