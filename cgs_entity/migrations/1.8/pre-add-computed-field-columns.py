from odoo import api, SUPERUSER_ID


def migrate(cr, version=None):
    create_columns(cr)
    set_values(api.Environment(cr, SUPERUSER_ID, {}))


def create_columns(cr):
    """Create new invoicing-related columns in sale_order and account_move tables"""
    cr.execute(
        """
        ALTER TABLE sale_order 
            ADD COLUMN IF NOT EXISTS billing_in_arrears_frequency_id int4;
        ALTER TABLE account_move
            ADD COLUMN IF NOT EXISTS billing_in_arrears_frequency_id int4;
       """
    )


def set_values(env):
    """Set initial values for billing_method_id in sale orders and account moves"""
    # Get generic inherit reference
    inherit = env.ref("cgs.generic_inherit")

    # Define mapping between field names and their corresponding billing methods
    mapping = {
        "transactional_billing_method_id": [
            env.ref("cgs.billing_method_in_arrears"),
            env.ref("cgs.billing_method_pre_pay"),
            env.ref("cgs.billing_method_cc"),
            env.ref("cgs.billing_method_manual_invoice"),
        ],
        "renewal_billing_method_id": [
            env.ref("cgs.billing_method_pre_pay"),
            env.ref("cgs.billing_method_cc"),
            env.ref("cgs.billing_method_auto_invoice"),
            env.ref("cgs.billing_method_manual_invoice"),
        ],
    }

    for field in mapping:
        # Determine if this is for renewal billing
        auto_renewal = field == "renewal_billing_method_id"
        all_sale_ids = []

        # Process each billing method for the current field
        for i, val in enumerate(mapping[field]):
            if i < len(mapping[field]) - 1:
                # Query sale orders with specific billing method
                env.cr.execute(
                    f"""
                    SELECT id FROM sale_order WHERE (auto_convert = %s {auto_renewal and 'or' or 'AND'} auto_created = %s) AND ordered_for_id IN (
                        SELECT sa.id 
                        FROM res_partner sa 
                        LEFT JOIN res_partner ma ON sa.parent_id = ma.id AND sa.cgs_type='account' 
                        WHERE sa.transactional_billing_method_id = %s OR (ma.transactional_billing_method_id = %s AND sa.transactional_billing_method_id= %s)
                    );
                    """,
                    (
                        auto_renewal,
                        auto_renewal,
                        val.id,
                        val.id,
                        inherit.id,
                    ),
                )
            else:
                # Handle remaining sale orders
                if all_sale_ids:
                    env.cr.execute(
                        f"""
                        SELECT id FROM sale_order WHERE (auto_convert = %s {auto_renewal and 'or' or 'AND'} auto_created = %s) AND id NOT IN %s;
                        """,
                        (
                            auto_renewal,
                            auto_renewal,
                            tuple(all_sale_ids or (-1)),
                        ),
                    )
                else:
                    env.cr.execute(
                        f"""
                        SELECT id FROM sale_order WHERE auto_convert = %s {auto_renewal and 'or' or 'AND'} auto_created = %s;
                        """,
                        (auto_renewal, auto_renewal),
                    )

            # Get and store sale order IDs
            sale_ids = [x[0] for x in env.cr.fetchall()]
            all_sale_ids.extend(sale_ids)

            if sale_ids:
                # Update billing method for sale orders
                env.cr.execute(
                    f"""
                    UPDATE sale_order SET billing_method_id = %s WHERE id IN %s;
                    """,
                    (val.id, tuple(sale_ids),),
                )

                # Update billing method for related account moves
                env.cr.execute(
                    f"""
                    UPDATE account_move am
                    SET billing_method_id = %s
                    WHERE am.id IN (
                        SELECT DISTINCT am2.id
                        FROM account_move am2
                        JOIN account_move_line aml ON aml.move_id = am2.id
                        JOIN sale_order_line_invoice_rel rel ON rel.invoice_line_id = aml.id
                        JOIN sale_order_line sol ON rel.order_line_id = sol.id
                        WHERE sol.order_id IN %s
                        AND am2.move_type in ('out_invoice', 'out_refund')
                    )
    
                    """,
                    (
                        val.id,
                        tuple(sale_ids),
                    ),
                )

    env.cr.execute(
        f"""
        UPDATE sale_order SET billing_in_arrears_frequency_id = %s 
        WHERE billing_method_id = %s;
        """,
        (
            env.ref("cgs.billing_in_arrears_frequency_monthly").id,
            env.ref("cgs.billing_method_in_arrears").id,
        ),
    )
