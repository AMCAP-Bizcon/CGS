from odoo import fields, models


class ResConfigSettings(models.TransientModel):
    _inherit = "res.config.settings"

    unallocated_cash_account_id = fields.Many2one(
        comodel_name="account.account",
        readonly=False,
        related="company_id.unallocated_cash_account_id",
        domain=lambda self: f"[('deprecated', '=', False), ('company_id', '=', company_id), ('user_type_id', '=', {self.env.ref('account.data_account_type_current_liabilities').id})]",
        help="Account within the accounting system to accurately track customer funds received before\n"
        "an invoice is generated, or for credit memos that do not result in an immediate refund.\n"
        "This will improve financial accuracy and provide better visibility into customer credits.",
    )
