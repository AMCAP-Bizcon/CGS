
def migrate(cr, version):
    cr.execute(
        """
        ALTER TABLE res_partner 
            ADD COLUMN IF NOT EXISTS sop_cover_sheet_required_id int4,
            ADD COLUMN IF NOT EXISTS sop_from_name_id int4,
            ADD COLUMN IF NOT EXISTS sop_from_email_id int4,
            ADD COLUMN IF NOT EXISTS gov_from_name_id int4,
            ADD COLUMN IF NOT EXISTS gov_from_email_id int4;
       """
    )
    print("pre migration cgs_account done")
