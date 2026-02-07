# -*- coding: utf-8 -*-

from odoo import fields, models


class AccountAgedTrialBalance(models.TransientModel):
    _inherit = 'account.aged.trial.balance'

    date_from = fields.Date(string='As of Date')
