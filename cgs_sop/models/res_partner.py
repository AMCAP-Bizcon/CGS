import re
import datetime
import logging
from datetime import datetime
from odoo import models, fields, api

_logger = logging.getLogger(__name__)


class Partner(models.Model):
    _inherit = 'res.partner'

    free_sops = fields.Integer(default=0, string="Free SOPs'", tracking=True)
    annual_sop_counter = fields.Integer(default=0, string="Annual SOP Counter", tracking=True)
    annual_sop_counter_reset_month = fields.Selection(required=True, tracking=True, default='1', selection=[
        ('1', 'January'), ('2', 'February'), ('3', 'March'), ('4', 'April'), ('5', 'May'), ('6', 'June'), ('7', 'July'),
        ('8', 'August'), ('9', 'September'), ('10', 'October'), ('11', 'November'), ('12', 'December')
    ])

    sop_cover_sheet_required_id = fields.Many2one(
        'cgs.sop.gov.docs.setting',
        default=lambda self: self.env.ref('cgs.sop_gov_inherit', False),
        domain=lambda self: self._get_property_domain('sop_cover_sheet', True))

    implied_sop_cover_sheet_required_id = fields.Many2one(
        'cgs.sop.gov.docs.setting', recursive=True,
        compute='_compute_implied_sop_cover_sheet_required_id')

    sop_from_name_id = fields.Many2one(
        'cgs.sop.gov.docs.setting',
        default=lambda self: self.env.ref('cgs.sop_gov_inherit', False),
        domain=lambda self: self._get_property_domain('sop_from_name', True))

    implied_sop_from_name_id = fields.Many2one(
        'cgs.sop.gov.docs.setting', recursive=True,
        compute='_compute_implied_sop_from_name_id')

    sop_from_email_id = fields.Many2one(
        'cgs.sop.gov.docs.setting',
        default=lambda self: self.env.ref('cgs.sop_gov_inherit', False),
        domain=lambda self: self._get_property_domain('sop_from_email', True))

    implied_sop_from_email_id = fields.Many2one(
        'cgs.sop.gov.docs.setting', recursive=True,
        compute='_compute_implied_sop_from_email_id')

    # Ideally the recipient_ids should be One2many relation
    # Using Many2many instead of One2many here as managing UX seems easier with Many2many
    sop_cc_recipient_ids = fields.Many2many(comodel_name='res.partner', relation='cgs_account_sop_cc_recipient_rel',
                                            column1='account_id', column2='sop_cc_recipient_id',
                                            domain="[('cgs_type', '=', 'email'), ('parent_id', '=', id)]")

    sop_bcc_recipient_ids = fields.Many2many(comodel_name='res.partner', relation='cgs_account_sop_bcc_recipient_rel',
                                             column1='account_id', column2='sop_bcc_recipient_id',
                                             domain="[('cgs_type', '=', 'email'), ('parent_id', '=', id)]")

    gov_from_name_id = fields.Many2one(
        'cgs.sop.gov.docs.setting',
        default=lambda self: self.env.ref('cgs.sop_gov_inherit', False),
        domain=lambda self: self._get_property_domain('gov_from_name', True))

    implied_gov_from_name_id = fields.Many2one(
        'cgs.sop.gov.docs.setting', recursive=True,
        compute='_compute_implied_gov_from_name_id')

    gov_from_email_id = fields.Many2one(
        'cgs.sop.gov.docs.setting',
        default=lambda self: self.env.ref('cgs.sop_gov_inherit', False),
        domain=lambda self: self._get_property_domain('gov_from_email', True))

    implied_gov_from_email_id = fields.Many2one(
        'cgs.sop.gov.docs.setting', recursive=True,
        compute='_compute_implied_gov_from_email_id')

    gov_cc_recipient_ids = fields.Many2many(comodel_name='res.partner', relation='cgs_account_gov_cc_recipient_rel',
                                            column1='account_id', column2='gov_cc_recipient_id',
                                            domain="[('cgs_type', '=', 'email'), ('parent_id', '=', id)]")

    gov_bcc_recipient_ids = fields.Many2many(comodel_name='res.partner', relation='cgs_account_gov_bcc_recipient_rel',
                                             column1='account_id', column2='gov_bcc_recipient_id',
                                             domain="[('cgs_type', '=', 'email'), ('parent_id', '=', id)]")

    # the method "scheduled_sop_count_reset" below is called from a scheduled action in odoo/Galaxy
    # it performs a reset for the SOP count based on the defined reset month for accounts.
    # the scheduled action is named "Reset SOP count" and it runs once a month

    def scheduled_sop_count_reset(self):

        current_month = datetime.now().month
        # retrieve the accounts that have a reset month matching the current month with a value that is not 0
        accounts_to_reset = self.env['res.partner'].search(
            [('annual_sop_counter_reset_month', '=', current_month), ('annual_sop_counter', '!=', '0')])
        if len(accounts_to_reset) > 0:
            for account in accounts_to_reset:
                account_to_update = account.write({'annual_sop_counter': 0})
                if not account_to_update:
                    _logger.info("account sop count not updated")
                else:
                    continue
            _logger.info(str(len(accounts_to_reset)) + " accounts updated")
        elif len(accounts_to_reset) == 0:
            _logger.info("no records to update")

    @api.depends('sop_cover_sheet_required_id', 'parent_id.implied_sop_cover_sheet_required_id', 'company_id')
    def _compute_implied_sop_cover_sheet_required_id(self):
        self._property_compute(
            "implied_sop_cover_sheet_required_id",
            "sop_cover_sheet_required_id",
            "sop_cover_sheet_required_id",
        )

    @api.depends('sop_from_name_id', 'parent_id.implied_sop_from_name_id', 'company_id')
    def _compute_implied_sop_from_name_id(self):
        self._property_compute(
            "implied_sop_from_name_id",
            "sop_from_name_id",
            "sop_from_name_id",
        )

    @api.depends('sop_from_email_id', 'parent_id.implied_sop_from_email_id', 'company_id')
    def _compute_implied_sop_from_email_id(self):
        self._property_compute(
            "implied_sop_from_email_id",
            "sop_from_email_id",
            "sop_from_email_id",
        )

    @api.depends('gov_from_name_id', 'parent_id.implied_gov_from_name_id', 'company_id')
    def _compute_implied_gov_from_name_id(self):
        self._property_compute(
            "implied_gov_from_name_id",
            "gov_from_name_id",
            "gov_from_name_id",
        )

    @api.depends('gov_from_email_id', 'parent_id.implied_gov_from_email_id', 'company_id')
    def _compute_implied_gov_from_email_id(self):
        self._property_compute(
            "implied_gov_from_email_id",
            "gov_from_email_id",
            "gov_from_email_id",
        )
