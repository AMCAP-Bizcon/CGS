from odoo import models, fields


class CgsProjectType(models.Model):
    _name = 'cgs.project.type'
    _description = 'CGS Project Type'
    _order = 'name'

    _sql_constraints = [
        ('unique_project_type', 'unique(name)', 'This project type already exists.  Please enter a different name.'),
    ]

    name = fields.Char(string='Project Type', required=True)
