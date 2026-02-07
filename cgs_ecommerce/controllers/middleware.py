import json

from pydantic import ValidationError

from ..constants import FinalizeOrderRequest
from .controllers import CgsEcommerceApi
from odoo.http import route, request
from ..constants import CreateAccountPaymentMethodRequest, \
    CreateAccountRequest, \
    Contact, CreateOrderRequest
from odoo.http import Response

class CgsEcommerceApiMiddleware(CgsEcommerceApi):
    @route()
    def create_contact(self, account_id):
        try:
            json_data = json.loads(request.httprequest.data)
            contact_data = Contact(**json_data)
        except ValidationError as e:
            response_body = {
                'errors': e.errors()
            }
            return response_body
        return super(CgsEcommerceApiMiddleware, self).create_contact(
            account_id,
            contact_data
        )
    
    @route()
    def create_account(self):
        try:
            json_data = json.loads(request.httprequest.data)
            account_data = CreateAccountRequest(**json_data)
        except ValidationError as e:
            response_body = {
                'errors': e.errors()
            }
            return response_body
        return super(CgsEcommerceApiMiddleware, self).create_account(account_data)
    
    @route()
    def create_account_payment_method(self, account_id):
        try:
            json_data = json.loads(request.httprequest.data)
            payment_method_data = CreateAccountPaymentMethodRequest(**json_data)
        except ValidationError as e:
            response = Response(
                {
                    'errors': e
                },
                status=500,
                headers={'Content-Type': 'application/json'},
            )
            return response
        return super(CgsEcommerceApiMiddleware, self).create_account_payment_method(
            account_id,
            payment_method_data
        )
    
    @route()
    def create_order(self):
        try:
            json_data = json.loads(request.httprequest.data)
            order_data = CreateOrderRequest(**json_data)
        except ValidationError as e:
            response = Response(
                {
                    'errors': e
                },
                status=500,
                headers={'Content-Type': 'application/json'},
            )
            return response
        return super(CgsEcommerceApiMiddleware, self).create_order(order_data)
    
    @route(type='json')
    def finalize_order(self, order_id):
        try:
            json_data = json.loads(request.httprequest.data)
            order_data = FinalizeOrderRequest(**json_data)
        except ValidationError as e:
            errors = json.loads(e.json())
            return {
                'status': 400,
                'error': 'Validation Error',
                'details': errors
            }
        return super(CgsEcommerceApiMiddleware, self).finalize_order(order_id, order_data)