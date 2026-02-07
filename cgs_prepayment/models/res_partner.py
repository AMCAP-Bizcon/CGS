# python
from odoo import api, fields, models


class ResPartner(models.Model):
    _inherit = "res.partner"

    unallocated_cash_amount = fields.Monetary(
        compute="_compute_unallocated_cash_values",
        string="Unallocated Cash",
        help="Sum of residual amounts on posted, unreconciled move lines in the "
        "Unallocated Cash account for this commercial partner.",
    )
    unallocated_cash_move_line_ids = fields.One2many(
        "account.move.line",
        compute="_compute_unallocated_cash_values",
        string="Unallocated Cash Entries",
        help="Posted, unreconciled move lines in the Unallocated Cash account "
        "linked to this partner (including its commercial hierarchy).",
    )

    def _build_unallocated_cash_domain(self):
        """Extracted: build search domain for unallocated cash lines of a partner."""
        commercial_partner = self.commercial_partner_id
        return [
            ("move_id.state", "=", "posted"),
            ("reconciled", "=", False),
            ("amount_residual", "!=", 0),
            ("move_id.commercial_partner_id", "=", commercial_partner.ids),
            ("account_id", "in", self.company_id.unallocated_cash_account_id.ids),
        ]

    @api.depends("company_id", "commercial_partner_id")
    def _compute_unallocated_cash_values(self):
        """Compute both the unallocated move lines and their total residual amount."""
        move_line_model = self.env["account.move.line"]
        for record in self:
            # Guard clause: nothing to compute without a configured account.
            if record.company_id.unallocated_cash_account_id:
                move_domain = record._build_unallocated_cash_domain()
                move_lines = move_line_model.search(move_domain)
                record.unallocated_cash_move_line_ids = move_lines
                record.unallocated_cash_amount = sum(
                    move_lines.mapped("amount_residual")
                )
            else:
                record.unallocated_cash_move_line_ids = False
                record.unallocated_cash_amount = 0.0

    def action_unallocated_cash(self):
        action = self.env.ref("cgs_prepayment.action_unallocated_cash_entries").read()[0]
        action["domain"] = [
            ("move_id.commercial_partner_id", "=", self.commercial_partner_id.ids),
            ("account_id", "in", self.company_id.unallocated_cash_account_id.ids),
        ]
        return action
