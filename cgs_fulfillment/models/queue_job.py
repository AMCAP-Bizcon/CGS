from odoo import models, fields, api, _

class QueueJob(models.Model):
    _inherit = 'queue.job'



    @api.model_create_multi
    def create(self, vals_list):
        jobs = super().create(vals_list)
        ctx = self._context
        if ctx.get('use_background_job', False):
            for job in jobs:
                job._link_to_background_job()
        return jobs



    def _link_to_background_job(self):
        ctx = self._context
        record_model_id = ctx.get("record_model_id", False)
        name = ctx.get("name", False)
        link_id = ctx.get('link_id')
        if not record_model_id or not link_id or not name:
            return False
        self.env['cgs.background.jobs']._find_or_create(name, record_model_id, link_id, self.id)
