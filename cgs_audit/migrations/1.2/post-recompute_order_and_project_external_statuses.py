from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    order_model = env['sale.order']
    env.add_to_compute(order_model._fields['external_audit_status'], order_model.search([('audit_config_id', '!=', False)]))
    order_model.recompute()
    project_model = env['cgs.project']
    env.add_to_compute(project_model._fields['status'], project_model.search([]))
    project_model.recompute()
