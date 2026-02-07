import logging

from odoo import api, SUPERUSER_ID

_logger = logging.getLogger(__name__)

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    products = {
        "product_template_amended_and_restated_articles": "Amended and Restated Articles",
        "product_template_amendment_domestic": "Amendment Domestic",
        "product_template_amendment_foreign": "Amendment Foreign",
        "product_template_apostillelegalization_service": "Apostille/Legalization Service",
        "product_template_bankruptcy_search": "Bankruptcy Search",
        "product_template_bring_down_certificate": "Bring Down Certificate",
        "product_template_certificate_of_fact": "Certificate of Fact",
        "product_template_dba_cancellation": "DBA Cancellation",
        "product_template_dba_renewal": "DBA Renewal",
        "product_template_dissolution_or_cancellation": "Dissolution or Cancellation",
        "product_template_domestication": "Domestication",
        "product_template_local_level_county_countystatefederal_tax_liens_judgments": "Local Level (County) - County/State/Federal Tax Liens / Judgments",
        "product_template_local_level_county_ucc_search": "Local Level (County) - UCC Search",
        "product_template_merger": "Merger",
        "product_template_name_reservation": "Name Reservation",
        "product_template_nationwide_audit": "Nationwide Audit",
        "product_template_plain_state_ucc_search": "Plain State UCC Search",
        "product_template_preclearance_submission": "Pre-Clearance Submission",
        "product_template_printed_stock_membership_certificates_service": "Printed Stock/Membership Certificates Service",
        "product_template_publication_service": "Publication Service",
        "product_template_regular_copy": "Regular Copy",
        "product_template_resignation_of_registered_agent": "Resignation of Registered Agent",
        "product_template_title_search_commercial": "Title Search - Commercial",
        "product_template_ucc_and_tax_lien_search_state": "UCC and Tax Lien Search (STATE)",
        "product_template_ucc_copy": "UCC Copy",
        "product_template_ucc_filing_state": "UCC Filing (STATE)",
        "product_template_withdrawal": "Withdrawal",
        "product_template_apostille_for_non_filed_document": "Apostille for Non-Filed Document",
        "product_template_assignments_of_rents_and_leases": "Assignments of Rents and Leases",
        "product_template_boat_class_1_1_year": "Boat Class 1 - 1 Year",
        "product_template_boat_class_1_3_year": "Boat Class 1 - 3 Year",
        "product_template_boat_class_2_1_year": "Boat Class 2 - 1 Year",
        "product_template_boat_class_2_3_year": "Boat Class 2 - 3 Year",
        "product_template_boat_class_3_1_year": "Boat Class 3 - 1 Year",
        "product_template_boat_class_3_3_year": "Boat Class 3 - 3 Year",
        "product_template_boat_class_4_1_year": "Boat Class 4 - 1 Year",
        "product_template_boat_class_4_3_year": "Boat Class 4 - 3 Year",
        "product_template_boat_class_a_1_year": "Boat Class A - 1 Year",
        "product_template_boat_class_a_3_year": "Boat Class A - 3 Year",
        "product_template_courier_fee_domestic": "Courier Fee Domestic",
        "product_template_courier_fee_international": "Courier Fee International",
        "product_template_boat_delete_letter": "Boat Delete Letter",
        "product_template_certificate_of_incumbency": "Certificate of Incumbency",
        "product_template_conversion": "Conversion",
        "product_template_corporate_disclosure_statement": "Corporate Disclosure Statement",
        "product_template_cumulative_report_of_capital_structure_illinois": "Cumulative Report of Capital Structure (Illinois)",
        "product_template_dcis_research_fee": "DCIS Research Fee",
        "product_template_ein_international": "EIN International",
        "product_template_fmcsa_boc_3_blanket_company_agent": "FMCSA BOC-3 Blanket Company Agent",
        "product_template_late_fee": "Late Fee",
        "product_template_mail_forwarding": "Mail Forwarding",
        "product_template_name_availability": "Name Availability",
        "product_template_notarized_affidavit": "Notarized Affidavit",
        "product_template_pay_tax_service": "Pay Tax Service",
        "product_template_registered_agent_service_included_with_filing": "Registered Agent Service - Included with Filing",
        "product_template_service_of_process_image": "Service of process Image",
        "product_template_state_adjustment": "State Adjustment",
        "product_template_designation": "Designation",
        "product_template_correction": "Correction",
        "product_template_termination": "Termination",
        "product_template_validation": "Validation",
        "product_template_regular_copy_history": "Regular Copy History",
        "product_template_certified_history": "Certified History",
        "product_template_restated_forward": "Restated Forward",
        "product_template_stock_certificates": "Stock Certificates",
        "product_template_state_copy_page_fee": "State Copy / Page Fee",
        "product_template_validation_state_adjustment": "Validation State Adjustment",
        "product_template_certified_copy_included_with_filing": "Certified Copy - Included with Filing",
        "product_template_llp_filing_report_per_partner_fee": "LLP filing/Report per Partner fee",
        "product_template_stock_increase": "Stock Increase",
        "product_template_mail_forwarding_complimentary": "Mail Forwarding (Complimentary)",
        "product_template_expedited_service_fee": "Expedited Service Fee",
        "product_template_initial_report_service_fee": "Initial Report Service Fee",
        "product_template_basic_bundle": "Basic Bundle",
        "product_template_plus_bundle": "Plus Bundle",
        "product_template_premier_bundle": "Premier Bundle",
        "product_template_certified_state_ucc_search": "Certified State UCC Search",
        "product_template_civil_court_search_plaintiff_defendant": "Civil Court Search - Plaintiff & Defendant",
        "product_template_civil_court_search_defendant_only": "Civil Court Search - Defendant Only",
        "product_template_family_court_10_years": "Family Court - 10 years",
        "product_template_case_retrieval": "Case Retrieval",
        "product_template_file_ucc_1": "File UCC-1",
        "product_template_file_ucc_3": "File UCC-3",
        "product_template_certified_tax_lien_search": "Certified Tax Lien Search",
        "product_template_certified_judgement_search": "Certified Judgement Search",
        "product_template_plain_state_tax_lien_search": "Plain State Tax Lien Search",
        "product_template_plain_state_judgement_search": "Plain State Judgement Search",
        "product_template_update_search": "Update Search",
        "product_template_fbn_search": "FBN Search",
        "product_template_fbn_filing": "FBN Filing",
        "product_template_certificate_of_good_standing_on_search_term": "Certificate of Good Standing - on Search Term",
        "product_template_annual_report_pull_latest_report": "Annual Report - pull Latest Report",
        "product_template_additional_owners": "Additional Owners",
        "product_template_copy_of_articles_of_formation": "Copy of Articles of Formation",
        "product_template_ucc_search_results_report": "UCC Search Results Report",
        "product_template_vendor_invoice_adjustment": "Vendor Invoice Adjustment",
        "product_template_agency_fee": "Agency Fee",
        "product_template_correspondent_fee": "Correspondent Fee",
        "product_template_counter_fee": "Counter Fee",
        "product_template_legacy_only": "Legacy Only",
        "product_template_dba_amendment": "DBA Amendment",
        "product_template_mechanics_liens": "Mechanics Liens",
        "product_template_federal_district_court_search": "Federal District Court Search",
        "product_template_status_report": "Status Report",
        "product_template_overnight_shipping": "Overnight Shipping",
        "product_template_partner_royalties": "Partner Royalties",
        "product_template_rush_service_24_hours_basic": "Rush Service -  24 hours - Basic",
        "product_template_rush_service_24_hours": "Rush Service - 24 hours",
        "product_template_rush_service_5_days": "Rush Service - 5 days",
        "product_template_faa_special_representation_service": "FAA Special Representation Service",
        "product_template_quarterly_tax_payment": "Quarterly Tax Payment",
        "product_template_337795": "337795"
    }
    failed = []
    for xml_id, product_name in products.items():
        # Search for the existing product template
        product = env["product.template"].search([("name", "=", product_name)], limit=1)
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
