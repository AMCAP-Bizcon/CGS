from odoo import models, fields


class CgsActionRequiredReason(models.Model):
    _name = 'cgs.fulfillment.action.required.reason'
    _description = 'CGS Fulfillment - Action Required Reason'

    _sql_constraints = [
        ('unique_action_required_reason', 'unique(name)', 'This reason already exists. Please enter a different reason.'),
    ]

    name = fields.Char(required=True)
