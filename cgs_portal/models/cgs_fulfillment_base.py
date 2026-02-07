from odoo import models


class CgsFulfillmentBase(models.AbstractModel):
    _inherit = 'cgs.fulfillment.base'

    def _compute_partner_portal_access_url(self):
        super(CgsFulfillmentBase, self)._compute_partner_portal_access_url()
        for fulfillment in self:
            fulfillment.partner_portal_access_url = '/my/partner/orders/%s' % fulfillment.order_id.id

    def action_partner_portal_preview(self):
        cids = '%2C'.join(str(id) for id in self.env.companies.ids)
        query_string = 'fulfillment_id=%s&cids=%s&model=%s' % (self.id, cids, self._name)
        return {
            'type': 'ir.actions.act_url',
            'target': 'new',
            'url': self.get_partner_portal_url(query_string=query_string)}
