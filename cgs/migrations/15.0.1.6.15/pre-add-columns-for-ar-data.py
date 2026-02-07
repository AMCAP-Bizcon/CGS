
def migrate(cr, version):
    # 1. Create the column if it does not exist
    cr.execute(
        """
        ALTER TABLE sale_order_line
            ADD COLUMN IF NOT EXISTS ar_state_requirements text,
            ADD COLUMN IF NOT EXISTS ar_state_req_notes text,
            ADD COLUMN IF NOT EXISTS ar_custom_fee_one numeric,
            ADD COLUMN IF NOT EXISTS ar_custom_fee_notes text,
            ADD COLUMN IF NOT EXISTS ar_filing_state_fee numeric,
            ADD COLUMN IF NOT EXISTS ar_filing_state_fee_notes text,
            ADD COLUMN IF NOT EXISTS ar_filing_state_tax_fee numeric,
            ADD COLUMN IF NOT EXISTS ar_filing_state_convenience_fee numeric,
            ADD COLUMN IF NOT EXISTS ar_filing_state_penalty numeric;
        """
    )