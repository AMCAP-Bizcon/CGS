from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    _add_date_columns_to_sale_order_line(cr)
    _copy_dates_from_entity_units(cr)


def _add_date_columns_to_sale_order_line(cr):
    # Add new agent fields
    cr.execute("""ALTER TABLE sale_order_line ADD COLUMN IF NOT EXISTS registration_date date,
                                              ADD COLUMN IF NOT EXISTS effective_date date,
                                              ADD COLUMN IF NOT EXISTS termination_date date,
                                              ADD COLUMN IF NOT EXISTS agent_id integer,
                                              ADD COLUMN IF NOT EXISTS state_file_number varchar,
                                              ADD COLUMN IF NOT EXISTS prior_agent_name varchar,
                                              ADD COLUMN IF NOT EXISTS prior_agent_address integer
                                              """)

def _copy_dates_from_entity_units(cr):
    env = api.Environment(cr, SUPERUSER_ID, {})
    agent_service_product_ids = env['product.template'].get_agent_services_products(True).ids
    product_ids_str = ','.join(map(str, agent_service_product_ids))
    """Get all orders having special representation or agent order lines only"""
    sql_query = f"""
        WITH valid_orders AS (
            SELECT so.id AS sale_order_id
            FROM sale_order so
            JOIN sale_order_line sol ON sol.order_id = so.id
            GROUP BY so.id
            HAVING bool_and(sol.product_template_id IN ({product_ids_str}))
        )
        UPDATE sale_order_line sol
        SET agent_id = COALESCE(sol.agent_id, ceu.ra_id),
            registration_date = COALESCE(sol.registration_date, ceu.registration_date),
            effective_date     = COALESCE(sol.effective_date, ceu.effective_date),
            termination_date   = COALESCE(sol.termination_date, ceu.termination_date),
            state_file_number   = COALESCE(sol.state_file_number, ceu.state_file_number),
            prior_agent_name   = COALESCE(sol.prior_agent_name, ceu.prior_registered_agent_name),
            prior_agent_address   = COALESCE(sol.prior_agent_address, ceu.prior_registered_agent_address)
        FROM sale_order so
        JOIN cgs_entity ce ON ce.id = so.entity_id
        JOIN cgs_entity_unit ceu ON ceu.entity_id = ce.id
        WHERE sol.order_id = so.id
        AND sol.product_template_id IN ({product_ids_str})
        AND sol.order_id IN (SELECT sale_order_id FROM valid_orders);
        """
    cr.execute(sql_query)