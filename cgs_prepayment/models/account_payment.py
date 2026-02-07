from odoo import models


class AccountPayment(models.Model):
    _inherit = "account.payment"

    def _compute_destination_account_id(self):
        super()._compute_destination_account_id()
        for payment in self:
            # Prepayments are liabilities until services are delivered/invoiced.
            # "Unallocated Cash" tracks advance payments before revenue recognition.
            # Use "Unallocated Cash" instead of "Receivable" for customer payments
            # for not invoiced services
            if (
                payment.partner_type == "customer"
                and not payment.reconciled_invoice_ids
                and not payment.payment_transaction_id.invoice_ids
                and not payment.payment_transaction_id.sale_order_ids.invoice_ids.filtered_domain(
                    [
                        ("state", "=", "posted"),
                        ("payment_state", "not in", ("paid", "in_payment")),
                    ]
                )
                and payment.company_id.unallocated_cash_account_id
            ):
                payment.destination_account_id = (
                    payment.company_id.unallocated_cash_account_id
                )

    def _seek_for_lines(self):
        liquidity_lines, counterpart_lines, writeoff_lines = super(
            AccountPayment, self
        )._seek_for_lines()
        # The counterpart can be miss classified as writeoff
        # specially on prepayments with multiple writeoff lines.
        if not counterpart_lines and len(writeoff_lines) > 1:
            counterpart_lines = writeoff_lines.filtered_domain(
                [("account_id", "=", self.destination_account_id.id)]
            )[:1]
        return liquidity_lines, counterpart_lines, writeoff_lines
