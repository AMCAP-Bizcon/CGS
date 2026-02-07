
def migrate(cr, version):
    # Unset duplicated_from_id on special agent address for existing agent service orders if any
    cr.execute("""UPDATE res_partner SET duplicated_from_id = NULL
                  WHERE id IN (SELECT distinct agent_id FROM sale_order_line)
                  AND duplicated_from_id IS NOT NULL
               """)
