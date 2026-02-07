import json
from odoo import api, fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    prepayment_reconciliation_move = fields.Boolean()

    def _reverse_move_vals(self, default_values, cancel=True):
        move_vals = super()._reverse_move_vals(default_values, cancel)

        """
        Handles account assignment for refund (credit note) moves based on invoice payment status.
        
        Logic:
        1. If the original invoice is fully paid, and a refund (credit note) is being created,
           the receivable line is reassigned to the company's unallocated cash account (if configured).
        2. Partially paid invoices are currently not supported for this logic, as requirements are unclear.
           A recommended approach would be to prevent users from creating credit notes for unpaid amounts.
        3. Once requirements for partially paid invoices are clarified, this logic can be extended accordingly.
        
        Note:
        - This logic only applies to fully paid or in-payment invoices.
        """
        reverse_entry = False
        if move_vals.get('reversed_entry_id', False):
            reverse_entry = self.env['account.move'].browse(move_vals['reversed_entry_id'])
        if reverse_entry and reverse_entry.payment_state in ('in_payment', 'paid') and move_vals.get('move_type') == 'out_refund' and self.company_id.unallocated_cash_account_id:
            for line_command in move_vals.get('line_ids', []):
                line_vals = line_command[2]
                receivable_account = self.env['account.account'].browse(line_vals['account_id']) if line_vals['account_id'] else False
                partner_id = self.env['res.partner'].with_company(self.company_id).browse(line_vals.get('partner_id')) if line_vals['partner_id'] else False

                if (receivable_account and partner_id
                        and receivable_account.id == partner_id.property_account_receivable_id.id):
                    line_vals['account_id'] = self.company_id.unallocated_cash_account_id.id
        return move_vals

    def _post(self, soft=True):
        posted = super()._post(soft)
        for invoice in posted.filtered(lambda move: move.is_invoice()):
            # Get all posted payments related to this invoice
            payments = invoice.mapped("transaction_ids.payment_id").filtered(
                lambda x: x.state == "posted"
            )

            # Find unreconciled move lines in the unallocated cash account
            move_lines = payments.line_ids.filtered(
                lambda line: line.account_id
                == line.company_id.unallocated_cash_account_id
                and not line.reconciled
            )

            # Reconcile each unreconciled prepayment
            for line in move_lines:
                invoice.reconcile_prepayment(line)

        return posted

    def reconcile_prepayment(self, line):
        """
        Reconciles a prepayment line with the current invoice.

        This method creates a new move to transfer the amount from the unallocated cash
        account to the receivable account, effectively reconciling the prepayment.

        Args:
            line (account.move.line): The prepayment line to reconcile

        Raises:
            UserError: If the reconciliation process fails
        """
        self.ensure_one()

        # Retrieve the partner's receivable account for the invoice company.
        receivable_account = line.with_company(
            self.company_id
        ).partner_id.property_account_receivable_id

        # Find unreconciled receivable lines for this invoice
        invoice_lines = self.line_ids.filtered(
            lambda item: item.account_id == receivable_account and not item.reconciled
        )

        # Calculate the amounts to reconcile
        inv_amount_residual = abs(sum(invoice_lines.mapped("amount_residual")))
        payment_amount_residual = abs(line.amount_residual)

        # Take the minimum of the available amounts for reconciliation
        credit = min((line.credit, inv_amount_residual, payment_amount_residual))
        debit = min((line.debit, inv_amount_residual, payment_amount_residual))

        # Create the reconciliation move
        res = self.with_company(self.company_id).create(
            {
                "partner_id": line.partner_id.id,
                "ref": line.move_id.ref,
                "prepayment_reconciliation_move": True,
                "line_ids": [
                    # Line from unallocated cash account
                    fields.Command.create(
                        {
                            "name": f"Reconcile with: {line.name}",
                            "account_id": line.account_id.id,
                            "partner_id": line.partner_id.id,
                            "debit": credit,
                            "credit": debit,
                        },
                    ),
                    # Line to receivable account
                    fields.Command.create(
                        {
                            "name": f"Reconcile with: {', '.join(set(invoice_lines.mapped('name')))}",
                            "account_id": receivable_account.id,
                            "partner_id": line.partner_id.id,
                            "debit": debit,
                            "credit": credit,
                        },
                    ),
                ],
            }
        )

        # Post the reconciliation move
        res.action_post()

        # Assign the outstanding lines
        for l in line + invoice_lines:
            res.with_context(from_reconcile_prepayment=True).js_assign_outstanding_line(
                l.id
            )

        # Verify reconciliation was successful
        if any(not l.reconciled for l in res.line_ids[:2]):
            self.message_post(
                body=f"Automatically reconciliation failed for payment {line.move_id.name}. Please manually reconcile the payment and invoice.",
                message_type="comment",
                subtype_xmlid="mail.mt_note",
            )
            res.button_draft()
            res.unlink()

    def js_assign_outstanding_line(self, line_id):
        # Skip special handling if we're already in a prepayment reconciliation process
        if not self.env.context.get("from_reconcile_prepayment", False):
            line = self.env["account.move.line"].browse(line_id)
            # Check if:
            # 1. The line is from unallocated cash account
            # 2. There are no unreconciled lines in the current move with the same account
            if (
                line.account_id == line.company_id.unallocated_cash_account_id
                and not self.line_ids.filtered(
                    lambda item: item.account_id == line.account_id
                    and not item.reconciled
                )
            ):
                # If conditions met, process as prepayment reconciliation
                return self.reconcile_prepayment(line)
        # Fall back to standard outstanding line assignment
        return super().js_assign_outstanding_line(line_id)

    def _compute_payments_widget_to_reconcile_info(self):
        super()._compute_payments_widget_to_reconcile_info()
        for move in self:
            unallocated_cash_account = move.company_id.unallocated_cash_account_id
            # Skip if any of these conditions are not met:
            # - No unallocated cash account configured
            # - Move is not posted
            # - Payment state is not 'not_paid' or 'partial'
            # - Move type is not 'out_invoice'
            if (
                not unallocated_cash_account
                or move.state != "posted"
                or move.payment_state not in ("not_paid", "partial")
                or move.move_type != "out_invoice"
            ):
                continue
            # Initialize payment widget values based on existing outstanding credits/debits
            if move.invoice_has_outstanding:
                payments_widget_vals = json.loads(
                    move.invoice_outstanding_credits_debits_widget
                )
            else:
                # Create new empty widget values if no outstanding entries exist
                payments_widget_vals = {
                    "outstanding": True,
                    "content": [],
                    "move_id": move.id,
                }
            # Define search criteria for unallocated cash entries
            domain = [
                ("account_id", "=", unallocated_cash_account.id),
                ("parent_state", "=", "posted"),
                ("partner_id", "=", move.commercial_partner_id.id),
                ("reconciled", "=", False),
                "|",
                ("amount_residual", "!=", 0.0),
                ("amount_residual_currency", "!=", 0.0),
                ("balance", "<", 0.0),
            ]
            for line in self.env["account.move.line"].search(domain):
                if line.currency_id == move.currency_id:
                    # Same foreign currency.
                    amount = abs(line.amount_residual_currency)
                else:
                    # Different foreign currencies.
                    amount = move.company_currency_id._convert(
                        abs(line.amount_residual),
                        move.currency_id,
                        move.company_id,
                        line.date,
                    )

                # Skip if amount rounds to zero in move's currency
                if move.currency_id.is_zero(amount):
                    continue

                # Add line information to widget values
                payments_widget_vals["content"].append(
                    {
                        "journal_name": line.ref or line.move_id.name,
                        "amount": amount,
                        "currency": move.currency_id.symbol,
                        "id": line.id,
                        "move_id": line.move_id.id,
                        "position": move.currency_id.position,
                        "digits": [69, move.currency_id.decimal_places],
                        "date": fields.Date.to_string(line.date),
                        "account_payment_id": line.payment_id.id,
                    }
                )

            # Skip if no content was added
            if not payments_widget_vals["content"]:
                continue

            # Update move with new widget values
            move.invoice_outstanding_credits_debits_widget = json.dumps(
                payments_widget_vals
            )
            move.invoice_has_outstanding = True

    @api.model
    def _cleanup_write_orm_values(self, record, vals):
        res = super()._cleanup_write_orm_values(record, vals)
        # Prevent customer prepayments from being misclassified.
        # Odoo check `destination_account.type == "receivable"`
        if (
            record._name == "account.payment"
            and res.get("partner_type") == "supplier"
            and record.partner_type == "customer"
            and record.destination_account_id
            == record.company_id.unallocated_cash_account_id
        ):
            del res["partner_type"]
        return res
