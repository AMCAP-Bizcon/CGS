def migrate(cr, version):
    cr.execute("""
    UPDATE account_move_line am
SET service_period = 
    CASE                                                             
        WHEN sol.subscription_start_date IS NOT NULL 
        THEN TO_CHAR(sol.subscription_start_date, 'MM/YY') 
             || ' - ' || 
             COALESCE(TO_CHAR(sol.subscription_end_date, 'MM/YY'), '')
        ELSE ''
    END                           
FROM sale_order_line sol
WHERE am.sale_line_id = sol.id;
    """)
