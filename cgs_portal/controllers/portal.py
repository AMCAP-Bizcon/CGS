from datetime import datetime, timedelta

from odoo import http, fields, _, SUPERUSER_ID
from odoo.addons.sale.controllers import portal
from odoo.exceptions import AccessError, MissingError
from odoo.http import request


class CustomerPortal(portal.CustomerPortal):
    _items_per_page = 50

    @http.route(['/my', '/my/home'], type='http', auth="user", website=True)
    def home(self, **kw):
        values = self._prepare_portal_layout_values()
        partner = request.env.user.partner_id
        domain = self._prepare_partner_orders_domain(partner)
        order_lines_domain = self._prepare_partner_order_lines_domain(partner)

        sale_order = request.env['sale.order']
        in_progress_domain = domain + [('external_status', '=', 'In Progress')]
        in_progress_count = sale_order.sudo().search_count(in_progress_domain)
        domain_completed = domain + [('external_status', '=', 'Complete')]
        completed_count = sale_order.sudo().search_count(domain_completed)
        domain_waiting_for_client = domain + [('external_status', '=', 'Waiting for Client')]
        waiting_for_client_count = sale_order.sudo().search_count(domain_waiting_for_client)
        domain_waiting_for_state = domain + [('external_status', '=', 'Waiting for State')]
        waiting_for_state_count = sale_order.sudo().search_count(domain_waiting_for_state)

        sale_order_line = request.env['sale.order.line']
        domain_active_subscriptions = order_lines_domain + [('is_active_subscription', '=', True)]
        active_subscriptions_count = sale_order_line.sudo().search_count(domain_active_subscriptions)

        values.update({
            'in_progress_count': in_progress_count,
            'completed_count': completed_count,
            'waiting_for_client_count': waiting_for_client_count,
            'waiting_for_state_count': waiting_for_state_count,
            'active_subscriptions_count': active_subscriptions_count,
            'page_name': 'home',
        })
        return request.render("cgs_portal.cgs_portal_my_home", values)

    def _partner_portal_check_access(self, model_name, document_id, access_token=None):
        document = request.env[model_name].browse([document_id])
        document_sudo = document.with_user(SUPERUSER_ID).exists()
        if not document_sudo:
            raise MissingError(_("This document does not exist."))
        if model_name == 'sale.order' and not access_token:
            try:
                if document_sudo.company_id != request.env.user.company_id or \
                        document_sudo.partner_id.parent_id != request.env.user.partner_id.parent_id:
                    raise AccessError(_("You don't have access to this document."))
                else:
                    # ensure access_token is available for portal, such as with message thread widget
                    # this is not the same token as the backend preview token
                    document_sudo._portal_ensure_token()
            except AccessError:
                raise
        else:
            return self._document_check_access(model_name, document_id, access_token)
        return document_sudo
