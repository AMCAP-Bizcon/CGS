from odoo import api, SUPERUSER_ID

def migrate(cr, version):
    """Bulk update ar_applicable to False for qualifying Vermont entities."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    env.cr.execute("""
        UPDATE cgs_entity_unit u
        SET ar_applicable = NULL
        FROM res_country_state s
        WHERE u.jurisdiction_id = s.id
          AND s.name = 'Vermont'
          AND u.entity_type IN ('LLC', 'Corp', 'PLLC')
          AND u.ar_applicable IN ('yes','false');
    """)