
def migrate(cr, version):
    cr.execute(
        """
        ALTER TABLE res_partner 
            ADD COLUMN IF NOT EXISTS default_from_name_id int4,
            ADD COLUMN IF NOT EXISTS default_from_email_id int4,
            ADD COLUMN IF NOT EXISTS header_color_inherited boolean,
            ADD COLUMN IF NOT EXISTS header_color_custom varchar,
            ADD COLUMN IF NOT EXISTS brand_signature_line_id int4,
            ADD COLUMN IF NOT EXISTS co_branded_id int4,
            ADD COLUMN IF NOT EXISTS cta_button_color_inherited boolean,
            ADD COLUMN IF NOT EXISTS cta_button_color_custom varchar,
            ADD COLUMN IF NOT EXISTS web_help_url_id int4;
       """
    )
    print("pre migration cgs_account done")
