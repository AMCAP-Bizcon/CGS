from odoo import models, fields


class AccountMoveLine(models.Model):
    _inherit = 'account.move.line'

    date_due = fields.Date(related="move_id.invoice_date_due")


