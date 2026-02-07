# -*- coding: utf-8 -*-
{
    'name': 'CGS log lock date changes',
    'version': '15.0.1.0.0',
    'category': 'Custom',
    'description': """ Log lock date changes.""",
    'author': 'Corporate Creations(Johanny)',
    'website': 'www.corporatecreations.com',
    'depends': [
        'account', 'om_fiscal_year'
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/lock_date_tracking_views.xml',
        'views/res_company_views.xml',
    ],
}
