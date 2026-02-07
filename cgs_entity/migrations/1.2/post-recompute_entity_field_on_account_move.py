from odoo import api, SUPERUSER_ID


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})
    model = env['account.move']
    env.add_to_compute(model._fields['first_entity_name'], model.search([]))
    model.recompute()
