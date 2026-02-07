import json
from types import SimpleNamespace

from odoo import http
from odoo.http import request


class CgsApi(http.Controller):

    @http.route(['/cgs/order/formation'], type='json', auth="user", methods=['POST'])
    def index(self, **kw):
        # https://www.odoo.com/forum/help-1/web-controller-when-does-database-transaction-commit-159501
        data = json.loads(request.httprequest.data, object_hook=lambda d: SimpleNamespace(**d))
        order = request.env['sale.order']
        order.create_formation(data)
        return order

    @http.route(['/cgs/entities'], auth="public")
    def get_entities(self, limit=20):
        entities = request.env['cgs.entity'].search([], limit=int(limit), order="id desc")
        response = []
        for entity in entities:
            e = {
                'Name': entity.contact_id.name,
                'Type': str(entity.type),
                'Domestic Jurisdiction': str(entity.state_id.name),
            }
            response.append(e)
        return json.dumps(response)