from odoo import models, fields, _
from odoo.addons.cgs_purchase.const import EXPENSE_ACCOUNT
from odoo.exceptions import ValidationError


class AccountMove(models.Model):
    _inherit = "account.move"

    total_amount_message = fields.Text(
        default="It is important to verify that the total amount in the Vendor Invoice matches the total amount in the Vendor Bill when making changes.",
        readonly=True,
    )
    reconcilation_message = fields.Text(
        default="It is the user's responsibility to reconcile the discrepancy in the Vendor Bill.",
        readonly=True,
    )
    wizard_invoice_total = fields.Float(string="Invoice Total")
    total_vendor_service_fee = fields.Monetary(
        compute="_compute_total_vendor_service_fee", string="Vendor Service Fee"
    )

    def write(self, vals):
        res = super(AccountMove, self).write(vals)
        if self.env.context.get("handling_discrepancy_line"):
            return res
        for record in self:
            if (
                record.move_type == "in_invoice"
                and record.state == "draft"
                and record.wizard_invoice_total
            ):
                record.with_context(
                    handling_discrepancy_line=True
                )._handle_vendor_bill_discrepancy_line()
        return res

    def _handle_vendor_bill_discrepancy_line(self):
        line = self._get_vendor_bill_discrepancy_line()
        #Dont create or update discrepancy line when total bill amount is same as the amount provided by user via wizard
        if self.wizard_invoice_total == self.amount_total:
            if line and line.price_total == 0:
                line.unlink()
            return

        amount = self.wizard_invoice_total - (self.amount_total - line.price_total)
        values = self._prepare_vendor_bill_discrepancy_line(amount, line)
        self.invoice_line_ids = [
            (
                fields.Command.update(line.id, values)
                if line
                else fields.Command.create(values)
            )
        ]
        #Delete vendor bill discrepancy line if price_total = 0 and set wizard_invoice_total on account move to 0
        if line and line.price_total == 0:
            line.unlink()
            self.wizard_invoice_total = 0

    def _prepare_vendor_bill_discrepancy_line(self, amount, line):
        return (
            {
                "price_unit": amount,
                "base_cost": amount,
                "debit": max(0, amount),
                "credit": max(0, -amount),
                "balance": amount,
            }
            if line
            else {
                "account_id": self._get_account_id(),
                "price_unit": amount,
                "product_id": self.env.ref('cgs_purchase.product_vendor_adjustment').id,
                "auto_created_vendor_discrepancy_line": True,
                "quantity": 1,
                "base_cost": amount,
            }
        )

    def _get_vendor_bill_discrepancy_line(self):
        return self.invoice_line_ids.filtered(
            lambda l: not l.fulfillment_workflow_id
            and not l.sale_line_id
            and l.auto_created_vendor_discrepancy_line is True
        )[:1]

    def action_view_cgs_vendor_fulfillment_lines_wizard(self):
        if self.state != "draft":
            raise ValidationError(
                "Fulfillment line items can only be added in draft mode"
            )

        context = {
            "vendor": self.partner_id.id,
            "is_vendor_bill_wizard": False,
            "billed_line_ids": self._get_billed_line_ids(self.partner_id.id),
        }

        return {
            "name": _("Create a Bill"),
            "view_mode": "form",
            "view_id": self.env.ref("cgs_purchase.view_cgs_vendor_invoice_lines").id,
            "res_model": "cgs.vendor.invoice.lines",
            "type": "ir.actions.act_window",
            "target": "new",
            "context": context,
        }

    def _compute_total_vendor_service_fee(self):
        for account_move in self:
            account_move.total_vendor_service_fee = 0
            for line_id in account_move.line_ids:
                account_move.total_vendor_service_fee += (
                    line_id.vendor_service_fee * line_id.quantity
                )

    def _get_billed_line_ids(self, vendor):
        bill_line_ids = self.env["account.move.line"].search(
            [
                ("fulfillment_workflow_id.vendor", "=", vendor),
                ("move_id.move_type", "=", "in_invoice"),
                ("move_id.state", "in", ("draft", "posted")),
            ]
        )
        return bill_line_ids.fulfillment_workflow_id.order_line_id.ids

    def _get_account_id(self):
        account = self.env["account.account"].search(
            [("name", "=", EXPENSE_ACCOUNT), ("company_id", "=", self.env.company.id)]
        )
        return account.id

    def _create_and_set_price_on_invoice_lines(self, sale_lines):
        amount_total = 0
        vals_list = []
        for line in sale_lines:
            price_unit = line.total_line_cost
            vals = {
                "account_id": self._get_account_id(),
                "price_unit": price_unit,
                "quantity": 1,
                "sale_line_ids": [line.id],
                "fulfillment_workflow_id": line.fulfillment_workflow_id,
            }
            if line.product_id:
                vals['product_id'] = line.product_id.id
            vals_list.append(vals)
            amount_total += price_unit
        self.with_context(check_move_validity=False).write(
            {"invoice_line_ids": [fields.Command.create(vals) for vals in vals_list]}
        )
        return amount_total
