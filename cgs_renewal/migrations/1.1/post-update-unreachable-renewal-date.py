def migrate(cr, version):
    cr.execute("""
    UPDATE sale_order_line 
    SET next_renewal_date='9000-01-01' 
    WHERE next_renewal_date='9999-12-31';
    """)