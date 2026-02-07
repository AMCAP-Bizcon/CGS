# -*- coding: utf-8 -*-
from odoo import fields, models


class LockDateTracking(models.Model):
	_name = 'lock.date.tracking'
	_description = 'Tracks of lock dates'
	_order = 'company_id,create_date desc'

	company_id = fields.Many2one('res.company')
	period_lock_date = fields.Date(string='Journal Entries Lock Date')
	fiscalyear_lock_date = fields.Date(string='Lock Date for All Users')
	tax_lock_date = fields.Date(string='Tax Lock Date')

