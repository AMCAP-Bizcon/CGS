# -*- coding: utf-8 -*-

from odoo import fields, http, _
from odoo.addons.portal.controllers import portal
from odoo.addons.portal.controllers.mail import _message_post_helper
from odoo.exceptions import AccessError, MissingError
from odoo.http import request
from urllib.parse import urljoin


class CustomerPortal(portal.CustomerPortal):

    @http.route(
        ["/my/proforma_invoices/<int:proforma_invoices_id>"],
        type="http",
        auth="public",
        website=True,
    )
    def portal_proforma_invoice_page(
        self,
        proforma_invoices_id,
        report_type=None,
        access_token=None,
        message=False,
        download=False,
        **kw
    ):
        try:
            proforma_invoice_sudo = self._document_check_access(
                "cgs.proforma.invoice", proforma_invoices_id, access_token=access_token
            )
        except (AccessError, MissingError):
            return request.redirect("/my")

        if report_type in ("html", "pdf", "text"):
            return self._show_report(
                model=proforma_invoice_sudo,
                report_type=report_type,
                report_ref="cgs_proforma_invoice.action_report_proforma_invoice",
                download=download,
            )

        # use sudo to allow accessing/viewing proforma invoices for public user
        # only if he knows the private token
        # Log only once a day
        if proforma_invoice_sudo:
            # store the date as a string in the session to allow serialization
            now = fields.Date.today().isoformat()
            session_obj_date = request.session.get(
                "view_quote_%s" % proforma_invoice_sudo.id
            )
            if session_obj_date != now and request.env.user.share and access_token:
                request.session["view_quote_%s" % proforma_invoice_sudo.id] = now
                body = _(
                    "Quotation viewed by customer %s",
                    (
                        proforma_invoice_sudo.partner_id.name
                        if request.env.user._is_public()
                        else request.env.user.partner_id.name
                    ),
                )
                _message_post_helper(
                    "cgs.proforma.invoice",
                    proforma_invoice_sudo.id,
                    body,
                    token=proforma_invoice_sudo.access_token,
                    message_type="notification",
                    subtype_xmlid="mail.mt_note",
                    partner_ids=proforma_invoice_sudo.user_id.sudo().partner_id.ids,
                )

        values = {
            "proforma_invoice": proforma_invoice_sudo,
            "message": message,
            "token": access_token,
            "landing_route": "/shop/payment/validate",
            "bootstrap_formatting": True,
            "partner_id": proforma_invoice_sudo.partner_id.id,
            "report_type": "html",
            "action": request.env.ref(
                "cgs_proforma_invoice.act_open_cgs_proforma_invoice_view"
            ),
        }
        if proforma_invoice_sudo.company_id:
            values["res_company"] = proforma_invoice_sudo.company_id

        return request.render(
            "cgs_proforma_invoice.proforma_invoice_portal_template", values
        )

    @http.route(['/my/proforma_invoices/<int:proforma_invoice_id>/accept'], type='http', auth="public", website=True)
    def portal_proforma_invoices_accept(self, proforma_invoice_id, access_token=None, name=None, signature=None):
        # get from query string if not on json param
        access_token = access_token or request.httprequest.args.get('access_token')
        try:
            proforma_invoice_sudo = self._document_check_access('cgs.proforma.invoice', proforma_invoice_id, access_token=access_token)
        except (AccessError, MissingError):
            return {'error': _('Invalid proforma invoice.')}

        if not proforma_invoice_sudo.has_to_be_accepted():
            return {'error': _('The order is not in a state requiring to be accepted.')}
        proforma_invoice_sudo.action_confirm()
        if len(proforma_invoice_sudo.invoice_ids) == 1:
            invoice = proforma_invoice_sudo.invoice_ids
            query_string = '&success=proforma_sign_ok'
            invoice_path = invoice.get_portal_url(query_string=query_string)
            payment_url = invoice.get_payment_base_url()
            if payment_url:
                return request.redirect(urljoin(payment_url, invoice_path), local=False)
            return request.redirect(invoice_path)
        return request.redirect("/my/proforma_invoices/%s?access_token=%s" % (proforma_invoice_id, access_token))
