{
    'name': 'CGS_Governance_Collector',
    'depends': [
        'base',
        'cgs_entity'
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/cgs_governance_collector_views.xml',
        'views/cgs_governance_collector_menus.xml',
    ],
    'application': True,
}
