
def migrate(cr, version):
    cr.execute("""UPDATE res_partner AS rp
SET entity_count = COALESCE(sub.entity_count, 0)
FROM (
    SELECT account_id, COUNT(*) AS entity_count
    FROM cgs_entity
    WHERE active = TRUE
    GROUP BY account_id
) AS sub
WHERE rp.id = sub.account_id;""")
