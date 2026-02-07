from odoo import api, fields, models, _
from odoo.exceptions import UserError


class CgsPricingInvoiceWizard(models.TransientModel):
    _name = "cgs.pricing.invoice.wizard"
    _description = "Update order pricing and create invoice."

    # TB Pricing Tiers
    # https://corpcreations.atlassian.net/browse/GLXY-1424
    # 1 - 2,500 RA orders / month
    # 2,501 - 3,500 RA orders / month
    # 3,501 - 4,500 RA orders / month
    # 4,501 - 10,000 orders / month
    # 10,000 formation orders / month with 75% RA attachment rate

    tier = fields.Selection(
        selection=[('tier1', '1 - 2,500 RA orders / month'), ('tier2', '2,501 - 3,500 RA orders / month'),
                   ('tier3', '3,501 - 4,500 RA orders / month'), ('tier4', '4,501 - 10,000 orders / month'),
                   ('tier5', '10,000 formation orders / month with 75% RA attachment rate')], required=True,
        default='tier1')

    currency_id = fields.Many2one('res.currency', default=lambda x: x.env.company.currency_id)

    fee_formation = fields.Monetary(string='Formation', required=True, currency_field='currency_id')
    fee_ein = fields.Monetary(string='EIN', required=True, currency_field='currency_id')
    fee_ra = fields.Monetary(string='Registered Agent', required=True, currency_field='currency_id')
    fee_ar = fields.Monetary(string='Annual Report Filing', required=True, currency_field='currency_id')
    fee_s_corp = fields.Monetary(string='S Corp', required=True, currency_field='currency_id')
    fee_dba = fields.Monetary(string='DBA', required=True, currency_field='currency_id')

    fee_operating_agreement = fields.Monetary(string='Operating Agreement', required=True, currency_field='currency_id',
                                              default=15)
    fee_expedite = fields.Monetary(string='Expedite', required=True, currency_field='currency_id',
                                   default=49)

    def action_invoice(self):
        sale_orders = self.env['sale.order'].browse(self._context.get('active_ids', []))
        self._update_prices(sale_orders)
        sale_orders._create_invoices(final=True)
        return sale_orders.action_view_invoice()

    def _update_prices(self, sale_orders):
        for order in sale_orders:

            for line in order.order_line:
                product = line.product_template_id

                # Not all lines will have a product/product template populated, so only recalculate prices if needed
                if product.is_formation():
                    line.service_fee = self.fee_formation
                    line._onchange_costs()

                elif product._is_ra():
                    line.service_fee = self.fee_ra
                    line._onchange_costs()

                elif product._is_ar():
                    line.service_fee = self.fee_ar
                    line._onchange_costs()

                elif product._is_dba():
                    line.service_fee = self.fee_dba
                    line._onchange_costs()

                elif product._is_ein():
                    line.service_fee = self.fee_ein
                    line._onchange_costs()

                elif product._is_scorp():
                    line.service_fee = self.fee_s_corp
                    line._onchange_costs()

    @api.onchange('tier')
    def _on_change_tier(self):
        if self.tier == 'tier1':
            self.fee_formation = 40
            self.fee_ein = 25
            self.fee_ra = 35
            self.fee_ar = 40
            self.fee_s_corp = 25
            self.fee_dba = 30

        elif self.tier == 'tier2':
            self.fee_formation = 30
            self.fee_ein = 20
            self.fee_ra = 30
            self.fee_ar = 35
            self.fee_s_corp = 25
            self.fee_dba = 25

        elif self.tier == 'tier3':
            self.fee_formation = 30
            self.fee_ein = 15
            self.fee_ra = 25
            self.fee_ar = 30
            self.fee_s_corp = 25
            self.fee_dba = 25

        elif self.tier == 'tier4':
            self.fee_formation = 30
            self.fee_ein = 10
            self.fee_ra = 20
            self.fee_ar = 30
            self.fee_s_corp = 20
            self.fee_dba = 25

        elif self.tier == 'tier5':
            self.fee_formation = 25
            self.fee_ein = 10
            self.fee_ra = 18
            self.fee_ar = 25
            self.fee_s_corp = 15
            self.fee_dba = 25
