from odoo import fields, models


class AccountAccount(models.Model):
    _inherit = "account.account"

    # Needed to filter records in the Unallocated Cash Journal Items action.
    unallocated_cash_account_for_bu_ids = fields.One2many(
        "res.company", "unallocated_cash_account_id"
    )
