NEW_COLUMNS = [
    ("yearly_renewal_month", "VARCHAR"),
    ("sub_renewal_timing_id", "int4"),
    ("ar_filing_timing_id", "int4"),
    ("ar_pre_payment_required_id", "int4"),
    ("em_platform_id", "int4"),
    ("transactional_billing_method_id", "int4"),
    ("renewal_billing_method_id", "int4"),
    ("renewal_proforma_required_id", "int4"),
]


def migrate(cr, version):
    columns = []
    for column_name, column_type in NEW_COLUMNS:
        columns.append(f'ADD COLUMN "{column_name}" {column_type}')
    query = 'ALTER TABLE "res_partner" ' + ",\n".join(columns) + ";"
    cr.execute(query)
