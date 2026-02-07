from odoo import models, fields


class Company(models.Model):
    _inherit = "res.company"

    unallocated_cash_account_id = fields.Many2one(
        "account.account",
        domain=lambda self: f"[('deprecated', '=', False), ('company_id', '=', id), ('user_type_id', '=', {self.env.ref('account.data_account_type_current_liabilities').id})]",
    )
