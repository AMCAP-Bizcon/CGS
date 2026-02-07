
from odoo import api, SUPERUSER_ID
def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    # Update cgs_response_deadline_setting
    env.cr.execute("""
    UPDATE cgs_response_deadline_setting
        SET name = 'Managed Annual Report (Service + State Fee)',
            description = 'Managed Annual Report (Service + State Fee)'
        WHERE id IN (SELECT res_id FROM ir_model_data WHERE module='cgs' AND name='ar_sub_pdt_fs');
    """)

    env.cr.execute("""
    UPDATE cgs_response_deadline_setting
         SET name = 'Managed Annual Report (Service Fee Only)',
             description = 'Managed Annual Report (Service Fee Only)'
        WHERE id IN (SELECT res_id FROM ir_model_data WHERE module='cgs' AND name='ar_sub_pdt_fs_opt_in');
    """)
