from odoo import api, SUPERUSER_ID
import logging


def migrate(cr, version):
    _logger = logging.getLogger(__name__)
    _logger.info("Running migration to some project type names.")
    env = api.Environment(cr, SUPERUSER_ID, {})

    project_type_formation = env.ref('cgs_project.project_type_05')
    project_type_formation.name = 'Formation'
    project_type_qualification = env.ref('cgs_project.project_type_04')
    project_type_qualification.name = 'Qualifications'

    # Set company_id of all vendors to empty
    model = env['cgs.project']
    env.add_to_compute(model._fields['display_name'], model.search([]))
    model.recompute()
