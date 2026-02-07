from odoo import fields, models


class CgsAuditManagerNextSteps(models.Model):
    _name = 'cgs.audit.manager.next.steps'
    _description = 'Dictating the next steps for Account Manager to review the Audit fulfillment.'

    name = fields.Char(required=True)
    description = fields.Char()
