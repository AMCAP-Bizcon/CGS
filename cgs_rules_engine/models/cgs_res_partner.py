import logging

from odoo import models, fields, api
from odoo.exceptions import ValidationError
from .cgs_routing_constants import SOP_ROUTING_TYPE, GOV_DOCS_ROUTING_TYPE, INVOICES_ROUTING_TYPE

_logger = logging.getLogger(__name__)

class ResPartner(models.Model):
    _inherit = 'res.partner'

    # Transient field, not stored in the database
    # Defined as a Char field to ensure left alignment of the "Entities" count column in the UI
    entity_count_str = fields.Char(
        string="Entities",
        compute="_compute_entity_count_str",
        store=False,
    )

    # Defined as a Char field to ensure left alignment of the "Rules Active" column in the UI
    account_rules_count = fields.Integer(
        string="Rules Active",
        compute="_compute_rules_count"
    )

    account_conditions_count = fields.Integer(
        string="Conditions count",
        compute="_compute_conditions_count"
    )

    account_contacts_count = fields.Integer(
        string="Contacts count",
        compute="_compute_contacts_count"
    )
    
    account_custom_parameter_count = fields.Integer(
        string="Custom parameter count",
        compute="_compute_custom_parameter_count"
    )

    account_audit_logs_count = fields.Integer(
        string="Audit logs count",
        compute="_compute_audit_logs_count"
    )

    show_custom_param = fields.Boolean(store=False, default=lambda self: self._compute_show_custom_parameter())

    def _compute_show_custom_parameter(self):
        routing_type = self.env.context.get('default_routing_type', INVOICES_ROUTING_TYPE)
        return routing_type == INVOICES_ROUTING_TYPE

    @api.model
    def fields_view_get(self, view_id=None, view_type='form', toolbar=False, submenu=False):
        """
        Overriding fields_view_get to hide "action" and "print" button in the form view
        """
        res = super(ResPartner, self).fields_view_get(view_id=view_id, view_type=view_type, toolbar=toolbar, submenu=submenu)

        routing_type = self.env.context.get('default_routing_type')
        if view_type == 'form' and routing_type in [SOP_ROUTING_TYPE, GOV_DOCS_ROUTING_TYPE, INVOICES_ROUTING_TYPE]:
            if 'toolbar' in res:
                res['toolbar'] = {}

        return res

    def _compute_entity_count_str(self):
        for partner in self:
            # get entity count using existing field
            partner.entity_count_str = partner.entity_count


    def _compute_rules_count(self):
        routing_type = self.env.context.get('default_routing_type', SOP_ROUTING_TYPE)

        for partner in self:
            # Dynamically calculate rules count using related rules
            partner.account_rules_count = self.env['cgs.routing.rules'].search_count([
                ('account_id', '=', partner.id),
                ('routing_type', '=', routing_type)
            ])


    def _compute_conditions_count(self):
        routing_type = self.env.context.get('default_routing_type', SOP_ROUTING_TYPE)
    
        for partner in self:
            # Dynamically calculate rules count using related rules
            partner.account_conditions_count = self.env['cgs.routing.conditions'].search_count([
                ('account_id', '=', partner.id),
                ('routing_type', '=', routing_type)
            ])

    def _compute_contacts_count(self):
        for partner in self:
            partner.account_contacts_count = self.env['cgs.routing.rule.union'].search_count([
                ('account_id', '=', partner.id)
            ])

    def _compute_custom_parameter_count(self):
        for partner in self:
            partner.account_custom_parameter_count = self.env['cgs.routing.custom.parameter'].search_count([
                ('account_id', '=', partner.id)
            ])

    def _compute_audit_logs_count(self):
        routing_type = self.env.context.get('default_routing_type', INVOICES_ROUTING_TYPE)
        for partner in self:

            domain = [
            ('account_id', '=', partner.id),
            '|',  # OR operator
                ('routing_type', '=', False),
                ('routing_type', '=', routing_type)
            ]

            partner.account_audit_logs_count = self.env['cgs.routing.audit.logs'].search_count(domain)

    default_routing_type = fields.Char(
        default=lambda self: self.env.context.get('default_routing_type'),
        store=False,
        readonly=True,
    )
    

    def action_cgs_conditions(self):
        """
        Open the Conditions view for the current partner with predefined context and filters.
        """
        return {
            'name': 'Conditions',
            'type': 'ir.actions.act_window',
            'view_mode': 'list,form',
            'res_model': 'cgs.routing.conditions',
            'domain': [
                ('account_id', '=', self.id),
                ('routing_type', '=', self.default_routing_type)
            ],
            'context': {
                'default_account_id': self.id,
                'search_default_ra_active': 1,
                'default_routing_type':self.default_routing_type
            },
        }

    def action_cgs_test_rules(self):
        """
        Redirect to the CGS Routing Test Rules view with default context.
        """
        return {
            'name': 'CGS Routing Test Rules',
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'cgs.routing.test.rules',
            'domain': [('account_id', '=', self.id)],
            'context': {
                'default_account_id': self.id,
                'default_routing_type': self.default_routing_type
            },
            'target': 'new',
        }

    def action_cgs_rules(self):
        """
        Open the Rules view for the current partner with predefined context and filters.
        """
        return {
            'name': 'Rules',
            'type': 'ir.actions.act_window',
            'view_mode': 'list,form',
            'res_model': 'cgs.routing.rules',
            'domain': [
                ('account_id', '=', self.id),
                ('routing_type', '=', self.default_routing_type)
            ],
            'context': {
                'default_account_id': self.id,
                'search_default_ra_active': 1,
                'default_routing_type':self.default_routing_type
            },
        }

    def action_manage_case_type(self):
        """
        Open the Manage Case Types view.
        """
        return {
            'name': 'Manage Case Types',
            'type': 'ir.actions.act_window',
            'view_id': self.env.ref('cgs_rules_engine.view_cgs_case_type_tree').id,
            'view_mode': 'tree',
            'res_model': 'cgs.case.type',
            'context': {
                'default_account_id': self.id
            }
        }

    def action_cgs_default_routing(self):
        """
        Navigate to the Default Routing page.

        This method sets the context to include the default account ID and filters the routing defaults
        based on the account ID. If a record exists for the account, it opens the existing record;
        otherwise, it prepares a new one.
        """
        self.ensure_one()  # Ensure that the action is executed for one record
        existing_record = self.env['cgs.routing.default'].search([('account_id', '=', self.id), ('routing_type', '=', self.default_routing_type)], limit=1)

        action = {
            'name': 'Default Routing',
            'type': 'ir.actions.act_window',
            'view_mode': 'form',
            'res_model': 'cgs.routing.default',
            'target': 'current',
            'context': {
                'default_account_id': self.id,
                'default_routing_type': self.default_routing_type,
            },
        }
        if existing_record:
            action['res_id'] = existing_record.id  # Open the existing record directly
        return action

    def action_view_audit_logs(self):
        """
        Opens the tree,form for account audit logs.
        This now considers account-specific logs information of all related models.
        """
        return {
            'name': 'Account Audit Logs',
            'type': 'ir.actions.act_window',
            'view_mode': 'tree,form',
            'res_model': 'cgs.routing.audit.logs',
            'domain': [
                ('account_id', '=', self.id),
                '|',
                ('routing_type', '=', self.env.context.get('default_routing_type')) ,
                ('routing_type', '=', False)
            ],
        }

    def action_cgs_contacts(self):
        """
        Open the Contacts view for the current account.
        """
        return {
            'name': 'Contacts',
            'type': 'ir.actions.act_window',
            'view_mode': 'tree',
            'res_model': 'cgs.routing.rule.union',
            'domain': [('account_id', '=', self.id)],
            'context': {
                'default_account_id': self.id,
                'default_routing_type': self.default_routing_type
            },
        }

    def action_custom_parameter(self):
        """
        Open the custom parameter view for the current partner with predefined context and filters.
        """
        return {
            'name': 'Custom parameters',
            'type': 'ir.actions.act_window',
            'view_mode': 'tree,form',
            'res_model': 'cgs.routing.custom.parameter',
            'domain': [
                ('account_id', '=', self.id)
            ],
            'context': {
                'default_account_id': self.id
            },
        }



