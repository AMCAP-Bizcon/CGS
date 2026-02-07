# -*- coding: utf-8 -*-
{
    "name": "CGS Proforma Invoice",
    "version": "15.0.1.0.0",
    "category": "Sale Management",
    "description": """ Add Proforma Invoice Concept for a set of quotes with the payment and invoicing options for it.""",
    "author": "Corporate Creations(Johanny)",
    "website": "www.corporatecreations.com",
    "depends": ["sale", "cgs_account", "cgs_entity"],
    "data": [
        "data/ir_sequence_data.xml",
        "security/ir.model.access.csv",
        "security/security.xml",
        "views/sale_order_views.xml",
        "views/cgs_proforma_invoice_views.xml",
        "report/proforma_invoice_report.xml",
        "views/cgs_proforma_invoice_templates.xml",
    ],
    'assets': {
        'web.assets_backend': [
            'cgs_proforma_invoice/static/src/css/custom.css',
        ]
    }
}
