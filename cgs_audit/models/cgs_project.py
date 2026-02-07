import logging
import time

from odoo import models, fields, api, Command, registry
from odoo.addons.cgs.const import THIRTEEN_MINUTES
from odoo.addons.cgs_audit.const import AUDIT_STATUS_SIGNIFICANCE, VALID_AUDIT_STATUSES
from odoo.addons.cgs_partner_integration.const import (WAITING_FOR_STATE, COMPLETE, RESEARCH, IN_PROGRESS,
                                                       CANCELLED, ACTION_REQUIRED, READY, READY_FOR_DELIVERY,
                                                       WAITING_FOR_CLIENT)
import uuid

_logger = logging.getLogger(__name__)


class CgsProject(models.Model):
    _inherit = 'cgs.project'

    total_audit_line_item_count = fields.Integer(compute='_compute_total_audit_line_item_count')
    audit_workflow_status_in_progress_count = fields.Integer(compute='_compute_audit_workflow_status_counts', store=False)
    audit_workflow_status_research_count = fields.Integer(compute='_compute_audit_workflow_status_counts', store=False)
    audit_workflow_status_ready_count = fields.Integer(compute='_compute_audit_workflow_status_counts', store=False)
    audit_workflow_status_complete_count = fields.Integer(compute='_compute_audit_workflow_status_counts', store=False)
    audit_workflow_status_cancelled_count = fields.Integer(compute='_compute_audit_workflow_status_counts', store=False)
    audit_fulfillment_to_review_count = fields.Integer(compute='_compute_audit_fulfillment_to_review_count')
    fulfillment_status_in_progress_count = fields.Integer(compute='_compute_fulfillment_status_counts', store=False)
    fulfillment_status_action_required_count = fields.Integer(compute='_compute_fulfillment_status_counts', store=False)
    fulfillment_status_ready_count = fields.Integer(compute='_compute_fulfillment_status_counts', store=False)
    fulfillment_status_cancelled_count = fields.Integer(compute='_compute_fulfillment_status_counts', store=False)
    fulfillment_status_complete_count = fields.Integer(compute='_compute_fulfillment_status_counts', store=False)
    fulfillment_status_total_count = fields.Integer(compute='_compute_fulfillment_status_counts', store=False)
    notes = fields.Text(string='notes')
    project_locked = fields.Boolean(compute='_compute_project_locked')

    is_audit_enabled = fields.Boolean(
        string="Is Audit Enabled",
        compute='_compute_is_audit_enabled',
        store=False
    )

    def _compute_audit_workflow_status_counts(self):
        for project in self:
            grouped_data = self.env['cgs.fulfillment.audit'].read_group(
                domain=[('order_id.project_id', '=', project.id)],
                fields=['audit_workflow_status'],
                groupby=['audit_workflow_status'],
                lazy=False
            )
            status_counts = {entry['audit_workflow_status']: entry['__count'] for entry in grouped_data}
            project.audit_workflow_status_ready_count = status_counts.get('10_ready', 0)
            project.audit_workflow_status_in_progress_count = status_counts.get('20_in_progress', 0)
            project.audit_workflow_status_research_count = status_counts.get('30_research', 0)
            project.audit_workflow_status_complete_count = status_counts.get('40_complete', 0)
            project.audit_workflow_status_cancelled_count = status_counts.get('50_cancelled', 0)

    def _compute_audit_fulfillment_to_review_count(self):
        for project in self:
            project.audit_fulfillment_to_review_count = self.env['cgs.fulfillment.audit'].search_count([
                ('order_id.project_id', '=', project.id),
                ('audit_workflow_status', '=', '40_complete'),
                ('account_manager_reviewed', '=', False),
            ])

    def _compute_fulfillment_status_counts(self):
        for project in self:
            grouped_data = self.env['cgs.fulfillment.workflow'].read_group(
                domain=[('order_id.project_id', '=', project.id)],
                fields=['status'],
                groupby=['status'],
                lazy=False
            )
            status_counts = {entry['status']: entry['__count'] for entry in grouped_data}

            project.fulfillment_status_in_progress_count = status_counts.get(WAITING_FOR_CLIENT, 0) + status_counts.get(WAITING_FOR_STATE, 0) + status_counts.get(READY_FOR_DELIVERY, 0)
            project.fulfillment_status_action_required_count = status_counts.get(ACTION_REQUIRED, 0)
            project.fulfillment_status_ready_count = status_counts.get(READY, 0)
            project.fulfillment_status_cancelled_count = status_counts.get(CANCELLED, 0)
            project.fulfillment_status_complete_count = status_counts.get(COMPLETE, 0)
            project.fulfillment_status_total_count = sum(entry['__count'] for entry in grouped_data)

    def _compute_is_audit_enabled(self):
        config = self.env['ir.config_parameter'].sudo()
        is_audit_enabled = config.get_param('cgs.allow_audit_order_template') == 'True'
        for record in self:
            record.is_audit_enabled = is_audit_enabled

    @api.depends('order_ids', 'order_ids.external_status', 'order_ids.external_audit_status', 'type_id')
    def _compute_project_status(self):
        for project in self:
            if project.type_id and project.type_id.name.upper() == 'AUDIT':
                project._compute_project_status_audit()
            else:
                super(CgsProject, project)._compute_project_status()

    def _compute_project_status_audit(self):
        for record in self:
            status = ''
            most_significant_status = 100
            for order in record.order_ids:
                external_audit_status = order.external_audit_status
                significance = AUDIT_STATUS_SIGNIFICANCE.get(external_audit_status, 100)
                if significance < most_significant_status:
                    most_significant_status = significance
                    status = external_audit_status
                if significance == 1:  # Found most significant status, so exit
                    break
            if record.status != status:
                record.status = status

    @api.depends('order_ids', 'order_ids.audit_fulfillment_lines')
    def _compute_total_audit_line_item_count(self):
        for project in self:
            project.total_audit_line_item_count = len(project.order_ids.audit_fulfillment_lines)

    def action_project_audit_fulfillment(self):
        self.ensure_one()
        status = self.env.context.get('audit_workflow_status')
        filter_am_reviewed = self.env.context.get('filter_am_reviewed')
        domain = [('order_id', 'in', self.order_ids.ids)]
        action_context = dict(self._context)
        if status:
            domain.append(('audit_workflow_status', '=', status))
        else:
            action_context['search_default_group_by_audit_workflow_status'] = 1
        if filter_am_reviewed:
            domain.append(('account_manager_reviewed', '=', False))
        return {
            'name': 'Audit Workflow',
            'view_mode': 'tree,form',
            'type': 'ir.actions.act_window',
            'res_model': 'cgs.fulfillment.audit',
            'domain': domain,
            'context': action_context
        }

    def action_project_fulfillment_workflow(self):
        self.ensure_one()
        status = self.env.context.get('status')
        domain = [('order_id', 'in', self.order_ids.ids)]
        action_context = dict(self._context)
        if status == IN_PROGRESS:
            domain.append(('status', 'in', [WAITING_FOR_CLIENT, WAITING_FOR_STATE, READY_FOR_DELIVERY]))
        elif status:
            domain.append(('status', '=', status))
        return {
            'name': 'Fulfillment',
            'view_mode': 'tree,form',
            'type': 'ir.actions.act_window',
            'res_model': 'cgs.fulfillment.workflow',
            'domain': domain,
            'context': action_context
        }

    def action_generate_quote(self):
        return {
            'name': 'Create Project for Post Audit Quotes',
            'type': 'ir.actions.act_window',
            'res_model': 'cgs.audit.project.creation.wizard',
            'view_mode': 'form',
            'target': 'new',
            'view_id': self.env.ref('cgs_audit.view_cgs_audit_project_creation_wizard').id,
            'context': {'default_parent_id': self.id, 'default_account_id': self.account_id.id},
        }

    def create_post_audit_orders(self):
        for project in self:
            orders = project.order_ids if project.parent_id is None else project.parent_id.order_ids
            for order in orders.filtered(lambda item: not item.post_audit_done):
                ctx = {
                    "use_background_job": True,
                    "name": 'Create Post Audit Quote',
                    "link_id": f'{uuid.uuid4()}_{self.id}',
                    "record_model_id": order
                }
                self.with_context(ctx).with_delay().create_quote(order=order)

    def create_quote(self, order, time_limit=THIRTEEN_MINUTES):
        start = time.time()
        for fulfillment in order.audit_fulfillment_lines.filtered(self.is_valid_fulfillment_for_quote_creation):
            with self.pool.cursor() as cr:
                fulfillment.flush()
                new_env_fulfillment = fulfillment.with_env(self.env(cr=cr))
                try:
                    if not new_env_fulfillment.entity_id:
                        new_env_fulfillment.find_or_create_unit()
                    if new_env_fulfillment.entity_id:
                        new_env_fulfillment.create_post_audit_quote(project_id=self)
                    cr.commit()
                except Exception as e:
                    cr.rollback()
                    _logger.info(f'exception creating post audit quote for line {new_env_fulfillment.item_number} - {e}')
            if time_limit and (time.time() - start) > time_limit:
                self.with_delay().create_quote(order=order, time_limit=time_limit)
                return
        self.env.user.send_user_notification(
            f"Post Audit completed",
            f"post audit quote created for Order : {order.name}")
        order.post_audit_done = True

    def is_valid_fulfillment_for_quote_creation(self, item):
        return (
                not item.post_audit_lines_created and
                item.audit_status in VALID_AUDIT_STATUSES and
                (len(item.service_line_ids) + len(item.recommended_service_line_ids)) > 0
        )

    def _compute_project_locked(self):
        for record in self:
            record.project_locked = (record.type_name == 'Audit'
                                     and record.status == 'Complete'
                                     and record.audit_fulfillment_to_review_count == 0)
