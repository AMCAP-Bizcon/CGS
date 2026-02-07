from odoo import models, fields, api
from odoo.addons.cgs_partner_integration.const import CONTACT_TYPE_ACCOUNT, PERSON, COMPANY
class Partner(models.Model):
    _inherit = 'res.partner'

    externalPartnerAccountId = fields.Char()
    def _get_partner_json(self, is_ppo_address=False, is_primary=False, is_account=False):
        if is_ppo_address:
            return {
                "type": self.category_id.name.upper() if self.category_id else "",
                "address1": self.street if self.street else "",
                "address2": self.street2 if self.street2 else "",
                "city": self.city if self.city else "",
                "state": self.state_id.code if self.state_id.code else "",
                "zip": self.zip if self.zip else "",
                "country": self.country_id.code if self.country_id.code else ""
            }

        contact_type = ''
        if is_primary:
            contact_type = 'PRIMARY'
        elif is_account:
            contact_type = 'ACCOUNT'
        else:
            category = self.category_id
            if category:
                contact_type = category[0].name.upper()
        partner_data = {
            "contactType": contact_type,
            "type": COMPANY if self.is_company else PERSON,
            "companyName": self.name if self.name else "",
            "firstName": self.first_name if self.first_name else "",
            "middleName": "",
            "lastName": self.last_name if self.last_name else "",
            "title": self.function if self.function else "",
            "address1": self.street if self.street else "",
            "address2": self.street2 if self.street2 else "",
            "address3": "",
            "city": self.city if self.city else "",
            "state": self.state_id.code if self.state_id.code else "",
            "county": self.county,
            "agentNumber": self.agent_number or "",
            "zip": self.zip if self.zip else "",
            "country": self.country_id.code if self.country_id.code else "",
            "ownership": "100%",
            "emailAddress": self.email if self.email else "",
            "phoneNumber": self.phone if self.phone else ""
        }
        return partner_data

    def update_account(self, data):
        for contact in data["orderContact"]:
            is_company = False
            if contact['contactType'] == CONTACT_TYPE_ACCOUNT:
                if contact['type'] == COMPANY:
                    is_company = True
                    name = contact['companyName']
                else:
                    name = contact['firstName']
                    if 'middleName' in contact and contact['middleName'] != '':
                        name += ' ' + contact['middleName']
                    if 'lastName' in contact and contact['lastName'] != '':
                        name += ' ' + contact['lastName']
                country = self.env['res.country'].search([('code', '=', contact['country'] if 'country' in contact else "")], limit=1)
                state = self.env['res.country.state'].search(
                    [('code', '=', contact['state'] if 'state' in contact else ""), ('country_id', '=', country.id)])
                values = {
                    'name': name,
                    'street': contact['address1'] if 'address1' in contact else "",
                    'street2': contact['address2'] if 'address2' in contact else "",
                    'city': contact['city'] if 'city' in contact else "",
                    'state_id': state.id,
                    'zip': contact['zip'] if 'zip' in contact else "",
                    'country_id': country.id,
                    'function': contact['title'] if 'title' in contact else "",
                    'externalPartnerAccountId': data['partnerAccountId'] if 'partnerAccountId' in data else "" ,
                    'is_company': is_company,
                    'display_name': self.name,
                    'email': contact['emailAddress'] if 'emailAddress' in contact else ""
                }
                self.update(values)
                return self

    def update_contact(self, data):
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
                values = {
                    'email': contact['emailAddress'] if "emailAddress" in contact else "",
                    'name': name,
                    'category_id': category,
                    'street': contact['address1'] if 'address1' in contact else "",
                    'street2': contact['address2'] if 'address2' in contact else "",
                    'city': contact['city'] if 'city' in contact else "",
                    'state_id': state.id,
                    'zip': contact['zip'] if 'zip' in contact else "",
                    'country_id': country.id,
                    'phone': contact['phoneNumber'] if 'phoneNumber' in contact else "",
                    'function': contact['title'] if 'title' in contact else "",
                    'first_name': contact['firstName'] if 'firstName' in contact else "",
                    'last_name': contact['lastName'] if 'lastName' in contact else "",
                    'is_company': is_company,
                    'display_name': self.name,
                }
                self.update(values)
