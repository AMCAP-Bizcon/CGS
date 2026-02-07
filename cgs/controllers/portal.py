
from odoo import http
from odoo.addons.sale.controllers import portal
from odoo.exceptions import AccessError, MissingError
from odoo.http import request


class CustomerPortal(portal.CustomerPortal):

    @http.route(['/my/orders/<int:order_id>/update_line_dict'], type='json', auth="public", website=True)
    def update_line_dict(self, line_id, remove=False, unlink=False, order_id=None, access_token=None,
                         input_quantity=False, **kwargs):
        try:
            order_sudo = self._document_check_access('sale.order', order_id, access_token=access_token)
        except (AccessError, MissingError):
            return request.redirect('/my')
        order_line = request.env['sale.order.line'].sudo().browse(int(line_id))

        products = order_line.product_id.optional_product_ids
        for product in products:
            for optional_order in order_sudo.sale_order_option_ids:
                if optional_order.line_id and product == optional_order.product_id.product_tmpl_id:
                    optional_order.line_id.unlink()

        return super(CustomerPortal, self).update_line_dict(
            line_id,
            remove=remove,
            unlink=unlink,
            order_id=order_id,
            access_token=access_token,
            input_quantity=input_quantity,
            **kwargs
        )

    @http.route(["/my/orders/<int:order_id>/add_option/<int:option_id>"], type='json', auth="public", website=True)
    def add(self, order_id, option_id, access_token=None, **post):
        order_sudo = self._document_check_access('sale.order', order_id, access_token=access_token)

        option_sudo = request.env['sale.order.option'].sudo().browse(option_id)
        for product in option_sudo.product_id.optional_product_ids:
            for optional_order in order_sudo.sale_order_option_ids:
                if not optional_order.line_id and product == optional_order.product_id.product_tmpl_id:
                    optional_order.add_option_to_order()

        return super(CustomerPortal, self).add(order_id, option_id, access_token)


class PortalAccount(CustomerPortal):

    @http.route(['/my/invoices/<int:invoice_id>'], type='http', auth="public", website=True)
    def portal_my_invoice_detail(self, invoice_id, access_token=None, report_type=None, download=False, **kw):
        """
        This function overrides the function from the PortalAccount class in the account module.
        IMPORTANT: May need refactoring when upgrading Odoo.
        """
        try:
            invoice_sudo = self._document_check_access('account.move', invoice_id, access_token)
        except (AccessError, MissingError):
            return request.redirect('/my')

        if report_type in ('html', 'pdf', 'text'):
            return self._show_report(model=invoice_sudo, report_type=report_type, report_ref='account.account_invoices', download=download)

        values = self._invoice_get_page_view_values(invoice_sudo, access_token, **kw)
        if invoice_sudo.company_id:
            values['res_company'] = invoice_sudo.company_id
        return request.render("account.portal_invoice_page", values)


class PaymentPortal(portal.PaymentPortal):

    @http.route('/my/orders/<int:order_id>/transaction', type='json', auth='public')
    def portal_order_transaction(self, order_id, access_token, **kwargs):
        order_sudo = self._document_check_access('sale.order', order_id, access_token)
        kwargs.update({
            'amount': order_sudo.amount_total
        })
        return super(PaymentPortal, self).portal_order_transaction(order_id, access_token, **kwargs)

    @http.route()
    def payment_confirm(self, tx_id, access_token, **kwargs):
        res = super().payment_confirm(tx_id, access_token, **kwargs)
        if res and res.status_code == 200 and res.qcontext.get("tx"):
            # Display the correct logo in a multi-company environment.
            res.qcontext.update(res_company=res.qcontext["tx"].partner_id.company_id)
        return res
