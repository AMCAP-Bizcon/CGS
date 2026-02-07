from odoo import models, fields, api
import logging
from .cgs_routing_constants import SOP_ROUTING_TYPE, GOV_DOCS_ROUTING_TYPE, INVOICES_ROUTING_TYPE
from odoo.exceptions import ValidationError

_logger = logging.getLogger(__name__)

class RoutingTestRules(models.TransientModel):
    _name = 'cgs.routing.test.rules'
    _description = 'Routing Test Rules'

    account_id = fields.Many2one('res.partner', string="Account")

    jurisdiction_selection = fields.Many2one('res.country.state', domain="[('country_id.name', '=', 'United States')]", string="Jurisdiction")

    document_type_selection = fields.Many2many('cgs.document.type', string="Document Type", domain=lambda self: self._get_document_type_domain())

    case_type_selection = fields.Many2one('cgs.case.type', context={'default_view_id': 'view_cgs_case_type_dropdown_tree', 'no_create': True}, string="Case Type")

    entity_selection = fields.Many2one('cgs.entity', domain=lambda self: self._get_account_domain(), string="Entity")

    test_result_ids = fields.One2many('cgs.test.result', 'test_rule_id', string="Test Results")

    to_recipients = fields.Char(string="To Recipients", readonly=True)

    cc_recipients = fields.Char(string="CC Recipients", readonly=True)

    show_case_type = fields.Boolean(string="Show Case Type", default=lambda self: self._compute_show_case_type(), store=False)

    document_type_view = fields.Char(string="Document Type")

    show_invoice = fields.Boolean(store=False, default=lambda self: self._compute_show_invoice())

    show_document_type = fields.Boolean(store=False, default=lambda self: self._compute_show_document_type())

    custom_parameter_selection = fields.Many2one(
        'cgs.routing.custom.parameter',
        domain="[('account_id', '=', account_id)]",
        string="Custom Parameter")

    custom_parameter_value_selection = fields.Char(string="Custom Parameter Value")

    products_parameter_selection = fields.Many2one(
        'product.template',
        string="Product Value",
    )

    matter_number_parameter_selection = fields.Many2one(
        'cgs.sale.order.matter.number.match',
        string="Matter Number Values",
        domain="[('ordered_for_id', '=', account_id)]"
    )

    orderer_parameter_selection = fields.Many2one(
        'res.partner',
        string="Orderer",
        domain="[('cgs_type', '=', 'contact'), ('parent_id', '=', account_id)]",
    )

    bill_group_selection = fields.Many2one('cgs.bill.group', domain=lambda self: self._get_account_domain(), string="Bill Group")
    invoice_type_selection = fields.Many2one('cgs.invoice.type', string="Invoice Type")

    def _compute_show_invoice(self):
        """
        Returns True if the routing type from context is INVOICES_ROUTING_TYPE,
        else False.
        """
        routing_type = self.env.context.get('default_routing_type', INVOICES_ROUTING_TYPE)
        return routing_type == INVOICES_ROUTING_TYPE

    def _compute_show_document_type(self):
        """
        Returns True if routing type is INVOICES_ROUTING_TYPE, else False.
        """
        routing_type = self.env.context.get('default_routing_type', INVOICES_ROUTING_TYPE)
        return routing_type == INVOICES_ROUTING_TYPE

    def _on_document_type_selection(self):
        """Restrict document selection to only one value if routing type is 'GovDocs'."""
        routing_type = self.env.context.get('default_routing_type')
        if routing_type == GOV_DOCS_ROUTING_TYPE:
            document_type_list = self.split_value(self.document_type_view)
            if len(document_type_list) > 1:
                raise ValidationError("Only one document type can be selected when the routing type is 'GovDocs'.")

    def _compute_show_case_type(self):
        routing_type = self.env.context.get('default_routing_type', SOP_ROUTING_TYPE)
        return routing_type not in (GOV_DOCS_ROUTING_TYPE, INVOICES_ROUTING_TYPE)

    def _get_account_domain(self):
        context_id = self.env.context.get('default_account_id')
        if context_id:
            return [('account_id', '=', context_id)]
        return []

    def _get_document_type_domain(self):
        """Get the domain for the document type selection based on routing type."""
        routing_type = self.env.context.get('default_routing_type', SOP_ROUTING_TYPE)

        if routing_type == GOV_DOCS_ROUTING_TYPE:
            return [('routing_type', '=', GOV_DOCS_ROUTING_TYPE)]  # Filter by GOV_DOCS_ROUTING_TYPE
        return [('routing_type', '=', SOP_ROUTING_TYPE)]

    def split_value(self, value, delimiter="|", to_lower=False):
        """Generic method to split a string by delimiter, with optional lowercase."""
        if not value:
            return []
        result = [item.strip() for item in value.split(delimiter)]
        if to_lower:
            result = [item.lower() for item in result]
        return result

    def action_run_test_router(self):
        """
        Route the methods based on routing_type for test rules execution
        """
        self.ensure_one()
        routing_type = self.env.context.get('default_routing_type', SOP_ROUTING_TYPE)
        if routing_type == INVOICES_ROUTING_TYPE:
            return self.action_run_test_invoice()
        else:
            return self.action_run_test()

    def action_run_test(self, is_api_call=False):
        self.ensure_one()
        if not is_api_call:
            if not any([self.case_type_selection, self.entity_selection, self.jurisdiction_selection, self.document_type_view]):
                raise ValidationError("Please select at least one value before running the test.")
            self._on_document_type_selection()

        self.test_result_ids.unlink()

        account_id = self.env.context.get('default_account_id')
        routing_type = self.env.context.get('default_routing_type', SOP_ROUTING_TYPE)

        rules = self.env['cgs.routing.rules'].search(
            [('account_id', '=', account_id), ('routing_type', '=', routing_type)],
            order='sequence, id'
        )

        selected_document_type = self.document_type_view;
        if selected_document_type:
            document_type = self.split_value(self.document_type_view, to_lower=True)

            document_type_ids = set()

            for document in document_type:
                document = document.lower().strip()
                document_type_ids.update(self.check_document_type_exists(document.strip(), routing_type))
        else:
            document_type_ids = set()

        selection_values = {
            'case_type_selection': self.case_type_selection.id,
            'entity_selection': self.entity_selection.id,
            'jurisdiction_selection': self.jurisdiction_selection.id,
            'document_type_selection': set(self.document_type_selection.ids) if is_api_call else document_type_ids,
        }

        routing_default = self.env['cgs.routing.default']._ensure_default_routing_exists(account_id,routing_type)
        mailing_address = self._get_mailing_address(routing_default, account_id)

        rule_matched = False
        matched_email_info = {}

        matching_rule_data = rules.get_matching_rule(selection_values)

        if matching_rule_data:
            rule = matching_rule_data.get('rule')
            to_recipients = matching_rule_data.get('to_recipients', [])
            cc_recipients = matching_rule_data.get('cc_recipients', [])
            delivery_method = rule.delivery_method.name if rule.delivery_method else ''
            rule_mailing_address = self._get_mailing_address(rule, account_id)
            matched_email_info = {
                'to_emails': to_recipients,
                'cc_emails': cc_recipients,
                'delivery_method': delivery_method,
                'matching_rule': rule.name,
                'mailing_address':rule_mailing_address
            }

            self.to_recipients = ', '.join(to_recipients)
            self.cc_recipients = ', '.join(cc_recipients)

            rule_matched = True

            for rule in rules:
                is_match = rule == matching_rule_data.get('rule', None)
                self._create_test_result(rule, len(rule.condition_ids), is_match)

                if is_match:
                    break
            else:
                self.env['cgs.test.result'].create({
                    'test_rule_id': self.id,
                    'rule_name': 'Default Routing',
                    'no_of_conditions_executed': 0,
                    'matches': True,
                })
        else:
            for rule in rules:
                self._create_test_result(rule, len(rule.condition_ids), False)

            to_rec = routing_default.to_recipients_id.mapped('email') or []
            cc_rec = routing_default.cc_recipients_id.mapped('email') or []
            self.to_recipients = ', '.join(to_rec)
            self.cc_recipients = ', '.join(cc_rec)
            if not routing_default:
                partner = self.env['res.partner'].search([
                    ('parent_id', '=', account_id),
                    ('category_id.name', 'ilike', 'primary'),
                    ('cgs_type', '=', 'contact'),
                ], limit=1)

                to_rec = [partner.email] if partner.email else []

            self.to_recipients = ', '.join(to_rec) if to_rec else ""
            self.cc_recipients = ', '.join(cc_rec) if cc_rec else ""
            self.env['cgs.test.result'].create({
                'test_rule_id': self.id,
                'rule_name': 'Default Routing',
                'no_of_conditions_executed': 0,
                'matches': True,
            })

        if is_api_call:
            if rule_matched:
                return {
                    'success': True,
                    'matched_rule': matched_email_info.get('matching_rule'),
                    'to_emails': matched_email_info.get('to_emails', []),
                    'cc_emails': matched_email_info.get('cc_emails', []),
                    'delivery_method': matched_email_info.get('delivery_method', None),
                    'mailing_address': matched_email_info.get('mailing_address',{}),
                }
            else:
                return {
                    'success': False,
                    'message': "No matching rules found, Default routing will be applied.",
                    'matched_rule': "Default Routing Rule",
                    'to_emails': routing_default.to_recipients_id.mapped('email') or [],
                    'cc_emails': routing_default.cc_recipients_id.mapped('email') or [],
                    'delivery_method': routing_default.delivery_method.name or '',
                    'mailing_address': mailing_address,
                }

        return {
            'name': 'CGS Routing Test Rules',
            'type': 'ir.actions.act_window',
            'res_model': 'cgs.routing.test.rules',
            'view_mode': 'form',
            'view_id': self.env.ref('cgs_rules_engine.view_form_custom_model').id,
            'res_id': self.id,
            'target': 'new',
            'context': {
                'default_account_id': account_id,
                'default_routing_type': routing_type,
                'default_case_type_selection': self.case_type_selection.id,
                'default_entity_selection': self.entity_selection.id,
                'default_jurisdiction_selection': self.jurisdiction_selection.id,
                'default_document_type_selection': document_type_ids,
                'default_to_recipient':self.to_recipients,
                'default_cc_recipient': self.cc_recipients,
            },
        }

    def _get_mailing_address(self, matched_rule, account_id):
        """Helper method to fetch the mailing address."""
        if matched_rule:
            return {
                "first_name": matched_rule.firstname or '' ,
                "last_name":  matched_rule.lastname or '',
                "title": matched_rule.title or '',
                "company_name": matched_rule.company_name or '',
                "address_line1": matched_rule.address1 or '',
                "address_line2": matched_rule.address2 or '',
                "city": matched_rule.city or '',
                "state": matched_rule.state.code if matched_rule.state else '',
                "zip": matched_rule.zip or '',
                "country": matched_rule.country.name if matched_rule.country else '',
            }
        else:
            _logger.info(f"Coming in ELSE")
            partner = self.env['res.partner'].search([
                ('parent_id', '=', account_id),
                ('category_id.name', 'ilike', 'primary'),
                ('cgs_type', '=', 'contact'),
            ], limit=1)
            _logger.info(f"Partner: {partner}")

            if not partner:
                return None;

            return {
                "first_name": partner.first_name or '',
                "last_name": partner.last_name or '',
                "title": partner.function or '',
                "company_name": partner.name or '',
                "address_line1": partner.street or '',
                "address_line2": partner.street2 or '',
                "city": partner.city or '',
                "state": partner.state_id.name if partner.state_id else '',
                "zip": partner.zip or '',
                "country": partner.country_id.name if partner.country_id else '',
            }

        return None

    def _create_test_result(self, rule, no_of_conditions, is_match):
        """Helper method to create a test result record"""
        self.env['cgs.test.result'].create({
            'test_rule_id': self.id,
            'rule_name': rule.name,
            'no_of_conditions_executed': no_of_conditions,
            'matches': is_match,
        })

    def check_document_type_exists(self, test_value, routing_type):
        query = """
            SELECT v.id FROM cgs_document_type v
            JOIN cgs_document_type_cgs_routing_conditions_rel cv ON cv.cgs_document_type_id = v.id
            WHERE v.routing_type = %s AND %s ILIKE '%%' || v.name || '%%'
        """
        self.env.cr.execute(query, (routing_type, test_value.lower()))
        return [row[0] for row in self.env.cr.fetchall()]

    def action_run_test_invoice(self):

        """
        Method for test rules engine for invoicing routing_type
        """
        self.ensure_one()

        account_id = self.env.context.get('default_account_id')
        routing_type = self.env.context.get('default_routing_type', INVOICES_ROUTING_TYPE)

        if not any([
            self.entity_selection,
            self.jurisdiction_selection,
            self.custom_parameter_selection,
            self.custom_parameter_value_selection,
            self.products_parameter_selection,
            self.matter_number_parameter_selection,
            self.orderer_parameter_selection,
            self.bill_group_selection,
            self.invoice_type_selection
        ]):
            raise ValidationError("Please select at least one value before running rules engine.")

        # custom_parameter_value_selection must be selected if custom_parameter_selection is present
        if bool(self.custom_parameter_selection) ^ bool(self.custom_parameter_value_selection):
            raise ValidationError("Please select both Custom Parameter and its Value together.")

        self.test_result_ids.unlink()

        rules = self.env['cgs.routing.rules'].search([
            ('account_id', '=', account_id),
            ('routing_type', '=', routing_type),
        ], order='sequence, id')


        selected_custom_parameter_value = self.custom_parameter_value_selection
        custom_parameter_value_ids_matches = set()
        custom_parameter_value_ids_contains = set()

        if selected_custom_parameter_value:
            custom_parameter_value = self.split_value(self.custom_parameter_value_selection, to_lower=True)

            custom_parameter_id = self.custom_parameter_selection.id

            #get the values for custom_parameter_id and pass it accordingly to custom_parameter_selection_matches and custom_parameter_selection_contains
            for custom_value in custom_parameter_value:
                matched_ids_contains = self.env['cgs.routing.custom.parameter.values'].check_custom_parameter_value_contains(custom_value, custom_parameter_id)
                custom_parameter_value_ids_contains.update(matched_ids_contains)

                matched_ids_matches = self.env['cgs.routing.custom.parameter.values'].check_custom_parameter_value_matches(custom_value, custom_parameter_id)
                custom_parameter_value_ids_matches.update(matched_ids_matches)


        selection_values = {
            'entity_selection': self.entity_selection.id,
            'jurisdiction_selection': self.jurisdiction_selection.id,
            'custom_parameter_selection': self.custom_parameter_selection.id,
            'custom_parameter_selection_matches': custom_parameter_value_ids_matches,
            'custom_parameter_selection_contains': custom_parameter_value_ids_contains,
            'products_parameter_selection': self.products_parameter_selection.id,
            'matter_number_parameter_selection': self.matter_number_parameter_selection.id,
            'orderer_parameter_selection': self.orderer_parameter_selection.id,
            'bill_group_selection': self.bill_group_selection.id,
            'invoice_type_selection': self.invoice_type_selection.id
        }

        _logger.info("Selection values: %s", selection_values)

        routing_default = self.env['cgs.routing.default']._ensure_default_routing_exists(account_id,routing_type)
        matching_rule_data = rules.get_matching_rule(selection_values)

        if matching_rule_data:
            rule = matching_rule_data['rule']

            self.to_recipients = ', '.join(matching_rule_data.get('to_recipients', []))
            self.cc_recipients = ', '.join(matching_rule_data.get('cc_recipients', []))

            matched_email_info = {
                'to_emails': matching_rule_data.get('to_recipients', []),
                'cc_emails': matching_rule_data.get('cc_recipients', []),
                'delivery_method': rule.delivery_method.name if rule.delivery_method else '',
                'matching_rule': rule.name,
                'mailing_address': self._get_mailing_address(rule, account_id),
                'invoice_template': matching_rule_data.get('invoice_template', []),
            }

            _logger.info(f"Routing type: {routing_type} | Matched email info: {matched_email_info}")

            for rule_obj in rules:
                is_match = rule_obj == rule
                self._create_test_result(rule_obj, len(rule_obj.condition_ids), is_match)
                if is_match:
                    _logger.info("Match found for rule: %s", rule_obj.name)
                    break
        else:

            for rule_obj in rules:
                self._create_test_result(rule_obj, len(rule_obj.condition_ids), False)

            to_rec = routing_default.to_recipients_id.mapped('email') or []
            cc_rec = routing_default.cc_recipients_id.mapped('email') or []

            self.to_recipients = ', '.join(to_rec)
            self.cc_recipients = ', '.join(cc_rec)

            self.env['cgs.test.result'].create({
                'test_rule_id': self.id,
                'rule_name': 'Default Routing',
                'no_of_conditions_executed': 0,
                'matches': True,
            })

            _logger.info("No matching rule found. Default Routing will be applied")

        return {
            'name': 'CGS Routing Extended Test Rules',
            'type': 'ir.actions.act_window',
            'res_model': 'cgs.routing.test.rules',
            'view_mode': 'form',
            'res_id': self.id,
            'target': 'new',
            'context': self.env.context,
        }

class TestResult(models.TransientModel):
    _name = 'cgs.test.result'
    _description = 'Test Result'

    account_id = fields.Many2one('res.partner', string="Account")
    rule_name = fields.Char(string="Rule Name", required=True)
    no_of_conditions_executed = fields.Integer(string="No. of Conditions", required=True)
    matches = fields.Boolean(string="Match")
    matches_text = fields.Char(string="Matches", compute="_compute_matches_text", store=False)
    test_rule_id = fields.Many2one(
        'cgs.routing.test.rules', string="Test Rule"
    )

    @api.depends('matches')
    def _compute_matches_text(self):
        for record in self:
            record.matches_text = "True" if record.matches else "False"