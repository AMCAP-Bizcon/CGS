from odoo import models, fields


class InvoiceType(models.Model):
    _name = "cgs.invoice.type"
    _description = "Invoice Type"

    name = fields.Char(string="Name", required=True)
    active = fields.Boolean(default=True)
    _sql_constraints = [
        (
            "name_uniq",
            "unique(name)",
            "Name must be unique!",
        )
    ]
