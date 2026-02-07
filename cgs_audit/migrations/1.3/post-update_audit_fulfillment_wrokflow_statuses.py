from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env.cr.execute("""
                   UPDATE cgs_fulfillment_audit
                   SET audit_workflow_status = CASE
                                                   WHEN audit_workflow_status = 'ready' THEN '10_ready'
                                                   WHEN audit_workflow_status = 'in_progress' THEN '20_in_progress'
                                                   WHEN audit_workflow_status = 'research' THEN '30_research'
                                                   WHEN audit_workflow_status = 'complete' THEN '40_complete'
                                                   ELSE audit_workflow_status
                       END
                   WHERE audit_workflow_status IN ('ready', 'in_progress', 'research', 'complete');
                   """)
    order_model = env['sale.order']
    env.add_to_compute(order_model._fields['external_audit_status'],
                       order_model.search([('audit_config_id', '!=', False)]))
    order_model.recompute()
