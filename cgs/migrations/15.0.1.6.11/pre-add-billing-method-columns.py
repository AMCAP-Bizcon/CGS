
def migrate(cr, version):
    cr.execute(
        """
        ALTER TABLE res_partner 
            ADD COLUMN IF NOT EXISTS ar_filing_billing_method_id int4,
            ADD COLUMN IF NOT EXISTS sop_billing_method_id int4,
            ADD COLUMN IF NOT EXISTS billing_in_arrears_frequency_id int4;
        ALTER TABLE res_company
            ADD COLUMN IF NOT EXISTS ar_filing_billing_method_id int4,
            ADD COLUMN IF NOT EXISTS sop_billing_method_id int4,
            ADD COLUMN IF NOT EXISTS billing_in_arrears_frequency_id int4;
       """
    )
