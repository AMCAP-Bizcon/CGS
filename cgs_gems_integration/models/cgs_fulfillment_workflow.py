import logging
from odoo import models, fields, api, exceptions, registry
from ..tools import Events
from odoo.addons.cgs.const import PRODUCT_ID_FORMATION, PRODUCT_NAME_CHANGE_OF_AGENT
from odoo.addons.cgs_gems_integration.const import ENTITY_API_STATUS_SENT_TO_GEMS_MANUALLY, ENTITY_API_STATUS_SENT_TO_GEMS

_logger = logging.getLogger(__name__)

class CgsFulfillmentWorkflow(models.Model):
    _inherit = 'cgs.fulfillment.workflow'

    def write(self, vals):
        res = super().write(vals)
        if res:
            _ids = self.ids
            dbname = self.env.cr.dbname
            _context = self._context
            _user_id = self.env.user.id
            is_sudo = self.env.is_superuser()

            @self.env.cr.postcommit.add
            def _after_commit():
                db_registry = registry(dbname)
                with db_registry.cursor() as cr:
                    new_env_self = api.Environment(cr, _user_id, _context)["cgs.fulfillment.workflow"].browse(_ids)
                    if is_sudo:
                        new_env_self = new_env_self.sudo()
                    if vals.get("status") == 'complete':
                        new_env_self._handle_entity_creation_event()
                    if vals.get("date_filed") or vals.get("status") or vals.get("action_required_reason_id"):
                        new_env_self._handle_ar_event()
                    if vals.get("status"):
                        order_ids = new_env_self.mapped('order_id')
                        order_ids._handle_event()
        return res

    def get_field_visible_name(self, field_name):
        return dict(self._fields[field_name].selection).get(self[field_name])

    def _handle_ar_event(self):
        for record in self:
            try:
                event = Events.get('AR', record)
                if event and event.should_be_sent():
                    Events.publish(event)
            except Exception as e:
                _logger.error(f'Unable to send gems ar event {e}')

    def _handle_entity_creation_event(self):
        auto_sync_product_ids = [self.env.ref(PRODUCT_ID_FORMATION).id]
        if self.env["ir.config_parameter"].sudo().get_param("cgs_gems_integration.coa_entity_trigger_enabled") == 'True':
            auto_sync_product_ids.append(self.env.ref(PRODUCT_NAME_CHANGE_OF_AGENT).id)

        for record in self:
            try:
                event = Events.get("EntityCreation", record)
                if event.should_be_sent():
                    '''
                    If 
                        formation fulfillment status updated then update entity status to ENTITY_API_STATUS_SENT_TO_GEMS
                    else
                        1. If entity has formation line → Then don't update entity status and wait for formation to complete 
                            Conditions:
                                Formation line is not cancelled
                                Order is in sale or done status
                        2. If no formation line → Update entity status to manual
                    '''
                    if record.product_template_id.id in auto_sync_product_ids:
                        Events.publish(event)
                        entity_status = ENTITY_API_STATUS_SENT_TO_GEMS[0]
                    else:
                        entity_status = ENTITY_API_STATUS_SENT_TO_GEMS_MANUALLY[0]

                        order_line = record.entity_id.order_ids.order_line.filtered(lambda x: x.order_id.state in ['sale', 'done'] and
                                                        x.product_template_id.id in auto_sync_product_ids and x.product_uom_qty > 0)
                        if order_line:
                            continue
                    record.entity_id.write({
                        'gems_entity_api_status': entity_status,
                        'gems_date_sent': fields.Datetime.now()
                    })

            except Exception as e:
                _logger.error(f'Unable to send gems entity creation event {e}')
