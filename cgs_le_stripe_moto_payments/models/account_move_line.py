# -*- coding: utf-8 -*-
from odoo import fields, models


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    payment_reference = fields.Char(related="move_id.payment_id.payment_reference")
