from odoo import api, fields, models
from odoo.addons.queue_job.job import (
    WAIT_DEPENDENCIES,
    DONE,
    FAILED,
    PENDING,
    ENQUEUED,
    STARTED,
    CANCELLED,
    Job,
)

NOTHING2DO = "nothing2do"

EXTERNAL_STATES = {
    STARTED: ("in-progress", "In progress"),
    WAIT_DEPENDENCIES: ("in-progress", "In progress"),
    PENDING: ("in-progress", "In progress"),
    ENQUEUED: ("in-progress", "In progress"),
    DONE: (DONE, "Finished"),
    FAILED: (FAILED, "Failed"),
    CANCELLED: (CANCELLED, "Cancelled"),
    NOTHING2DO: (NOTHING2DO, "Nothing to do"),
}


# To be removed, I just let it here to prevent the update to fails first time it run after the renaming.
class QueueJobTrackingMixing(models.AbstractModel):
    _name = "queue.job.tracking.mixing"


class QueueJobTrackerMixin(models.AbstractModel):
    """
    Mixin to track background task metadata and state changes.

    This model is used to monitor and manage the progress and status of background tasks
    executed in the system. It provides information about the total, completed, and failed
    tasks, including their states. Additionally, it allows notification upon task completion
    if configured.

    Attributes for Fields:
        name (Char): A default name for the job tracking record.
        queue_job_ids (Many2many): Related jobs tracked in the queue system.
        queue_job_count (Integer, computed): Total count of all related jobs in the queue.
        done_queue_job_ids (Many2many, computed): Filtered jobs completed successfully.
        done_queue_job_count (Integer, computed): Total count of successfully completed jobs.
        failed_queue_job_ids (Many2many, computed): Filtered jobs that failed.
        failed_queue_job_count (Integer, computed): Total count of failed jobs.
        state (Selection, computed): The current state of the background tasks.
        action_required (Boolean, computed): Indicates if there's user action necessary for failed jobs.
        state_change_date (Datetime, computed): The most recent state change date of the jobs.
        notify_when_done (Boolean): Whether to notify the user when background tasks are done.
    """

    _name = "queue.job.tracker.mixin"
    _description = "Tracking background tasks"
    _order = "create_date desc"

    # Declare the create_date and create_uid just as placeholder for adding them to the view template.
    create_date = fields.Date()
    create_uid = fields.Many2one("res.users")

    name = fields.Char(default="Background Jobs Tracking")
    queue_job_ids = fields.Many2many("queue.job")
    queue_job_count = fields.Integer(
        compute="compute_queue_job_count", compute_sudo=True, store=True
    )
    done_queue_job_ids = fields.Many2many(
        "queue.job", compute="compute_queue_job_ids"
    )
    done_queue_job_count = fields.Integer(
        compute="compute_queue_job_count", compute_sudo=True, store=True
    )
    failed_queue_job_ids = fields.Many2many(
        "queue.job", compute="compute_queue_job_ids"
    )
    failed_queue_job_count = fields.Integer(
        compute="compute_queue_job_count", compute_sudo=True, store=True
    )
    state = fields.Selection(
        [x for x in EXTERNAL_STATES.values()],
        compute="compute_state",
        compute_sudo=True,
        store=True,
    )
    action_required = fields.Boolean(compute="compute_state", compute_sudo=True, store=True)
    state_change_date = fields.Datetime(string="Status Change Date", compute="compute_state", compute_sudo=True, store=True)
    notify_when_done = fields.Boolean(default=True)

    def name_get(self):
        res = []
        for record in self:
            res.append(
                (
                    record.id,
                    f"{record.name or record._description or ' '.join(n.capitalize() for n in record._name.split('.'))}",
                )
            )
        return res

    @api.depends("queue_job_ids.state")
    def compute_queue_job_ids(self):
        # Compute the actual job ids in a separated compute from the counts because we want the counts to be
        # stored and not company-dependents, and the records not stored and company-dependents
        for record in self:
            record.failed_queue_job_ids = record.queue_job_ids.filtered(
                lambda job: job.state == "failed"
            )
            record.done_queue_job_ids = record.queue_job_ids.filtered(
                lambda job: job.state == "done"
            )

    @api.depends("queue_job_ids.state")
    def compute_queue_job_count(self):
        for record in self:
            record.queue_job_count = len(record.queue_job_ids)
            record.failed_queue_job_count = len(record.queue_job_ids.filtered(
                lambda job: job.state == "failed"
            ))
            record.done_queue_job_count = len(record.queue_job_ids.filtered(
                lambda job: job.state == "done"
            ))

    @api.depends("queue_job_ids.state")
    def compute_state(self):
        for record in self:
            state = NOTHING2DO  # If no jobs then the there is nothing to track.
            if record.queue_job_ids:
                states = set(record.queue_job_ids.mapped("state"))
                record.action_required = FAILED in states
                for s, (external_state, _) in EXTERNAL_STATES.items():
                    if s in states:
                        state = external_state
                        break
            if state and state != record.state:
                record.state = state
                record.state_change_date = fields.Datetime.now()
                if state == DONE and record.notify_when_done:
                    record.notify_done_queue_jobs()

    def notify_done_queue_jobs(self):
        """
        Notifies the user about the completion of background tasks.

        Sends a notification to the user that all jobs in the background task queue
        have been completed. The notification message is determined dynamically.

        Raises:
            AttributeError: If `create_uid` or its `send_user_notification` method
                is not properly defined.
        """
        self.create_uid.send_user_notification(
            "Background tasks done.", self.done_queue_jobs_message()
        )

    def done_queue_jobs_message(self):
        """
        Constructs and returns a message about the status of background tasks.

        This method generates a message indicating whether all background
        tasks have been completed successfully, or if one or more tasks
        require attention due to failures.

        Returns:
            str: A message indicating the status of the background tasks.
        """
        message = f"The background tasks have finished."
        if self.action_required:
            message += "\nOne or more tasks have failed; please check them."
        return message

    @property
    def queue_job_channel(self):
        return f"root.{self._name}.{self.env.uid}"


class QueueJob(models.Model):
    _inherit = "queue.job"

    @api.model_create_multi
    def create(self, vals_list):
        res = super().create(vals_list)
        # Link the queue job back to the tracker if any.
        queue_job_tracker = self.env.context.get("queue_job_tracker")
        if queue_job_tracker and hasattr(queue_job_tracker, "queue_job_ids"):
            queue_job_tracker.queue_job_ids += res
        return res

    def requeue(self):
        # Do not requeue Jobs that seems to have been running for more than the time limit, Failed them instead.
        traceback_txt = """The job exceeded its allocated runtime and was consequently terminated and marked as failed by the “Jobs Garbage Collector.” """
        jobs_to_fail = self.filtered(lambda item: item.state == STARTED)
        for record in jobs_to_fail:
            job_ = Job.load(record.env, record.uuid)
            job_.set_failed(
                exc_info=traceback_txt, exc_name="Timeout", exc_message="Job Interrupted for Exceeding Execution Limit"
            )
            job_.store()
            record.env["queue.job"].flush()
            job_.enqueue_waiting()
        # Requeue the rest of the jobs.
        return jobs_to_fail | super(QueueJob, self - jobs_to_fail).requeue()
