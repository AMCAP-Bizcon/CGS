from odoo import fields, models
from .commissions_report_wizard import BASE_DOMAIN


class AccountSizeWizard(models.TransientModel):
    _name = 'account.size.report.wizard'

    filters_mode = fields.Selection([('basic', 'Basic'), ('advanced', 'Advanced')], default='basic', required=1)
    date_range = fields.Boolean()
    start_date = fields.Date(default=lambda self: fields.Date.context_today(self).replace(month=1, day=1))
    end_date = fields.Date(default=fields.Date.context_today)
    product_or_variant = fields.Selection([('product', 'Service'), ('variant', 'Service Variant')], default='product', string='Filter by service')
    product_ids = fields.Many2many('product.template', string='Services')
    variant_ids = fields.Many2many('product.product', string='Service Variants')
    line_ids = fields.Many2many('sale.order.line', string='Order Line Items', domain=BASE_DOMAIN)
    partner_ids = fields.Many2many('res.partner')
    
    def get_partner_ids(self):
        domain = self.get_line_domain()
        if self.partner_ids:
            res = self.partner_ids
        else:
            res = self.env['sale.order.line'].search(domain).order_id.ordered_for_id
        return res.with_context(profit_forced_domain=domain)

    def get_line_domain(self):
        if self.filters_mode == 'advanced' and self.line_ids:
            return [('id', 'in', self.line_ids)]
        domain =  BASE_DOMAIN
        if self.start_date:
            domain.append(('order_id.date_order', '>=', self.start_date))
        if self.end_date:
            domain.append(('order_id.date_order', '<', self.end_date))
        if self.product_or_variant == 'variant' and self.variant_ids:
            domain += [('product_id', 'in', tuple(self.variant_ids.ids))]
        elif self.product_ids:
            domain += [
                ('product_id', 'in', tuple(self.product_ids.product_variant_ids.ids))]
        return domain

    def check_report(self):
        self.ensure_one()
        return self.with_context(discard_logo_check=True)._print_report()

    def _print_report(self):
        if self._context.get('excel_report'):
            return self.env.ref('cgs_sales_report.action_report_account_size_excel').report_action(self)
        else:
            return self.env.ref('cgs_sales_report.action_report_account_size').with_context(landscape=True).report_action(self)
