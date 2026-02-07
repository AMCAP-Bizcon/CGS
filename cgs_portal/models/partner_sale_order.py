from odoo import models


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    def _compute_partner_portal_access_url(self):
        super(SaleOrder, self)._compute_partner_portal_access_url()
        for order in self:
            order.partner_portal_access_url = '/my/partner/orders/%s' % (order.id)

    def preview_partner_sale_order(self):
        self.ensure_one()
        return {
            'type': 'ir.actions.act_url',
            'target': 'new',
            'url': self.get_partner_portal_url(),}
