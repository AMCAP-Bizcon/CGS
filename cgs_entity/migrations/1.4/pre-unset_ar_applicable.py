from odoo import api, SUPERUSER_ID

def migrate(cr, version):
    """Bulk update ar_applicable to False for qualifying Vermont entities."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    env.cr.execute("""
        UPDATE cgs_entity_unit u
        SET ar_applicable = False
        FROM res_country_state s
        WHERE u.jurisdiction_id = s.id
          AND s.name = 'Vermont'
          AND u.entity_type IN ('LLC', 'CORP', 'PLLC')
          AND u.ar_applicable = 'yes';
        
        ALTER TABLE cgs_entity ADD COLUMN fiscal_month_day varchar;
        UPDATE cgs_entity
        SET
          fiscal_year_end_month = TO_CHAR(fiscal_year_end, 'MM'),
          fiscal_year_end_day = TO_CHAR(fiscal_year_end, 'DD'),
          fiscal_month_day = TO_CHAR(fiscal_year_end, 'MM') || '/' || TO_CHAR(fiscal_year_end, 'DD')
        WHERE fiscal_year_end IS NOT NULL;
        
        
        UPDATE cgs_entity
        SET
          fiscal_year_end_month = '',
          fiscal_year_end_day = '',
          fiscal_month_day = ''
        WHERE fiscal_year_end IS NULL;
    """)