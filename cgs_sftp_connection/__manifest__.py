# -*- coding: utf-8 -*-
{
    'name': 'CGS SFTP Connection',
    'version': '15.0.1.0.0',
    'category': 'Custom',
    'description': """ SFTP server connection.""",
    'author': 'Corporate Creations(Dhaval)',
    'website': 'www.corporatecreations.com',
    # 'images': ['static/description/banner.png'],
    'depends': ['base','contacts'],
    'data': [
            'security/ir.model.access.csv',
            'views/sftp_connection_view.xml',
    ],
    'demo': [],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
