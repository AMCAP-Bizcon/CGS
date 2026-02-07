from datetime import datetime, timedelta
import urllib.parse

from odoo import http, fields, _
from odoo.addons.sale.controllers import portal
from odoo.exceptions import AccessError, MissingError
from odoo.http import request
from odoo.addons.portal.controllers.portal import pager as portal_pager
from odoo.osv.expression import OR, AND
from odoo.addons.cgs.const import SUBSCRIPTION_DISABLED


class CustomerPortal(portal.CustomerPortal):

    _items_per_page = 50

    # ------------------------------------------------------------
    # Partner Order List
    # ------------------------------------------------------------
    @http.route(['/my/partner/orders', '/my/partner/orders/page/<int:page>'], type='http', auth="user", website=True)
    def portal_my_partner_orders(self, page=1, date_begin=None, date_end=None, sortby=None, filterby=None, search=None, search_in='all', **kw):
        values = self._prepare_portal_layout_values()
        partner = request.env.user.partner_id
        sale_order = request.env['sale.order']
        domain = self._prepare_partner_orders_domain(partner)
        searchbar_sortings = self._get_partner_sale_searchbar_sortings()

        # default sortby order
        if not sortby:
            sortby = 'date'
        sort_order = searchbar_sortings[sortby]['order']
        if date_begin and date_end:
            domain += [('date_order', '>', date_begin), ('date_order', '<=', date_end)]
        searchbar_filters = {
            'all': {'label': _('All'), 'domain': []},
            'status_open': {'label': _('Open'), 'domain': [
                ('external_status', 'in', ['In Progress', 'Waiting for Client', 'Waiting for State'])]},
            'status_closed': {'label': _('Closed'), 'domain': [('external_status', 'in', ['Cancelled', 'Complete'])]},
            'status_completed': {'label': _('Complete'), 'domain': [('external_status', '=', 'Complete')]},
            'status_in_progress': {'label': _('In Progress'), 'domain': [('external_status', '=', 'In Progress')]},
            'status_waiting_for_client': {'label': _('Waiting for Client'),
                                          'domain': [('external_status', '=', 'Waiting for Client')]},
            'status_waiting_for_state': {'label': _('Waiting for State'),
                                         'domain': [('external_status', '=', 'Waiting for State')]},
            'active_subscriptions': {'label': _('Active Subscriptions'), 'domain': [
                ('state', 'in', ['sale', 'done']),
                ('order_line.is_active_subscription', '=', 'True'),
            ]},
            'past_week': {'label': _('Past Week'), 'domain': [
                ('date_order', '>', fields.Datetime.to_string(datetime.now() - timedelta(weeks=1)))]},
            'past_month': {'label': _('Past Month'), 'domain': [
                ('date_order', '>', fields.Datetime.to_string(datetime.now() - timedelta(days=30)))]},
            'past_year': {'label': _('Past Year'), 'domain': [
                ('date_order', '>', fields.Datetime.to_string(datetime.now() - timedelta(days=365)))]},
        }
        # default filter by value
        if not filterby:
            filterby = 'status_open'
        domain += searchbar_filters[filterby]['domain']
        searchbar_inputs = self._task_get_searchbar_inputs()
        if search and search_in:
            domain += self._task_get_search_domain(search_in, search)

        # count for pager
        order_count = sale_order.sudo().search_count(domain)
        # pager
        pager = portal_pager(
            url="/my/partner/orders",
            url_args={'date_begin': date_begin, 'date_end': date_end, 'sortby': sortby, 'filterby': filterby, 'search': search, 'search_in': search_in},
            total=order_count,
            page=page,
            step=self._items_per_page
        )
        # content according to pager
        orders = sale_order.sudo().search(domain, order=sort_order, limit=self._items_per_page, offset=pager['offset'])
        request.session['my_orders_history'] = orders.ids[:100]
        values.update({
            'date': date_begin,
            'orders': orders.sudo(),
            'page_name': 'partner_order',
            'pager': pager,
            'default_url': '/my/partner/orders',
            'searchbar_sortings': searchbar_sortings,
            'sortby': sortby,
            'filterby': filterby,
            'searchbar_filters': searchbar_filters,
            'searchbar_inputs': searchbar_inputs,
            'search_in': search_in,
            'search': search,
        })
        return request.render("cgs_portal.cgs_portal_partner_orders", values)

    def _get_partner_sale_searchbar_sortings(self):
        return {
            'date': {'label': _('Order Date'), 'order': 'date_order desc'},
            'status': {'label': _('Status'), 'order': 'external_status'},
            'entity': {'label': _('Entity'), 'order': 'ro_entity_name_searchable'},
        }

    def _task_get_searchbar_inputs(self):
        values = {
            'all': {'input': 'all', 'label': _('Search in All'), 'order': 1},
            'name': {'input': 'name', 'label': _('Search in Sales Order #'), 'order': 5},
            'partner_order_id': {'input': 'partner_order_id', 'label': _('Search in Request ID'), 'order': 6},
            'ordered_for_id': {'input': 'ordered_for_id', 'label': _('Search in Customer Name'), 'order': 7},
            'entity_id': {'input': 'entity_id', 'label': _('Search in Entity'), 'order': 8},
            'domestic_jurisdiction_id': {'input': 'domestic_jurisdiction_id', 'label': _('Search in Jurisdiction'), 'order': 9},
        }
        return dict(sorted(values.items(), key=lambda item: item[1]["order"]))

    def _task_get_search_domain(self, search_in, search):
        search_domain = []
        if search_in in ('name', 'all'):
            search_domain.append([('name', 'ilike', search)])
        if search_in in ('partner_order_id', 'all'):
            search_domain.append([('partner_order_id', 'ilike', search)])
        if search_in in ('ordered_for_id', 'all'):
            search_domain.append([('ordered_for_id.name', 'ilike', search)])
        if search_in in ('entity_id', 'all'):
            search_domain.append([('entity_id', 'ilike', search)])
        if search_in in ('domestic_jurisdiction_id', 'all'):
            search_domain.append([('entity_id.domestic_jurisdiction_id', 'ilike', search)])
        return OR(search_domain)

    def _prepare_home_portal_values(self, counters):
        values = super()._prepare_home_portal_values(counters)
        partner = request.env.user.partner_id

        SaleOrder = request.env['sale.order']
        if 'partner_order_count' in counters:
            domain = self._prepare_partner_orders_domain(partner)
            values['partner_order_count'] = SaleOrder.sudo().search_count(domain) \
                if SaleOrder.check_access_rights('read', raise_exception=False) else 0

        return values

    def _prepare_partner_orders_domain(self, partner):
        return [
            ('partner_id.parent_id', '=', partner.parent_id.id),
            ('company_id', '=', request.env.user.company_id.id),
        ]

    def _prepare_partner_order_lines_domain(self, partner):
        return [
            ('order_id.partner_id.parent_id', '=', partner.parent_id.id),
            ('order_id.company_id', '=', request.env.user.company_id.id),
        ]

    # ------------------------------------------------------------
    # Partner Order Details
    # ------------------------------------------------------------
    @http.route(['/my/partner/orders/<int:order_id>'], type='http', auth="user", website=True)
    def portal_partner_order_page(self, order_id, report_type=None, access_token=None, message=False, download=False, **kw):
        try:
            if request.env.user.has_group('base.group_portal'):
                # portal users can see order details for any order in the search domain
                order = self._partner_portal_check_access('sale.order', order_id)
            else:
                # if coming from web backend (internal user or with access_token), use odoo access check
                order = self._document_check_access('sale.order', order_id, access_token=access_token)
        except (AccessError, MissingError):
            return request.redirect('/my')

        if report_type in ('html', 'pdf', 'text'):
            return self._show_report(model=order_sudo, report_type=report_type, report_ref='sale.action_report_saleorder', download=download)

        # fulfillment_id and cids parameters are used in the return URL when in preview mode in the web backend
        fulfillment_id = kw.get('fulfillment_id', False)
        cids = kw.get('cids', False)
        try:
            cids = urllib.parse.quote_plus(cids)
        except:
            cids = False
        model = kw.get('model', False)
        message = request.session['message'] if 'message' in request.session else False
        if message:
            request.session['message'] = False
        values = self._prepare_portal_layout_values()

        report_type = 'html'

        registered_agent_unit = None
        for unit in order.entity_id.unit_ids:
            if unit.jurisdiction_id == order.entity_id.domestic_jurisdiction_id:
                registered_agent_unit = unit
                break

        # To avoid needing extra permissions for Partner Portal template to access 'Attribute Value'
        # (product.attribute.value) records, pass entity_type in as a string
        entity_type = order.entity_id.entity_type

        if order.company_id:
            values['res_company'] = order.company_id
        if model and fulfillment_id:
            fulfillment = request.env[model].browse(int(fulfillment_id))
        else:
            fulfillment = None

        ra_disabled = False
        ra_subscription_end_date = None
        domestic_jurisdiction = registered_agent_unit.jurisdiction_id.name if registered_agent_unit else None
        for line in order.order_line:
            if (
                line.jurisdiction_name == domestic_jurisdiction
                and line.product_template_id._is_ra()
                and line.product_template_id.subscription_type != "none"
            ):
                ra_subscription_end_date = (
                    line.subscription_end_date.strftime("%m/%d/%Y") if line.subscription_end_date else None
                )
                ra_disabled = (
                    line.subscription_end_date
                    and line.subscription_end_date >= fields.Date.today()
                    and (
                        not line.is_active_subscription
                        or line.product_uom_qty < 1
                    )
                )

        values.update({
            'partner_sale_order': order,
            'registered_agent_unit': registered_agent_unit,
            'entity_type': entity_type,
            'page_name': 'partner_order_detail',
            'report_type': report_type,
            'access_token': access_token,
            'action': order.sudo()._get_portal_return_action(),
            'fulfillment_id': fulfillment_id,
            'fulfillment': fulfillment,
            'cids': cids,
            'model': model,
            'message': message,
            'download': download,
            'ra_disabled': ra_disabled,
            'ra_subscription_end_date': ra_subscription_end_date
        })
        return request.render('cgs_portal.cgs_partner_order_portal_template', values)

    # ------------------------------------------------------------
    # Partner Order Line Item
    # ------------------------------------------------------------
    @http.route(['/my/partner/orders/lines/<int:order_line_id>'], type='json', auth="user", methods=['POST'])
    def portal_remove_line(self, order_line_id, access_token=None, **post):
        try:
            order_id = request.env['sale.order.line'].sudo().browse(order_line_id).order_id.id
            # validate access rights based on order id
            order = self._partner_portal_check_access('sale.order', order_id, access_token=access_token)
            order_line = order.order_line.filtered(lambda line: line.id == order_line_id)
            return order_line.write({'product_uom_qty': 0})
        except (AccessError, MissingError):
            return request.redirect('/')

    # ------------------------------------------------------------
    # Partner cancel order
    # ------------------------------------------------------------
    @http.route(['/my/partner/orders/<int:order_id>/cancel'], type='json', auth="user", methods=['POST'])
    def cancel_order(self, order_id, access_token=None, **post):
        try:
            order = self._partner_portal_check_access('sale.order', order_id, access_token=access_token)
            result = order.action_cancel()
            return result
        except (AccessError, MissingError):
            return request.redirect('/')



