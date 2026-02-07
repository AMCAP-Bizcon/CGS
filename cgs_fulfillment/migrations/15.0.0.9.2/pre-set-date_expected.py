def migrate(cr, version):
    cr.execute("""
    UPDATE cgs_fulfillment_workflow fw
    SET date_expected = sub.new_date
    FROM (
        SELECT
            fw.id AS fw_id,
            CASE 
                WHEN pp.tat > 0 THEN MAX(dates.day)
                ELSE fw.create_date + INTERVAL '1 day'
            END AS new_date
        FROM cgs_fulfillment_workflow fw
        JOIN sale_order_line sol ON sol.id = fw.order_line_id
        JOIN product_product pp ON pp.id = sol.product_id
        LEFT JOIN LATERAL (
            SELECT fw.create_date::date + offs AS day
            FROM generate_series(1, pp.tat * 2) AS offs 
            WHERE EXTRACT(ISODOW FROM fw.create_date::date + offs) < 6 
            ORDER BY fw.create_date::date + offs
            LIMIT pp.tat
        ) dates ON pp.tat > 0
        GROUP BY fw.id, pp.tat, fw.create_date
    ) sub
    WHERE fw.id = sub.fw_id;
    """)