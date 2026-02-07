# -*- coding: utf-8 -*-
from odoo import fields, models


class AccountMove(models.Model):
    _inherit = "account.move"

    proforma_invoice_id = fields.Many2one(
        "cgs.proforma.invoice",
        string="Proforma #",
        check_company=True,
    )
