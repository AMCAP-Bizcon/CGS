def migrate(cr, version):
    cr.execute("""
    UPDATE cgs_entity_unit
    SET status = 'pending'
    WHERE id IN (
        SELECT entity_unit_id 
        FROM cgs_fulfillment_workflow
        WHERE product_template_id = 26
            AND status NOT IN ('complete', 'cancelled', 'ready_for_delivery')
            AND entity_unit_id IN (
                SELECT u.id 
                FROM cgs_fulfillment_workflow f 
                INNER JOIN cgs_entity_unit u ON u.id = f.entity_unit_id AND f.status<>'cancelled' AND u.status='active' 
                GROUP BY u.id 
                HAVING COUNT(DISTINCT f.order_id) = 1
            )
        )
    """)