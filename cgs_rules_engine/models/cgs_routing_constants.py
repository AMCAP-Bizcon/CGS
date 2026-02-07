# Defining shared constants
DOCUMENT_TYPE = 'document_type_selection'
CUSTOM_PARAMETER = 'custom_parameter_selection'

DEFAULT_OPERATOR = 'matches'

CONDITION_PARAMETERS = [
    ('case_type_selection', 'Case Type'),
    (DOCUMENT_TYPE, 'Document Type'),
    ('entity_selection', 'Entity'),
    ('jurisdiction_selection', 'Jurisdiction'),
    ('custom_parameter_selection', 'Custom Parameter'),
    ('products_parameter_selection', 'Product'),
    ('matter_number_parameter_selection', 'Matter Number'),
    ('orderer_parameter_selection', 'Ordered By'),
    ('bill_group_selection', 'Bill Group'),
    ('invoice_type_selection', 'Invoice Type')
]

DEFAULT_DELIVERY_METHOD='EMAIL ONLY WITH PDF LINK'
DEFAULT_DELIVERY_METHOD_INVOICE='EMAIL'
SOP_ROUTING_TYPE = 'sop'
GOV_DOCS_ROUTING_TYPE = 'gov'
INVOICES_ROUTING_TYPE = 'invoicing'

DELIVERY_SORT_OPTIONS = [
        ('entity', 'Entity'),
        ('jurisdiction', 'Jurisdiction'),
        ('service', 'Service'),
    ]

ROUTING_TYPES = [
    (SOP_ROUTING_TYPE, 'SOP'),
    (GOV_DOCS_ROUTING_TYPE, 'GovDocs'),
    (INVOICES_ROUTING_TYPE,'Invoicing')
]

OPERATOR_MAPPING = {
    '': 'empty',
    DOCUMENT_TYPE: 'contains',
    CUSTOM_PARAMETER: ''
}

