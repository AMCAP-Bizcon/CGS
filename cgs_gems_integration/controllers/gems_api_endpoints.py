import json
import logging

from odoo import http
from odoo.http import request

_logger = logging.getLogger(__name__)

class CGSGEMSController(http.Controller):

    @http.route('/cgs/gems/account_ids', type='http', auth='user', methods=['GET'], csrf=False)
    def get_gems_account_ids(self, limit=None, offset=0, **kwargs):
        domain = [('gems_account_id', '!=', None), ('gems_account_id', '!=', 0), ('cgs_type', '=', 'account')]
        accounts = request.env['res.partner'].sudo().search(domain, offset=offset, limit=limit)
        if limit or offset:
            global_count = accounts = accounts.search_count(domain)
        else:
            global_count = len(accounts)
        result = []
        for account in accounts:
            result.append({
                'galaxyAccountId': account.id,
                'gemsAccountId': account.gems_account_id,
                'gemsIsActive': account.is_gems_enabled
            })

        return request.make_response(
            json.dumps({"count": global_count, "items": result}),
            headers=[('Content-Type', 'application/json')]
        )

    @http.route('/cgs/gems/entity/<int:galaxy_entity_id>', type='http', auth='user', methods=['GET'], csrf=False)
    def get_gems_entity_information(self, galaxy_entity_id = None):

        entity = request.env['cgs.entity'].sudo().search([("id", "=", galaxy_entity_id)], limit=1)
        result = {
            'gemsEntityId': entity.gems_entity_id if entity.gems_entity_id else None,
            'gemsAccountId': entity.account_id.gems_account_id if entity.account_id.gems_account_id else None,
        }
        return request.make_response(
            json.dumps(result),
            headers=[('Content-Type', 'application/json')]
        )