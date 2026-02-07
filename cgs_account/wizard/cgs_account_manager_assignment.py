from odoo import fields, models, exceptions


class CgsAccountManagerAssignment(models.TransientModel):
    _name = 'cgs.account.manager.assignment'
    _description = 'Set Account Manager Assignment'

    def _get_default_company(self):
        company = self.sale_order_ids.company_id
        if len(company) > 1:
            raise exceptions.ValidationError(
                "Is not possible to assign Account Manager to sale orders from different companies."
            )
        return company.id
    
    def _get_account_manager_domain(self):
        account_manager_group = self.env.ref("cgs_account.cgs_account_manager")
        return f"""[
            ('groups_id', 'in', {account_manager_group.ids}),
            ('company_ids', 'in', company_id)
        ]"""

    account_manager_id = fields.Many2one('res.users', string='Assign To', domain=_get_account_manager_domain)
    company_id = fields.Many2one("res.company", default=_get_default_company)

    @property
    def sale_order_ids(self):
        return self.env['sale.order'].browse(self._context.get('active_ids', []))

    def update_assignments(self):
        # XXX: we need to execute the update one by one because an error on ks_dashboard_ninja/models/ks_odoo_base.py:125
        # ks_dashboard_ninja error is reported so when it is resolved we can revert this change.
        for order in self.sale_order_ids:
            order.user_id = self.account_manager_id
        return {'type': 'ir.actions.act_window_close'}
