from odoo import fields, models


BASE_DOMAIN = [
    ('state', 'in', ('sale', 'done')),
    ('fulfillment_status', 'in', ('complete', 'ready_for_delivery'))
]


class CommissionsReportWizard(models.TransientModel):
    _name = 'commissions.report.wizard'

    filters_mode = fields.Selection([('basic', 'Basic'), ('advanced', 'Advanced')], default='basic', required=1)
    fiscal_year = fields.Integer(default=lambda self: fields.Date.context_today(self).year)
    quarter = fields.Selection([('07', 'Q1: July - September'), ('10', 'Q2: October - December'), ('01', 'Q3: January - June'), ('04', 'Q4: April - June')])
    product_or_variant = fields.Selection([('product', 'Service'), ('variant', 'Service Variant')], default='product', string='Filter by service')
    product_ids = fields.Many2many('product.template', string='Services')
    variant_ids = fields.Many2many('product.product', string='Service Variants')
    line_ids = fields.Many2many('sale.order.line', string='Order Line Items', domain=BASE_DOMAIN)

    def get_line_ids(self):
        domain =  BASE_DOMAIN
        if self.fiscal_year:
            start_month = self.quarter or '01'
            start_date=fields.Date.to_date(f'{self.fiscal_year}-{start_month}-01')
            end_date=fields.Date.add(start_date, months=3 if self.quarter else 12)
            domain += [('order_id.date_order', '>=', start_date), ('order_id.date_order', '<', end_date)]
        if self.product_or_variant=='variant' and self.variant_ids:
            domain += [('product_id', 'in', self.variant_ids.ids)]
        elif self.product_ids:
            domain += [('product_id', 'in', self.product_ids.product_variant_ids.ids)]
        return self.env['sale.order.line'].search(domain)

    def check_report(self):
        self.ensure_one()
        data = {}
        lines = self.line_ids if self.filters_mode=='advanced' else self.get_line_ids()
        data['form'] = {
            'id': self.id,
            'ids': lines.ids,
            'model': 'sale.order.line',
        }
        if self.filters_mode != 'advanced':
            data['form']['fiscal_year'] = self.fiscal_year
            if self.quarter:
                quarter = dict(self._fields['quarter']._description_selection(self.env))[self.quarter]
                data['form']['quarter'] = quarter
        return self.with_context(discard_logo_check=True)._print_report(data)

    def _print_report(self, data):
        if self._context.get('excel_report'):
            return self.env.ref('cgs_sales_report.action_report_commissions_excel').report_action(self, data=data)
        else:
            return self.env.ref('cgs_sales_report.action_report_commissions').with_context(landscape=True).report_action(self, data=data)
