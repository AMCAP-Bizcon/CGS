from odoo import fields, models, Command
from odoo.osv.expression import AND


class SaleOrder(models.Model):
    _inherit = "sale.order"

    need_proforma = fields.Boolean(copy=False)
    # [G-2681] Indicate if the quote was already processed for renewal proforma invoice.
    # we need this to prevent quotes to be processed multiple time if the
    # proforma invoice is cancelled or deleted by users.
    auto_proforma = fields.Boolean(copy=False)

    def get_renewals_quotes_for_proforma(
        self, additional_domain=None, offset=0, limit=None, order=None, count=False
    ):
        """Get the renewal quotes that require proforma.

        Interface for the renewals process.

        :param additional_domain: :ref:`A search domain <reference/orm/domains>`
                                   to add to search for subscriptions for renewal.

        Params from `model.search` method.
        :param int offset: number of results to ignore (default: none)
        :param int limit: maximum number of records to return (default: all)
        :param str order: sort string
        :param bool count: if True, only counts and returns the number of matching records (default: False)

        :rtype: sale.order recordset if count=False else int
        :returns: at most ``limit`` records matching the search criteria.

        """
        # Quotes created in the current month.
        base_domain = [
            ("need_proforma", "=", True),
            ("proforma_invoice_id", "=", False),
            ("state", "=", "draft"),
            ("amount_total", ">", 0),
        ]
        domain = AND([additional_domain or [], base_domain])
        return self.search(domain, offset=offset, limit=limit, order=order, count=count)

    def _is_ar_renewal_filing(self):
        for line in self.order_line:
            if line.display_type == "line_section":
                continue
            if line.product_template_id._is_ar_from_subs():
                return True
        return False

    def _is_ar_subscription(self):
        for line in self.order_line:
            if line.product_template_id._is_ar_subscription():
                return True
        return False


class CgsProformaInvoice(models.Model):
    _inherit = "cgs.proforma.invoice"

    auto_renewal = fields.Boolean(copy=False)
    is_ar = fields.Boolean(copy=False)

    def create_renewal_proforma(self, quotes, partner_id, default=None, **kwargs):
        """Create a Proforma Invoice for the renewal quotes.

        Interface for the renewals process.

        :param quotes:  sale.order recordset or list of recordset.
        :param partner_id: res.partner singleton recordset. Partner for the proforma invoice.
        :param dict default: default values for renewal proforma invoices.
        :param any kwargs: dynamic parameters for extensions.

        :rtype: cgs.proforma.invoice singleton recordset
        :returns: created proforma invoice.

        """
        account = partner_id.parent_id or partner_id
        res = self.with_company(partner_id.company_id).create(
            account._prepare_renewal_proforma(quotes, partner_id, default)
        )
        res._compute_totals()
        quotes.write({"need_proforma": False, "auto_proforma": True})
        return res

    def _get_confirmation_parameters(self, confirm_orders, create_invoice):
        if create_invoice and self.auto_renewal and self.account_id.implied_renewal_billing_method_id in (
            self.env.ref("cgs.billing_method_manual_invoice"),
            self.env.ref("cgs.billing_method_in_arrears"),
        ):
            create_invoice = False
            if confirm_orders and fields.Date.context_today(self) < self.due_date:
                confirm_orders = False
        return confirm_orders, create_invoice

    def action_confirm(self, confirm_orders=True, create_invoice=True):
        confirm_orders, create_invoice = self._get_confirmation_parameters(confirm_orders, create_invoice)
        return super().action_confirm(confirm_orders, create_invoice)

    def action_create_invoice(self, confirm_orders=True, create_invoice=True):
        confirm_orders, create_invoice = self._get_confirmation_parameters(confirm_orders, create_invoice)
        return super().action_create_invoice(confirm_orders, create_invoice)

    def _is_ar_subscription(self):
        for line in self.order_ids.order_line:
            if line.product_template_id._is_ar_subscription():
                return True
        return False

    def _is_ar_renewal_filing(self):
        for line in self.order_ids.order_line:
            if line.display_type == "line_section":
                continue
            if line.product_template_id._is_ar_from_subs():
                return True
        return False


class ResPartner(models.Model):
    _inherit = "res.partner"

    def _is_renewal_proforma_required(self):
        return self.implied_renewal_proforma_required_id == self.env.ref(
            "cgs.renewal_proforma_required_yes"
        )

    def _prepare_renewal_quote(self, subscription, default=None):
        res = super()._prepare_renewal_quote(subscription, default)
        res["need_proforma"] = self._is_renewal_proforma_required()
        return res

    def _prepare_renewal_proforma(self, quotes, partner_id, default=None):
        """Get the values for the new renewal proforma invoice.

        :param quotes: sale.order recordset. renewal quotes to add to the proforma invoice.
        :param partner_id: res.partner singleton recordset. proforma invoice customer.
        :param dict default: default values for the renewal proforma invoice.

        :rtype: dict
        :returns: values for the new renewal quote.
        """
        res = default or {}
        is_ar = quotes.order_line._is_ar()
        res.update(
            {
                "auto_renewal": True,
                "is_ar": is_ar,
                "partner_id": partner_id.id,
                "account_id": self.id,
                "company_id": partner_id.company_id.id,
                "order_ids": [Command.set(quotes.ids)],
                "pricelist_id": quotes[0].pricelist_id.id,
                "currency_id": quotes[0].currency_id.id,
                "user_id": quotes[0].user_id.id,
            }
        )
        return res
