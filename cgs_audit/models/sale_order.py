import logging
import time
from odoo import fields, models,api
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import QUOTE_NEEDS_PAYMENT_MSG, THIRTEEN_MINUTES
from odoo.addons.cgs_audit.const import AUDIT_STATUS_SIGNIFICANCE, AUDIT_WORKFLOW_STATUS_SELECTION
import uuid

_logger = logging.getLogger(__name__)


class SaleOrder(models.Model):
    _inherit = 'sale.order'

    active = fields.Boolean(default=True)
    audit_config_id = fields.Many2one('cgs.audit.order.config')

    external_audit_status = fields.Char(compute='_compute_external_audit_status', store=True,
                                        string='Order Fulfillment Status')
    post_audit_done = fields.Boolean(default=False)

    # We had to create a separate order-lines section in the order detail page for audit orders to hide the normal add a line button
    # When we use the existing order_line field it is affecting the normal order lines as well.
    # This field will not create any duplicate column. It is just a relational mapping to the order line table.
    audit_order_line = fields.One2many('sale.order.line', 'order_id', string='Order Lines',
                                 states={'cancel': [('readonly', True)], 'done': [('readonly', True)]}, copy=False,
                                 auto_join=True)

    audit_fulfillment_lines = fields.One2many('cgs.fulfillment.audit', 'order_id', copy=False, auto_join=True)

    @api.model
    def _job_prepare_context_before_enqueue_keys(self):
        res = super()._job_prepare_context_before_enqueue_keys()
        # Allow the default proforma id to be passed to the invoice creation.
        return res + ('use_background_job', 'name', 'link_id', 'record_model_id')

    def action_fulfillment(self):
        if self.audit_config_id:
            return {
                'name': 'Fulfillment',
                'view_mode': 'tree,form',
                'type': 'ir.actions.act_window',
                'res_model': 'cgs.fulfillment.audit',
                'domain': [('order_id', '=', self.id)],
                'context': self._context
            }
        return super(SaleOrder, self).action_fulfillment()

    @api.depends('external_audit_status')
    def _compute_external_status(self):
        for order in self:
            # For audit orders use audit fulfillment status instead of fulfillment_workflow.status
            if order.audit_config_id and order.external_audit_status:
                order.external_status = order.external_audit_status
            else:
                super(SaleOrder, order)._compute_external_status()

    @api.depends('state', 'audit_fulfillment_lines.audit_workflow_status')
    def _compute_external_audit_status(self):
        # Map internal audit workflow status to external audit status
        status_dict = dict(AUDIT_WORKFLOW_STATUS_SELECTION)
        for order in self:
            external_audit_status = ''
            if order.state == 'sale':
                most_significant_status = 100
                for line in order.audit_fulfillment_lines:
                    audit_workflow_status = status_dict.get(line.audit_workflow_status, line.audit_workflow_status)
                    significance = AUDIT_STATUS_SIGNIFICANCE.get(audit_workflow_status, 100)
                    if significance < most_significant_status:
                        most_significant_status = significance
                        external_audit_status = audit_workflow_status
                    if significance == 1:  # Found most significant status, so exit
                        break
            if order.external_audit_status != external_audit_status:
                order.external_audit_status = external_audit_status

    # completely overriding the function in cgs_fulfillment module
    def _create_fulfillment_tasks(self, is_background_job=False, time_limit=THIRTEEN_MINUTES):
        if not is_background_job and self.audit_config_id:
            ctx = {
                "use_background_job": True,
                "name": 'Create Audit Quote',
                "link_id": f'{uuid.uuid4()}_{self.id}',
                "record_model_id": self
            }
            # Create order lines
            self.with_context(ctx).with_delay()._create_fulfillment_tasks(is_background_job=True)
            _logger.info(f"Quote {self.name} converted to order. Triggering background process for"
                         f" fulfillment creation")
            self.user_id.send_user_notification(
                f"Audit fulfillment being created",
                f"You will be notified when done. Order: {self.name}")
            return
        start = time.time()
        for line in self.order_line:
            if line.display_type == 'line_section':
                continue
            fulfillment_model = line.product_template_id.fulfillment_model
            if not line.fulfillment_workflow_id and fulfillment_model not in ['none', 'cgs.fulfillment.audit']:
                line._create_fulfillment()
            if not line.audit_fulfillment_id and fulfillment_model == 'cgs.fulfillment.audit':
                line._create_fulfillment()

            if time_limit and (time.time() - start) > time_limit:
                _logger.info(f"Order {self.name} - Fulfillment creation in progress. Time limit reached."
                             f" Initiating next batch")
                # Enqueue a new job for remaining orders
                self.with_delay()._create_fulfillment_tasks(is_background_job=True)
                return

        _logger.info(f"Order {self.name} - Fulfillment creation complete.")
        if is_background_job:
            self.user_id.send_user_notification(
                f"Audit fulfillment generated",
                f"Created fulfillment for order: {self.name}")

    def action_open_add_audit_line_wizard(self):
        if self.project_id.project_locked:
            raise ValidationError("This project is locked.")
        values = {
            'ordered_by_account_id': self.ro_ordered_by_id.id,
            'ordered_by_contact_id': self.partner_id.id,
            'ordered_for_id': self.ordered_for_id.id,
            'delivery_contact_ids': self.partner_shipping_ids.ids,
            'delivery_contact_cc_ids': self.partner_shipping_cc_ids.ids,
            'invoice_contact_ids': self.partner_invoice_ids.ids,
        }
        wizard_id = self.env['cgs.order.wizard'].create(values)
        context = {'default_wizard_id': wizard_id.id,
                   'wizard_states': [('account', 'Account'),
                                     ('type_entity', 'Type/Entity'),
                                     ('entity_units', 'Entity/Units'),
                                     ('configuration', 'Configuration'),
                                     ('services', 'Services')],
                   'is_audit_order_wizard': True,
                   'order_id': self.id,
                   'enable_manual_selection': wizard_id._check_audit_manual_enabled_status()
                   }
        return {
            'view_mode': 'form',
            'view_id': self.env.ref('cgs_audit.view_cgs_order_wizard_audit_selection').id,
            'res_model': 'cgs.order.wizard.audit.selection',
            'type': 'ir.actions.act_window',
            'target': 'new',
            'context': context,
            'name': 'Add Service'
        }

    def action_set_to_order(self):
        if not self.audit_config_id:
            return super(SaleOrder, self).action_set_to_order()

        # Audit orders are handled in a background job.
        if self.amount_total == 0 or self.check_payment():
            self.action_confirm()
            # Notify the user that fulfillment creation will be a BG process.
            view_id = self.env.ref('cgs_audit.view_cgs_audit_quote_confirmation').id
            return {
                'name': 'Audit',
                'type': 'ir.actions.act_window',
                'view_mode': 'form',
                'res_model': 'cgs.audit.quote.confirmation',
                'target': 'new',
                'view_id': view_id,
                'context': {
                    'default_description': "Your request will be processed in the background, and you will "
                                           "receive a notification once the background job is complete"
                }
            }
        else:
            raise ValidationError(QUOTE_NEEDS_PAYMENT_MSG)
