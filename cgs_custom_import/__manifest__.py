# -*- coding: utf-8 -*-
{
    'name': "CGS Custom Import",

    'summary': """
        Adjust the Batch Limit based on the number of records. Reducing the batch size for even medium-sized files
        could be useful for importing complex models.""",

    'description': """
        Long description of module's purpose
    """,

    'author': "My Company",
    'website': "http://www.yourcompany.com",

    # Categories can be used to filter modules in modules listing
    # Check https://github.com/odoo/odoo/blob/14.0/odoo/addons/base/data/ir_module_category_data.xml
    # for the full list
    'category': 'Uncategorized',
    'version': '0.1',

    # any module necessary for this one to work correctly
    'depends': ['base_import', 'sale'],

    # always loaded
    'data': [
        # 'views/templates.xml',
    ],
    'assets': {
        'web.assets_backend': [
            'cgs_custom_import/static/src/js/custom_import.js',
            'cgs_custom_import/static/src/scss/style.scss',
        ],
        'web.assets_qweb': ["cgs_custom_import/static/src/xml/import.xml"],
    },
}
