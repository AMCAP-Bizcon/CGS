TARGET_MODELS = [
    ('sale.order', 'Order Template'),
    ('cgs.entity', 'Entity Template'),
    ('sale.order.line', 'Order Line Template')
]

INPUT_TYPES = [
    ('text', 'Text'),
    ('dropdown', 'Dropdown'),
    ('checkbox', 'Checkbox')
]

EXPORT = [
    ('mas_report', 'Mas Report')
]

FIELDS_TYPE_XLSX_MAPPING = {
    'Textbox': 'text',
    'Dropdown': 'dropdown',
    'Checkbox': 'checkbox'
}

TARGET_MODELS_XLSX_MAPPING = {
    'Entity Template': 'cgs.entity',
    'Order Template': 'sale.order',
    'Order Line Template': 'sale.order.line'
}

MAS_REPORT_HEADER = [
    'Account Manager',
    'Account Name',
    'Entity Name',
    'Order Number',
    'Jurisdiction',
    'Formation Jurisdiction',
    'Filing Type',
    'Product Name',
    'State Identification #',
    'Date Domestically Formed',
    'Date of Foreign Qualification',
    'GEMS Effective Date',
    'Unit Notes',
    'Date Filed',
    'Completed Date',
]

MONTHLY_TRANSACTIONAL_REPORT_HEADER = [
    'Account Manager', # 0
    'Account Name', # 1
    'Invoicing Notes', # 2
    'Order Number', # 3
    'Entity Name', # 4
    'Jurisdiction', # 5
    'Product Name', # 6
    'Filing Type', # 7
    'Order Start Date', # 8
    'Date Closed', # 9
    'Customer Authorized By', # 10
    'Quantity', # 11
    'Unit Price', # 12
    'State Fee', # 13
    'Local Office Fee', # 14
    'Department of State Fee', # 15
    'Embassy/Consulate Fee', # 16
    'Local Office Shipping Fee', # 17
    'Shipping ($)', # 18
    'Total Order Amount', # 19
    'CGS Invoice #', # 20
    'CGS Invoice Date' # 21
]
