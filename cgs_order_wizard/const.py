ORDER_TEMPLATE_BOATS = 'boats'
ORDER_TEMPLATE_FORMATION = 'formation'
ORDER_TEMPLATE_OTHER = 'other'
ORDER_TEMPLATE_QUALIFICATIONS = 'qualifications'
ORDER_TEMPLATE_RENEWALS = 'renewals'
ORDER_TEMPLATE_AUDIT = 'audit'

ORDER_TEMPLATE_DOCUMENTS = 'document_retrieval'
ORDER_TEMPLATE_DOCUMENTS_DESC = 'Document Retrieval'

ORDER_TEMPLATE_UCC = 'ucc_search/filing'
ORDER_TEMPLATE_UCC_DESC = 'UCC Search/ Filing'

ORDER_TEMPLATE_DBA = 'dba_services'
ORDER_TEMPLATE_DBA_DESC = 'DBA Services'

ORDER_TEMPLATE_AGENT_SERVICES = 'agent_services'
ORDER_TEMPLATE_AGENT_SERVICES_DESC = 'Agent Services'

CERTIFIED_STATE_UCC_SEARCH = 'Certified State UCC Search'
CERTIFIED_UCC_TAX_LINES = 'Certified UCC, Tax Liens, & Judgement Search'
PLAIN_STATE_UCC_SEARCH = 'Plain State UCC Search'
FILE_UCC_1 = 'File UCC-1'
FILE_UCC_3 = 'File UCC-3'
FBN_SEARCH = 'FBN Search'
FBN_FILING = 'FBN Filing'
UCC_COPY = "UCC Copy"
FILING_TYPE_SELECTION = [
                            ('county_tax_lien', 'County Tax Lien'),
                            ('state_tax_lien', 'State Tax Lien'),
                            ('notice_of_lien', 'Notice Of Lien'),
                            ('order', 'Order'),
                            ('civil_case', 'Civil Case'),
                            ('notice_of_reassessment', 'NOTICE OF REASSESSMENT'),
                            ('ucc_termination', 'UCC Termination'),
                            ('ucc_filing', 'UCC Filing'),
                            ('partial_satisfaction', 'Partial Satisfaction'),
                            ('judgement_lien', 'Judgment Lien'),
                            ('special_tax_lien', 'Special Tax Lien'),
                            ('federal_tax_lien', 'Federal Tax Lien'),
                            ('county_lien', 'County Lien'),
                            ('mechanics_lien', 'Mechanics Lien'),
                            ('fbn_statement', 'FBN Statement'),
                            ('FBN_file_and_publish', 'FBN File and Publish'),
                            ('FBN_file_only', 'FBN File Only'),
                            ('FBN_publish_only', 'FBN Publish Only')
                        ]

AF = 'Amendment Foreign'
RA = 'Registered Agent Service'
AR = 'Annual Report Filing Service'
COA = 'Change of Registered Agent'
IR = 'Initial Report Service'

UCC_ADD_ONS_SELECTION = [
    ('Certificate of Good Standing - on Search Term', 'Certificate of Good Standing - on Search Term'),
    ('Annual Report - pull Latest Report', 'Annual Report - pull Latest Report'),
    ('Copy of Articles of Formation', 'Copy of Articles of Formation'),
    ('Additional Owners', 'Additional Owners'),
]

ORDER_TEMPLATES = [
    (ORDER_TEMPLATE_FORMATION, ORDER_TEMPLATE_FORMATION.capitalize()),
    (ORDER_TEMPLATE_QUALIFICATIONS, ORDER_TEMPLATE_QUALIFICATIONS.capitalize()),
    (ORDER_TEMPLATE_DOCUMENTS, ORDER_TEMPLATE_DOCUMENTS_DESC),
    (ORDER_TEMPLATE_RENEWALS, ORDER_TEMPLATE_RENEWALS.capitalize()),
    (ORDER_TEMPLATE_OTHER, ORDER_TEMPLATE_OTHER.capitalize()),
    (ORDER_TEMPLATE_UCC, ORDER_TEMPLATE_UCC_DESC),
    (ORDER_TEMPLATE_DBA, ORDER_TEMPLATE_DBA_DESC),
    (ORDER_TEMPLATE_AUDIT, ORDER_TEMPLATE_AUDIT.capitalize()),
    (ORDER_TEMPLATE_AGENT_SERVICES, ORDER_TEMPLATE_AGENT_SERVICES_DESC),
]