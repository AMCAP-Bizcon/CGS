def migrate(cr, version):
    table = "sale_order_line"

    # 1. Create the column if it does not exist
    cr.execute(
        f"""
            ALTER TABLE {table}
            ADD COLUMN IF NOT EXISTS search_term varchar;
        """
    )

    # 2. Fill in existing values
    cr.execute(
        f"""
            UPDATE {table} t
            SET search_term = st.name
            FROM search_term st
            WHERE t.search_term_id = st.id;
        """
    )
