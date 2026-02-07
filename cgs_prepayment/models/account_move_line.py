from odoo import models


class AccountMoveLine(models.Model):
    _inherit = "account.move.line"

    def remove_move_reconcile(self):
        # Check if any associated moves are prepayment reconciliation moves. If found,
        # modify the recordset's context to include 'from_reconcile_prepayment=True'.
        # This context flag is used to signal that the unreconciliation is being performed
        # on a prepayment move.
        if any(m.prepayment_reconciliation_move for m in self.move_id):
            self = self.with_context(from_reconcile_prepayment=True)
        return super(AccountMoveLine, self).remove_move_reconcile()
