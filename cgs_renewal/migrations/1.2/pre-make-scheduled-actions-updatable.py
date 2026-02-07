def migrate(cr, version):
    cr.execute("""
    UPDATE ir_model_data 
    SET noupdate=False 
    WHERE module='cgs_renewal' AND name IN ('cgs_renewal_create_renewal_quotes_schedule_action', 'cgs_renewal_compute_renewal_date_schedule_action', 'cgs_renewal_create_renewal_proforma_schedule_action');
    """)