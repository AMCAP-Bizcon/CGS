from odoo import api, fields, models
import json
import boto3
import time
from odoo.addons.cgs_partner_integration.const import SOURCE, DETAIL_TYPE, PRODUCT_TYPES

import logging
import datetime

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    partner_order_id = fields.Char(string='Request ID')
    partner_webhook_url = fields.Char()

    partner_entity_id = fields.Char(related='entity_id.externalPartnerEntityId', string='Partner Entity Number')


    def _get_order(self, event=None):
        order_data = {
          "eventType": event,
          "eventTimeStamp": datetime.datetime.now().strftime('%Y-%m-%dT%H:%M:%S.%fZ'),
          "timestamp": time.mktime(self.create_date.timetuple()),
          "orderExpectedCompletionDate": self.date_expected.strftime('%Y-%m-%d') if self.date_expected else "",
          "orderId": self.name,
          "orderStatus": self.external_status,
          "businessUnit": self.company_id.business_unit if self.company_id.business_unit else "other",
          "partnerOrderId": self.matter_number if self.matter_number else "",
          "partnerAccountId": self.ordered_for_id.externalPartnerAccountId if self.ordered_for_id.externalPartnerAccountId else "",
          "partnerId": self.ordered_for_id.parent_id.number if self.ordered_for_id.parent_id.number else "",
          "partnerEntityId": self.entity_id.externalPartnerEntityId if self.entity_id.externalPartnerEntityId else "",
          "webhookURL": self.partner_webhook_url if self.partner_webhook_url else "",
          "requestId": self.partner_order_id if self.partner_order_id else "",
          "entityId": self.entity_id.id,
          "entityName": self.entity_id.name,
          "exceptionMessage": "",
          "exceptionCode": "",
          "evidence": "",
          "details": [],
          "orderContact": [],
          "isRALineItemPresent": False
        }
        # Populate order line data
        # TODO: Remove Both UCC and Audit filter once permanent fix is implemented to fix event bridge size limit issue- GALAXY-3386
        for line in self.order_line.filtered(lambda x: x.product_template_id.fulfillment_model not in ['cgs.fulfillment.audit', 'cgs.fulfillment.ucc']):
            formation_fulfillment = line.fulfillment_workflow_id
            if formation_fulfillment:
                order_data['details'].append(formation_fulfillment._get_order_line_data())
        # Populate order contact data
        account = self.ordered_for_id
        order_data['orderContact'].append(account._get_partner_json(is_account=True))

        primary_contact = self.env['res.partner'].search(
            [('parent_id', '=', account.id), ('category_id.name', 'ilike', 'primary'), ('cgs_type', '=', 'contact')])
        if primary_contact:
            if len(primary_contact) > 1:
                order_data['orderContact'].append(primary_contact[0]._get_partner_json(is_primary=True))
            else:
                order_data['orderContact'].append(primary_contact._get_partner_json(is_primary=True))
        else:
            contacts = account.child_ids.filtered(lambda c: c.cgs_type == 'contact')
            if contacts:
                primary_contact = contacts[0]
                primary = primary_contact._get_partner_json(is_primary=True)
                order_data['orderContact'].append(primary)
        return order_data

    def _send_to_event_bridge(self, order_data):
        if self._context.get('bypass_external_integrations') is not True:
            config = self.env['ir.config_parameter'].sudo()
            event_bridge_endpoint_id = config.get_param('cgs_autograph_integration.event_bridge_endpoint_id')
            event_bridge_region_name = config.get_param('cgs_autograph_integration.event_bridge_region_name')
            client = boto3.client('events', region_name=event_bridge_region_name)
            try:
                response = client.put_events(
                    Entries=[
                        {
                            'Detail': json.dumps(order_data),
                            'Source': SOURCE,
                            'DetailType': DETAIL_TYPE,
                            'EventBusName': event_bridge_endpoint_id
                        }
                    ]
                )
                return response['ResponseMetadata']['HTTPStatusCode']
            except Exception as e:
                raise ValueError(f'Unable to processes autofiling message', e)

    def update_order(self, data, order_id):
        for order_line in self.order_line:
            order_line.product_uom_qty = 0
        order_values = {
            'partner_webhook_url': data['webhookURL'] if 'webhookURL' in data else "",
            'matter_number': str(data['partnerOrderId']) if 'partnerOrderId' in data else "",
        }
        self.update(order_values)
        return order_id
