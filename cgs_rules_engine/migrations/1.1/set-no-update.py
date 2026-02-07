from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    cr.execute("""
UPDATE ir_model_data
SET noupdate=TRUE
WHERE module='cgs_rules_engine' AND model in ('cgs.delivery.options', 'cgs.document.type', 'cgs.routing.fields.mapping', 'cgs.routing.delivery.method');
               """)
