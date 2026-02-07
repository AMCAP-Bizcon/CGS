# -*- coding: utf-8 -*-

{
    'name': 'CGS Sales Report',
    'version': '15.0.1.0.0',
    'category': 'Sales',
    'description': """ This app allow to export sales orders summary.""",
    'author': 'Corporate Creations(Dhaval)',
    'website': 'www.corporatecreations.com',
    'depends': [
        'base',
        'sale',
        'cgs',
        'cgs_account',
        'cgs_entity',
        'cgs_fulfillment',
        'accounting_excel_reports',
    ],
    'data': [
            'data/commission_rates_properties.xml',
            'security/ir.model.access.csv',
            'wizard/sale_line_report_view.xml',
            'wizard/commissions_report_wizard.xml',
            'wizard/account_size_report_wizard.xml',
            'reports/report_commissions.xml',
            'reports/report_account_size.xml',
            'reports/report_account_move_ledes.xml',
    ],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
