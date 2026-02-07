from odoo import api, fields, models
from odoo.exceptions import ValidationError

class CgsAuditServiceLine(models.Model):
    _name = 'cgs.audit.service.line'
    _description = 'Selected Audit Services with Quantities'

    audit_fulfillment_id = fields.Many2one('cgs.fulfillment.audit', string="Fulfillment", ondelete='cascade')
    service_id = fields.Many2one('product.template', string='Service', required=True)
    selected = fields.Boolean(string='Selected')
    quantity = fields.Integer(string='Quantity')
    has_quantity = fields.Boolean(string="Has Quantity", compute="_compute_has_quantity")
    is_admin_account_manager = fields.Boolean(compute='_compute_is_admin_account_manager')

    @api.constrains('quantity')
    def _check_quantity_positive(self):
        for rec in self:
            if rec.quantity < 0:
                raise ValidationError("Quantity cannot be negative.")

    @api.depends('service_id.tag_ids')
    def _compute_has_quantity(self):
        has_quantity_tag = self.env.ref('cgs.audit_quantity')
        for record in self:
            if has_quantity_tag in record.service_id.tag_ids:
                record.has_quantity = True
            else:
                record.has_quantity = False

    def _compute_is_admin_account_manager(self):
        self.is_admin_account_manager = self.env.user.has_group('cgs_account.cgs_admin_account_manager')
