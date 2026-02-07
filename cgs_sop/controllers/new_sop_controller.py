import json
import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)

class CgsNewSop(http.Controller):

    primary_category_id = None
    sop_category_id = None
    gov_category_id = None

    #Find RA Units so an SOP or GOV can be started
    @http.route(['/cgs/sop/ra-units'], auth="user", methods=['GET'])
    def get_units(self, entityName=None, jurisdiction=None, fileNumber=None, searchAlternateNames=None):
        _logger.info(f'Entity name: {entityName}, Jurisdiction: {jurisdiction}, File number: {fileNumber}, Alternate: {searchAlternateNames}')

        search_args = []

        if fileNumber:
            search_args.append(("state_file_number", "=", fileNumber))
        else:

            # The odoo 'ilike' search is case-insensitive and wraps wildcards around the search term
            # The SOP team needs to do searches using multiple partial words. So, ilike combined
            # with adding wildcards in between words accomplishes this.

            searchable_name = '%'.join(entityName.split())
            _logger.info(f'Searching for {searchable_name}')

            if entityName and searchAlternateNames == 'true':
                search_args.append(("forced_name", "ilike", searchable_name))
                #DBA Also? DBAs appear to be set up incorrectly
                pass
            elif entityName:
                search_args.append(('entity_id', 'ilike', searchable_name))

            if jurisdiction:
                search_args.append(('jurisdiction_id', '=', jurisdiction))

        #Consider only managed units
        search_args.append(('ra', '=', 'Y'))

        _logger.info(f"Search args: {search_args}")

        units = request.env['cgs.entity.unit'].sudo().search(search_args, limit=int(100))

        _logger.info(f"Found {len(units)}")

        response = []

        #Fix alternate names. add forced name
        for unit in units:

            response.append({
                "entityName": unit.entity_id.name if unit.entity_id.name else None,
                "jurisdiction": unit.jurisdiction_id.name if unit.jurisdiction_id.name else None,
                "forcedName": unit.forced_name if unit.forced_name else None,
                "filingType": unit.filing_type if unit.filing_type else None,
                "accountId": unit.account_id.id if unit.account_id.id else None,
                "accountNumber": unit.account_id.number if unit.account_id.number else None,
                "entityId": unit.entity_id.id if unit.entity_id.id else None,
                "unitId": unit.id if unit.id else None,
                "fileNumber": unit.state_file_number if unit.state_file_number else None,
                "businessUnitId": unit.company_id.id if unit.company_id.id else None,
                "parentId": unit.account_id.parent_id.id if unit.account_id.parent_id.id else None,
                'legacyAccountId': unit.account_id.legacy_id if unit.account_id.legacy_id else None
            })

        return json.dumps(response, default=lambda k: k.__dict__)


    @http.route("/cgs/<string:doc_type>/<int:unit_id>/init-data-entry", auth="user", methods=['GET'])
    def get_data_entry_initialization_data(self, doc_type, unit_id):
        _logger.info(f"Getting data entry init data for: {unit_id}")

        unit = request.env['cgs.entity.unit'].sudo().search([("id", "=", unit_id)])

        delivery_contacts = []

        if self.primary_category_id is None:
            primary_category = request.env['res.partner.category'].search([('name', '=', 'Primary')], limit=1)
            self.primary_category_id = primary_category.id

        if self.sop_category_id is None:
            sop_category = request.env['res.partner.category'].search([('name', '=', 'SOP')], limit=1)
            self.sop_category_id = sop_category.id

        if self.gov_category_id is None:
            gov_category = request.env['res.partner.category'].search([('name', '=', 'GOV')], limit=1)
            self.gov_category_id = gov_category.id

        #Get the account from the unit
        #Search for any 'sop contact' in the account
        #If no sop contact, search for primary contact

        contacts = unit.account_id.child_ids
        sop_contacts = []
        gov_contacts = []
        primary_contacts = []
        contacts_to_use = []
        if len(contacts) == 1:
            contacts_to_use.append(contacts[0])
        else:
            for contact in contacts:
                if self.sop_category_id in contact.category_id.ids:
                    sop_contacts.append(contact)
                if self.gov_category_id in contact.category_id.ids:
                    gov_contacts.append(contact)
                if self.primary_category_id in contact.category_id.ids:
                    primary_contacts.append(contact)

            if doc_type == "sop" and len(sop_contacts) > 0:
                contacts_to_use = sop_contacts
            elif doc_type == "gov" and len(gov_contacts) > 0:
                contacts_to_use = gov_contacts
            elif len(primary_contacts) > 0:
                contacts_to_use = primary_contacts

        for contact in contacts_to_use:
            delivery_contacts.append({
                "email": contact.email if contact else None
            })

        response = {
            'unitName': unit.entity_id.name,
            'unitId': unit.id,
            'entityName': unit.entity_id.name,
            'entityId': unit.entity_id.id,
            'accountId': unit.account_id.id,
            'accountName': unit.account_id.name,
            "accountNumber": unit.account_id.number if unit.account_id.number else None,
            'jurisdiction': unit.jurisdiction_id.name,
            'deliveryContacts': delivery_contacts,
            'hasArService': unit.ar == 'Y',
            'businessUnitId': unit.company_id.id if unit.company_id.id else None,
            'parentId': unit.account_id.parent_id.id if unit.account_id.parent_id.id else None,
            'legacyAccountId': unit.account_id.legacy_id if unit.account_id.legacy_id else None
        }

        return json.dumps(response, default=lambda k: k.__dict__)