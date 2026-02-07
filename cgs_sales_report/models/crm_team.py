# -*- coding: utf-8 -*-
import time
from odoo import api, models, fields, _
from odoo.exceptions import UserError
from odoo.tools import float_is_zero, groupby
from dateutil.relativedelta import relativedelta


class CrmTeam(models.Model):
    _inherit = 'crm.team'

    property_salesman_commission_rate = fields.Float(company_dependent=True)
    property_team_lead_commission_rate = fields.Float(company_dependent=True)
