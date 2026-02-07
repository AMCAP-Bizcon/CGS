import logging

from odoo.addons.cgs.const import PRODUCT_NAME_RA, CC,UAG

from odoo import models, fields, api, Command
from ..tools import Events

_logger = logging.getLogger(__name__)


class CgsFulfillmentAudit(models.Model):
    _inherit = 'cgs.fulfillment.audit'
    audit_info_id = fields.Many2one("cgs.audit.info")
    audit_gems_entity_id = fields.Char(related="audit_info_id.gems_entity_id", string="GEMS Entity ID", readonly=False)

    # Audit gems event is a manually triggered BG job. This field is used to track whether the line item was considered in the Job.
    gems_synced_date = fields.Datetime()

    gems_event_published_date = fields.Datetime(string='Date Sent to GEMS')

    def _check_entity_mismatch(self, entity_id, update=False):
        if not entity_id:
            return False
        audit_gems_entity_id = self.audit_gems_entity_id or '' # to fix issue with null vs '' comparison
        entity_gems_id = entity_id.gems_entity_id or ''
        mismatch = (entity_gems_id != audit_gems_entity_id
                    or super(CgsFulfillmentAudit, self)._check_entity_mismatch(entity_id=entity_id, update=update))
        if mismatch and update:
            entity_id.write({"gems_entity_id": self.audit_gems_entity_id})
            return False
        return mismatch

    def _create_post_audit_entity(self):
        entity_id = super(CgsFulfillmentAudit, self)._create_post_audit_entity()
        entity_id.gems_entity_id = self.audit_gems_entity_id
        return entity_id

    def get_field_visible_name(self, field_name):
        return dict(self._fields[field_name].selection).get(self[field_name])

    def handle_audit_event(self):
        for record in self:
            vals = {
                "gems_synced_date": fields.Datetime.now()
            }
            try:
                event = Events.get('Audit', record)
                if event.should_be_sent():
                    Events.publish(event)
                    vals.update({"gems_event_published_date": fields.Datetime.now()})
            except Exception as e:
                _logger.error(f'Unable to send gems Audit event {e}', e)
            record.write(vals)

    def get_agent_name(self):
        agent_name = ""
        ra_service = self.env.ref(PRODUCT_NAME_RA)
        is_ra_selected = ra_service in self.audit_services

        if is_ra_selected:
            if self.company_id.business_unit == UAG:
                agent_name = self.env.ref('cgs_gems_integration.agent_uag').value
            elif self.company_id.business_unit == CC:
                agent_name = self.env.ref('cgs_gems_integration.agent_ccni').value

        return agent_name

    @api.depends('audit_services', 'audit_status', 'audit_notes', 'status', 'audit_gems_entity_id')
    def _compute_am_next_steps(self):
        super()._compute_am_next_steps()
        for record in self:
            next_step_ids = record.am_next_step_ids.ids
            if record.account_id.is_gems_enabled and not record.audit_info_id.gems_entity_id:
                next_step_ids = self._add_next_step(next_step_ids, 'cgs_audit.gems_entity_id_assignment')
            record.am_next_step_ids = [Command.set(next_step_ids)]



class CgsAuditInfo(models.Model):
    _inherit = 'cgs.audit.info'
    gems_entity_id = fields.Char(string='GEMS Entity ID')
