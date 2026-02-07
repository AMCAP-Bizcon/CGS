from odoo import api, fields, models, Command
import logging

_logger = logging.getLogger(__name__)


class CgsBackgroundJobs(models.Model):
    _name = 'cgs.background.jobs'
    _description = 'CGS Background Jobs'

    name = fields.Char('Job Name', required=True, readonly=True)

    record_model_id = fields.Reference(
        selection=[
            ('sale.order', 'Sale Order'),
            ('cgs.project', 'Project'),
        ],
        string='Related Record',
        required=True
    )
    link_id = fields.Char(required=True)

    order_id = fields.Many2one('sale.order', string="Order Number", compute='_compute_related_fields', store=True, readonly=True)
    account_id = fields.Many2one('res.partner', string="Account", compute='_compute_related_fields', store=True, readonly=True)
    project_id = fields.Many2one('cgs.project', string="Project Name", compute='_compute_related_fields', store=True, readonly=True)

    total_execution_time = fields.Integer(string="Execution Time (s)", readonly=True)
    exception_message = fields.Text(string="Exception Message", readonly=True)
    date_done = fields.Date(string="Date Done", readonly=True)

    job_ids = fields.Many2many('queue.job')

    status = fields.Selection([
        ("wait_dependencies", "Wait Dependencies"),
        ("pending", "Pending"),
        ("enqueued", "Enqueued"),
        ("started", "Started"),
        ("failed", "Failed"),
        ("done", "Done"),
    ], string='Status', compute='_compute_status', store=True, readonly=True)

    failed_record_ids = fields.One2many(
        'cgs.background.jobs.failed.records',
        'job_id',
        string="Failed Records"
    )

    @api.depends('record_model_id')
    def _compute_related_fields(self):
        for record in self:
            related = record.record_model_id
            order_id = account_id = project_id = False
            if related:
                if related._name == "sale.order":
                    order_id = related.id
                    account_id = related.ordered_for_id.id
                    project_id = related.project_id.id
                elif related._name == "cgs.project":
                    project_id = related.id
                    account_id = related.account_id.id
            record.order_id = order_id
            record.account_id = account_id
            record.project_id = project_id

    @api.depends('job_ids.state')
    def _compute_status(self):
        PRIORITY_ORDER = [
            'wait_dependencies',
            'enqueued',
            'pending',
            'started',
            'failed',
            'done'
        ]
        for record in self:
            states_set = set(record.job_ids.mapped('state'))
            # Find first matching state from priority order that exists in job states
            record.status = next(
                (state for state in PRIORITY_ORDER if state in states_set),
                'failed'  # Default fallback if no states match
            )

            if all(s in ['done', 'failed'] for s in states_set):
                durations = [(j.date_done - j.date_created).total_seconds() for j in record.job_ids if
                             j.date_done and j.date_created]
                record.total_execution_time = int(sum(durations))
                record.date_done = max([j.date_done for j in record.job_ids if j.date_done], default=None)

                failed = record.job_ids.filtered(lambda j: j.state == 'failed')
                if failed:
                    record.exception_message = failed[0].exc_info[:1024]

    def _find_or_create(self, name, record_model_id, link_id, job_id):
        domain = [('link_id', '=', link_id)]
        bg_job = self.search(domain, limit=1)
        if not bg_job:
            bg_job = self.create({
                'record_model_id': record_model_id,
                'name': name,
                'link_id': link_id
            })
        if not bg_job.job_ids or job_id not in bg_job.job_ids.ids:
            bg_job.write({
                'job_ids': [Command.link(job_id)]
            })


class CgsBackgroundJobsFailedRecords(models.Model):
    _name = 'cgs.background.jobs.failed.records'
    _description = 'CGS Background Jobs Failed Records'

    record = fields.Text("Record")
    exception_reason = fields.Char('Exception Reason')

    job_id = fields.Many2one(
        'cgs.background.jobs',
        string="Background Job",
        required=True,
        ondelete='cascade'
    )
