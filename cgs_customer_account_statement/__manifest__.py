{
'name': 'CGS Customer Account Statement',
    'depends': [
        'base',
        'om_customer_account_statement',
        'sale_management',
        'cgs_account',
        'account',
    ],
    'data': [
        'data/mail_template_data.xml',
        'views/customer_views.xml',
        'reports/report_template.xml',
    ],
    'application': True
}