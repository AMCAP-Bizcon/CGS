from odoo import models, _


class Partner(models.Model):
    _inherit = 'res.partner'

    def action_view_cgs_vendor_invoice_wizard(self):
        context = {'default_vendor': self.id}
        return {
            'name': _("Create a Bill"),
            'view_mode': 'form',
            'view_id': self.env.ref('cgs_purchase.view_cgs_vendor_invoice_wizard').id,
            'res_model': 'cgs.vendor.invoice.wizard',
            'type': 'ir.actions.act_window',
            'target': 'new',
            'context' :context
        }