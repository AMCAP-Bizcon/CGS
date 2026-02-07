# -*- coding: utf-8 -*-
{
    "name": "CGS Prepayment Management",
    "summary": """
        Manage customer prepayments and unallocated cash with automated reconciliation""",
    "description": """
        Advanced prepayment management system that enables:
        * Automated reconciliation of prepayments
        * Handling of unallocated cash entries
        * Custom reconciliation widget for prepayment entries
        * Integration with accounts receivable and sales
        * Configurable prepayment accounts through settings
    """,
    'author': 'Corporate Creations(Johanny)',
    'website': 'www.corporatecreations.com',
    "category": "Accounting/Payment",
    "version": "1.0",
    "depends": [
        "account",
        "sale",
        "cgs_account",
    ],
    "data": [
        "views/res_config_settings_views.xml",
        "views/account_move_line_views.xml",
        "views/res_partner_views.xml",
    ],
    "license": "LGPL-3",
    "installable": True,
    "application": True,
}