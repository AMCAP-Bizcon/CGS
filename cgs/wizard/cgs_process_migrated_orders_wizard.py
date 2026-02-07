import logging

from odoo.exceptions import ValidationError
from odoo import models, fields, api


_logger = logging.getLogger(__name__)

# Extension of Confirm Order Wizard, specifically for processing migrated orders
class CgsOrderProcessMigratedWizard(models.TransientModel):
    _name = 'cgs.order.process.migrated.wizard'
    _inherit = 'cgs.order.action.base'
    _description = 'Process Migrated Orders Wizard'

    is_admin = fields.Boolean(compute='_compute_is_admin', readonly=False)

    keep_order_date = fields.Boolean(default=True)

    # Force invoice status to fully invoiced to support importing historical data.
    # Inspired by https://github.com/OCA/sale-workflow/tree/18.0/sale_force_invoiced
    force_fully_invoiced = fields.Boolean(default=True)

    # Force fulfillment records to complete status to support importing historical data.
    force_fulfillment_complete = fields.Boolean(default=True)

    # Bypass integration to autograf and partner api
    bypass_external_integrations = fields.Boolean(default=True)
    batch_size = fields.Integer(default=100, required=True)

    @api.depends('keep_order_date', 'force_fully_invoiced', 'force_fulfillment_complete',
                 'bypass_external_integrations', 'batch_size')
    def _compute_is_admin(self):
        self.is_admin = False
        if self.env.user.has_group('base.group_system'):
            self.is_admin = True

    def action_process_migrated_orders(self):
        if self.is_admin is False:
            # the menu should only be available with Admin role, but take extra precaution to be sure user is Admin
            raise ValidationError("Migration processing requires Admin role")

    def batch_process(self, processState):
        # set context
        processed_count = 0
        invalid_state_skipped_count = 0
        no_lines_skipped_count = 0
        no_entity_count = 0
        exception_count = 0
        batch_size = processState['batch_size']
        if batch_size < 1:
            batch_size = 1
        bypass_external_integrations = processState['bypass_external_integrations']
        keep_order_date = processState['keep_order_date']
        force_fully_invoiced = processState['force_fully_invoiced']
        force_fulfillment_complete = processState['force_fulfillment_complete']

        batch_num = processState['batch']
        all_ids = processState['active_ids']
        start_id_num = (batch_num - 1) * batch_size + 1

        if start_id_num <= len(all_ids):
            _logger.info(
                f'{{ process migrated orders: {{'
                f'batch_num: {batch_num},'
                f'len(all_ids): {len(all_ids)},'
                f'start_id_num: {start_id_num},'
                f'batch_size: {batch_size},'
                f'bypass_external_integrations: {bypass_external_integrations},'
                f'keep_order_date: {keep_order_date},'
                f'force_fully_invoiced: {force_fully_invoiced},'
                f'force_fulfillment_complete: {force_fulfillment_complete} }} }}')

            end_id_num = batch_num * batch_size
            if end_id_num > len(all_ids):
                end_id_num = len(all_ids)  # final batch may be smaller than batch size
            batch_ids = all_ids[(start_id_num - 1):end_id_num]

            o = None  # to handle the off chance an exception occurs before o is set
            try:
                selected_orders = self.env['sale.order'].browse(
                    batch_ids
                ).with_context(bypass_external_integrations=bypass_external_integrations)

                for o in selected_orders:
                    if o.state in ("done", "cancel"):
                        invalid_state_skipped_count += 1
                        _logger.info(f'migrated order {o.name} failed due to being in state {o.state}')
                    elif len(o.order_line) < 1:
                        no_lines_skipped_count += 1
                        _logger.info(f'migrated order {o.name} failed due to having no order lines')
                    elif not o.entity_id:
                        no_entity_count += 1
                        _logger.info(f'migrated order {o.name} failed due to having no entity')
                    else:
                        original_date_order = o.date_order
                        order_attr_updates = {}

                        o.action_confirm()
                        if keep_order_date:
                            # parent method hard-codes update to now(), so reset it back to the original date
                            order_attr_updates.update({"date_order": original_date_order})
                        if force_fully_invoiced:
                            order_attr_updates.update({"invoice_status": "invoiced", "payment_status": "paid"})
                            for ol in o.order_line:
                                ol.invoice_status = "invoiced"
                        if force_fulfillment_complete:
                            # logic steps follow CgsFulfillmentStatus.action_update_statuses() with "force" flag set
                            for ol in o.order_line:
                                ol = ol.with_context(bypass_external_integrations=bypass_external_integrations)
                                ol.fulfillment_status = "complete"
                                for w in ol.fulfillment_workflow_id:
                                    w = w.with_context(bypass_external_integrations=bypass_external_integrations)
                                    w.write({"status": "complete", "status_updated_timestamp": original_date_order})
                                    w._change_entity_status()
                            order_attr_updates.update({"fulfillment_status_updated_timestamp": original_date_order})

                        o.with_context(bypass_external_integrations=bypass_external_integrations).write(order_attr_updates)
                        processed_count += 1

            except Exception as e:
                if o is not None:
                    exception_count += 1
                    _logger.info(f'migrated order {o.name} failed due to exception: {e}')
                    pass  # commit records in the batch that worked and log the ones that failed
                else:
                    raise

            _logger.info(f'processing migrated orders - finished processing batch {batch_num} with {processed_count} orders completed, {invalid_state_skipped_count} skipped due to invalid order state, {no_lines_skipped_count} skipped do to having no order lines, {exception_count} orders had an exception, {no_entity_count} orders had no entity')
            processState['batch'] += 1
        else:
            # no more records to process
            processState['done'] = True
            processState['batch'] = -1

        return processState
