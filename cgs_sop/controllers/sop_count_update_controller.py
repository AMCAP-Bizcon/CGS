import json
import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)
EVENT_TYPES = ["CREATE", "DELETE"]


class CgsSopCountUpdate(http.Controller):

    @http.route(["/cgs/sop/count-update"], auth="user", methods=["POST"], type="json")
    def index(self):
        body = request.jsonrequest
        request_account_id = body["accountId"]
        request_event_type = body["eventType"]
        response = {
            'eventType': request_event_type,
            'result': False
        }
        if request_event_type in EVENT_TYPES and request_account_id.isdigit():
            _logger.info(f"Getting sop data from account: {request_account_id}")
            account = request.env['res.partner'].sudo().search([("id", "=", int(request_account_id))])
            if account.id > 0:
                sop_current_count = account.annual_sop_counter
                response['sopCurrentCount'] = sop_current_count
                response['accountId'] = account.id
                sop_new_count = sop_current_count + 1 if request_event_type == "CREATE" else sop_current_count - 1
                response['result'] = account.write({'annual_sop_counter': sop_new_count})
                response['sopNewCount'] = sop_new_count
            else:
                response['accountId'] = 'account not found'
        else:
            response['eventType'] = request_event_type if request_event_type in EVENT_TYPES else 'invalid event type'
            response['accountId'] = request_account_id if request_account_id.isdigit() else 'invalid account'
        return json.dumps(response, default=lambda k: k.__dict__)

