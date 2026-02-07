from odoo import api, fields, models


class CgsEnrollmentService(models.Model):
    _name = "cgs.enrollment.service"
    _description = "Enrollment Service"

    name = fields.Char(string='Name')
