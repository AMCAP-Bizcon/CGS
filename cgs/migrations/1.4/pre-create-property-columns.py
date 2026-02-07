

def migrate(cr, version):
    query = 'ALTER TABLE res_partner ADD COLUMN billing_responsible_party_id int4;'
    cr.execute(query)
