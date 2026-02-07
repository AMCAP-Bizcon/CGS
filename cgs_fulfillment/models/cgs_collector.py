import datetime
import logging

import requests

from odoo import models
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)


class CgsCollector(models.TransientModel):
    _name = "cgs.collector"
    _description = "Service to provide collector application integration"

    def _send_ar_order(self, order_line_id):
        config = self.env['ir.config_parameter'].sudo()
        collector_url = config.get_param('cgs.governance_collector_api_private_base_url') + "/filing"
        api_key = config.get_param('cgs.governance_collector_api_key')
        if not api_key:
            raise ValidationError('Please contact system administrator to define Governance Collector API Settings')

        headers = {'X-API-Key': api_key}

        data = self._get_data(order_line_id)

        req = requests.post(collector_url, json=data, headers=headers)

        _logger.info(
            f'Collector API request body: {req.request.body}')

        # HTTPError will be raised if request did not succeed
        req.raise_for_status()

        _logger.info(
            f'Sent filing data to collector api for order {order_line_id.order_id.name} response: {req.status_code}')

    def _get_data(self, order_line_id):
        state_file_number = order_line_id.fulfillment_workflow_id.entity_unit_id.state_file_number
        entity = self._get_entity(order_line_id)

        filing_year = self._get_filing_year(order_line_id)

        jurisdiction = order_line_id.jurisdiction_id.name
        if not state_file_number:
            raise ValidationError(
                f'Please define state file number for entity unit: {entity.name} {jurisdiction}'
                f' before confirming this order')
        order_id = order_line_id.order_id

        data = {
            'principalAddress': self._get_principal_address(entity),
            'entityName': entity.name,
            'unitName': entity.name,
            'stateFileNumber': state_file_number,
            'entityType': entity.entity_type.upper(),
            'jurisdiction': jurisdiction,
            'authorizedPaymentAmount': order_line_id.cost,
            'registeredAgentType': self._get_RA_Type(order_id),
            'externalApplicationType': 'GALAXY',
            'externalAccountId': entity.account_id.id,
            'externalEntityId': entity.id,
            'externalFulfillmentId': order_line_id.fulfillment_workflow_id.id,
            'filingYear': filing_year
        }

        if not entity._is_corp():
            # AR Filings for non corp entity types in DE do not require governance collection,
            # so we send this param to the gov collector
            data['status'] = 'DATA_ENTRY_COMPLETE'
            data['usersAuthorizedToUpdateData'] = None
        else:
            data['usersAuthorizedToUpdateData'] = self._get_authorized_contact(order_id)
        return data

    def _get_filing_year(self, order_line_id):
        due_date = order_line_id.due_date
        return due_date.year if due_date else ""

    def _get_entity(self, order_line_id):
        return order_line_id.entity_id

    def _get_authorized_contact(self, order_id):
        contact = order_id.partner_id
        data = {
            'email': contact.email
        }
        return [data]

    def _get_principal_address(self, entity):
        address = entity.principal_address
        if address:
            data = {
                'addressLine1': address.street,
                'city': address.city,
                'state': address.state_id.name,
                'zip': address.zip,
                'country': address.country_id.name
            }
            if address.street2:
                data['addressLine2'] = address.street2
        else:
            data = {}
        return data

    def _get_RA_Type(self, order_id):
        raType = ''
        if 'worldwide' in order_id.company_id.name.lower():
            raType = 'WWI'
        return raType
