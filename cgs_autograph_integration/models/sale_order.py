from odoo import models, fields, api
import requests
import datetime
from odoo.addons.cgs_autograph_integration.const import PARTNER_GET_ORDER


class CgsFulfillmentWorkflow(models.Model):
    _inherit = 'sale.order'

    def _send_webhook_payload(self, event_type, line=None, evidence=None, exception_message=None,
                              exception_code=None):
        config = self.env['ir.config_parameter'].sudo()
        partner_base_url = config.get_param('cgs_autograph_integration.partner_base_url')
        headers = {'Content-Type': 'application/json'}

        order_line_item_number = None
        service_name = None

        if line:
            order_line_item_number = line.item_number
            service_name = line.name

        request_data = {
            "eventType": event_type,
            "timestamp": datetime.datetime.now().isoformat(),
            "orderId": self.name,
            "orderLineId": order_line_item_number,
            "partnerId": self.partner_id.number,
            "partnerAccountId": self.ordered_for_id.externalPartnerAccountId,
            "partnerOrderId": self.matter_number,
            "partnerEntityId": self.entity_id.externalPartnerEntityId,
            "entityName": self.entity_id.name,
            "serviceName": service_name,
            "jurisdiction": self.entity_id.domestic_jurisdiction_id.name,
            "eventPayloadUrl": partner_base_url + PARTNER_GET_ORDER + self.partner_order_id,
            "exceptionMessage": exception_message,
            "exceptionCode": exception_code,
            "evidence": None,
        }
        if evidence:
            request_data['evidence'] = {
                "name": "Evidence.pdf",
                "type": 'application/pdf',
                "file": evidence,
            }
        requests.post(self.partner_webhook_url, headers=headers, json=request_data)

    def get_kit_fulfillment(self):
        for line in self.order_line:
            if line.product_template_id.is_kit():
                return line.fulfillment_workflow_id
        return None
