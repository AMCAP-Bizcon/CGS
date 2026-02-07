from odoo import models, fields, api


class Partner(models.Model):
    _inherit = 'res.partner'

    unit_ids = fields.One2many('cgs.entity.unit', 'account_id')
    ar_unit_count = fields.Integer(compute='_compute_uum_count')
    managed_unit_count = fields.Integer(compute='_compute_uum_count')
    profit = fields.Monetary(compute='_compute_profit')

    def _compute_uum_count(self):
        for record in self:
            active_units = record.unit_ids.filtered_domain(['|', ('ar', '=', 'Y'), ('ra', '=', 'Y')])
            record.uum_count = len(active_units.filtered_domain([('ra', '=', 'Y')]))
            record.ar_unit_count = len(active_units.filtered_domain([('ar', '=', 'Y')]))
            record.managed_unit_count = len(active_units)

    @api.depends_context('profit_forced_domain')
    @api.depends('sale_order_ids.profit')
    def _compute_profit(self):
        """Get the account Profit.

        The account profit include the profit of all the account's contacts.

        """
        self.profit=0
        all_partners_and_children = {}
        all_partner_ids = []
        for partner in self.filtered('id'):
            all_partners_and_children[partner] = self.with_context(
                active_test=False).search([('id', 'child_of', partner.id)]).ids
            all_partner_ids += all_partners_and_children[partner]
        domain = [
            ('order_partner_id', 'in', all_partner_ids),
            ('state', 'not in', ['draft', 'cancel']),
        ]
        context_domain = self.env.context.get('profit_forced_domain')
        if context_domain:
            domain.extend(context_domain)
        profits = self.env['sale.order.line'].read_group(domain,['profit'],['order_partner_id'])
        for partner, child_ids in all_partners_and_children.items():
            partner.profit = sum(
                price['profit']
                for price in profits
                if price['order_partner_id'][0] in child_ids
            )
