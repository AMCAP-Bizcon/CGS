
def migrate(cr, version):
    # 1. Create the column if it does not exist
    cr.execute(
        """
        ALTER TABLE sale_order_line
            ADD COLUMN IF NOT EXISTS state_cost numeric;
        """
    )

    # 2. Populate existing values based on compute logic
    cr.execute(
        """
        UPDATE sale_order_line
        SET state_cost = COALESCE(base_cost, 0) + COALESCE(expedite_cost, 0);
        """
    )