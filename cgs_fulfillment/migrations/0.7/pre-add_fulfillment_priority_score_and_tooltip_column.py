from odoo import api, SUPERUSER_ID

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    env.cr.execute("""
        ALTER TABLE cgs_fulfillment_workflow
        ADD COLUMN IF NOT EXISTS fulfillment_priority_score INTEGER,
        ADD COLUMN IF NOT EXISTS fulfillment_priority_tooltip VARCHAR;
    """)
