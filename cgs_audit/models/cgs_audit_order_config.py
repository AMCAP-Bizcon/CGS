from odoo import fields, models


class CgsAuditOrderConfig(models.Model):
    _name = 'cgs.audit.order.config'
    _description = 'Storing the audit confgiuration for audit orders.'

    audit_services = fields.Many2many(
        'product.template',
        string='Audit Services'
    )
