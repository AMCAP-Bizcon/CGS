# -*- coding: utf-8 -*-
{
    'name': 'CGS Automate OFAC Report',
    'version': '15.0.1.0.0',
    'category': 'Custom',
    'description': """ Generate csv file and upload into sftp server.""",
    'author': 'Corporate Creations(Dhaval)',
    'website': 'www.corporatecreations.com',
    # 'images': ['static/description/banner.png'],
    'depends': ['base','contacts', 'cgs_sftp_connection'],
    'data': [
            'data/service_cron.xml',
    ],
    'demo': [],
    'installable': True,
    'application': True,
    'license': 'LGPL-3',
}
