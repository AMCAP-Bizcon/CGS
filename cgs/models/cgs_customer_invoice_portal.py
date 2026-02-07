from odoo import models, fields


class CgsCustomerInvoicePortal(models.Model):
    _name = "cgs.customer.invoice.portal"

    name = fields.Char(required=True)
    active = fields.Boolean(default=True)