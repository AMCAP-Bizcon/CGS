# -*- coding: utf-8 -*-

from odoo import fields, models


class SubscriptionRenewalSettings(models.Model):
    _name = "subscription.renewal.setting"
    _description = "Account and Company Subscription settings"

    name = fields.Char(string='Setting Name', translate=True, required=True)
    value = fields.Char(string='Setting Value', translate=True, required=True)
    description = fields.Char(string='Description', translate=True, required=True)
    type = fields.Char(string='Setting Type', translate=True, required=True)
    active = fields.Boolean(default=True)
    applicable_to_company = fields.Boolean(default=True)
    applicable_to_account = fields.Boolean(default=True)
    company_id = fields.Many2one('res.company', string='Company', default=False)

    notice_prior_days = fields.Integer(default=0)
    pre_payment_threshold = fields.Integer(default=0)

