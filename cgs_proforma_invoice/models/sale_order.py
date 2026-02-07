# -*- coding: utf-8 -*-
from odoo import Command, api, fields, models, exceptions


class SaleOrder(models.Model):
    _inherit = "sale.order"

    proforma_invoice_id = fields.Many2one(
        "cgs.proforma.invoice",
        string="Proforma #",
        check_company=True,
    )
    date_confirmed = fields.Date(related="proforma_invoice_id.date_confirmed")

    def write(self, vals):
        proforma_invoice_id = vals.get("proforma_invoice_id")
        if proforma_invoice_id:
            self.check_quotes_for_proforma_invoice(proforma_invoice_id)
        # Hack to bypass singleton expected error on
        # `ks_dashboard_ninja` addon version: 15.0.1.0.7
        # TODO: Remove the loop with the `ks_dashboard_ninja` addon upgrade.
        res = True
        for record in self:
            res &= bool(super(SaleOrder, record).write(vals))
        return res
        # return super().write(vals)

    def check_quotes_for_proforma_invoice(self, proforma_invoice_id=None):
        # Check quotes already in a proforma invoice
        domain = [("proforma_invoice_id", "!=", False)]
        if proforma_invoice_id:
            domain.append(("proforma_invoice_id", "!=", proforma_invoice_id))
        invalid_quotes = self.filtered_domain(domain)
        if invalid_quotes:
            raise exceptions.ValidationError(
                f"Quotes {', '.join(invalid_quotes.mapped('display_name'))} are already tied to a proforma invoice."
            )
        # Check no quotes.
        invalid_quotes = self.filtered_domain([("state", "not in", ("draft", "sent"))])
        if invalid_quotes:
            raise exceptions.ValidationError(
                "Only quotes can be included in a proforma invoice."
            )

        # Check amount to invoice.
        # TODO: Check unpaid amount.
        invalid_quotes = self.filtered_domain([("amount_total", "<=", 0)])
        if invalid_quotes:
            raise exceptions.ValidationError(
                f"Quotes {', '.join(invalid_quotes.mapped('display_name'))} have no amount to invoice."
            )

        # Check invoicing contact.
        customers = self.partner_invoice_id
        if proforma_invoice_id:
            customers |= (
                self.env["cgs.proforma.invoice"].browse(proforma_invoice_id).partner_id
            )
        if len(customers) > 1:
            raise exceptions.ValidationError(
                "Only quotes from the same invoicing contact can be included together in a proforma invoice."
            )

    def get_create_proforma_invoice_action(self):
        self.check_quotes_for_proforma_invoice()
        action = self.env.ref(
            "cgs_proforma_invoice.act_open_cgs_proforma_invoice_view"
        ).read()[0]
        action["view_mode"] = "form"
        action["views"] = [(False, "form")]
        action["context"] = dict(
            self.env.context,
            default_order_ids=[Command.set(self.ids)],
        )
        return action

    @api.model
    def _job_prepare_context_before_enqueue_keys(self):
        res = super()._job_prepare_context_before_enqueue_keys()
        # Allow the default proforma id to be passed to the invoice creation.
        return res + ('default_proforma_invoice_id',)


class SaleOrderLine(models.Model):
    _inherit = "sale.order.line"

    matter_number = fields.Char(related="order_id.matter_number")
