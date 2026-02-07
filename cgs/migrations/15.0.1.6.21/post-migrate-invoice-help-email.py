from odoo import api, SUPERUSER_ID

def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    mapping = {
        'uag': 'branding_invoice_help_invoices',
        'corp_creations': 'branding_invoice_help_invoices',
        'ccni_partnerships': 'branding_invoice_help_partnerships',
        'sun_docs': 'branding_invoice_help_invoices',
        'wwi': 'branding_invoice_help_invoices',
    }

    companies = env['res.company'].search([])
    for company in companies:
        xml_id = mapping.get(company.business_unit)
        if xml_id:
            record = env.ref(f'cgs.{xml_id}', raise_if_not_found=False)
            if record:
                company.invoice_help_email_id = record.id
