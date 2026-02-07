from odoo import models


class AccountPartialReconcile(models.Model):
    _inherit = "account.partial.reconcile"

    def unlink(self):
        # Check if we're already processing a prepayment reconciliation
        if self.env.context.get("from_reconcile_prepayment"):
            # If we are, set moves to None to skip additional processing
            prepayment_reconciliation_moves = None
        else:
            # If not in prepayment context, gather all related prepayment moves
            # and add special context flag to prevent recursive processing.
            prepayment_reconciliation_moves = (
                (self.debit_move_id.move_id + self.credit_move_id.move_id)
                .filtered(lambda move: move.prepayment_reconciliation_move)
                .with_context(from_reconcile_prepayment=True)
            )

        # Perform the standard deletion operation
        res = super().unlink()

        # If we found prepayment reconciliation moves earlier:
        if prepayment_reconciliation_moves:
            # Reset moves to draft state before deletion
            prepayment_reconciliation_moves.button_draft()
            # Delete the prepayment reconciliation moves
            prepayment_reconciliation_moves.unlink()
        return res
