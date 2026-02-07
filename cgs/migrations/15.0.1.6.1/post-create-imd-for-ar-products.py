import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    products = {
        "product_template_registered_agent_service": "Registered Agent Service",
        "product_template_registered_agent_service_renewal": "Registered Agent Service Renewal",
        "product_template_managed_annual_report_service_fee_only": "Annual Report Filing Service - Opt In",
        "product_template_managed_annual_report_renewal_fee_only": "Managed Annual Report (Renewal Fee Only)",
        "product_template_managed_annual_report_service_state_fee": "Annual Report Filing Service",
        "product_template_annual_report_one_time": "Annual Report Filing - One Time",
        "product_template_managed_annual_report_filing_state_fee_only": "Annual Report Filing - from Subscription",
        "product_template_formation": "Formation",
        "product_template_qualification": "Qualification",
        "product_template_ein": "EIN",
        "product_template_s_corp": "S Corp",
        "product_template_dba_registration": "DBA Registration",
        "product_template_seal": "Seal",
        "product_template_kit_domestic": "Kit Domestic",
        "product_template_kit_domestic_express": "Kit Domestic Express",
        "product_template_kit_electronic": "Kit Electronic",
        "product_template_kit_international": "Kit International",
        "product_template_operating_agreement": "Operating Agreement",
        "product_template_initial_report_service": "Initial Report Service",
        "product_template_change_of_registered_agent": "Change of Registered Agent",
        "product_template_written_consent_letter": "Written Consent Letter",
        "product_template_good_standing_certificate": "Good Standing Certificate",
        "product_template_good_standing_long_form": "Good Standing Long Form",
        "product_template_certified_copy": "Certified Copy"
    }
    duplicates = {
        "product_template_registered_agent_service_renewal": "product_template_registered_agent_service",
        "product_template_managed_annual_report_renewal_fee_only": "product_template_managed_annual_report_service_fee_only",
    }
    failed = []
    for xml_id, product_name in products.items():
        # Search for the existing product template
        product = env["product.template"].search([("name", "=", product_name)], limit=1)
        if not product and xml_id in duplicates:
            to_duplicate = env["product.template"].search([("name", "=", products[duplicates[xml_id]])], limit=1)
            product = to_duplicate.copy({"name": product_name})
        if product:
            # Check if an external ID already exists under any module for the template
            existing_ir_model_data = env["ir.model.data"].search([
                ("model", "=", "product.template"),
                ("res_id", "=", product.id)
            ], limit=1)
            if existing_ir_model_data:
                existing_ir_model_data.name = xml_id
                existing_ir_model_data.module = 'cgs'
                existing_ir_model_data.noupdate = True
            else:
                #Create an external ID entry in ir.model.data
                env["ir.model.data"].create({
                    "module": 'cgs',
                    "name": xml_id,
                    "model": "product.template",
                    "res_id": product.id,
                    "noupdate": True,
                })
            _logger.info(f"Registered {xml_id} for product: {product_name}")
        else:
            failed.append(product_name)
    if failed:
        raise ValueError(failed)

    # Update cgs_response_deadline_setting 
    env.cr.execute("""
    UPDATE cgs_response_deadline_setting
        SET value = 'cgs.product_template_managed_annual_report_service_state_fee'
        WHERE id IN (SELECT res_id FROM ir_model_data WHERE module='cgs' AND name='ar_sub_pdt_fs');
    """)

    env.cr.execute("""
    UPDATE cgs_response_deadline_setting
        SET value = 'cgs.product_template_managed_annual_report_service_fee_only'
        WHERE id IN (SELECT res_id FROM ir_model_data WHERE module='cgs' AND name='ar_sub_pdt_fs_opt_in');
    """)
