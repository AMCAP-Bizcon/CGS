from odoo import models, fields, api


class Partner(models.Model):
    _inherit = 'res.partner'

    entity_ids = fields.One2many('cgs.entity', 'account_id')

    entity_count = fields.Integer(compute='_compute_entity_count', store=True)
    uum_count = fields.Integer(compute='_compute_uum_count')
    vendor_fulfillment_count = fields.Integer(compute='_compute_vendor_fulfillment_count')
    country_requires_state = fields.Boolean(compute='_compute_country_requires_state')
    county = fields.Char(tracking=True)
    agent_number = fields.Char(tracking=True)
    vendor_service_count = fields.Integer(compute='_compute_vendor_service_count')

    @api.depends('entity_ids.account_id', 'entity_ids.active')
    def _compute_entity_count(self):
        for record in self:
            record.entity_count = len(record.entity_ids.filtered('active'))

    def _compute_uum_count(self):
        for record in self:
            record.uum_count = self.env['cgs.entity.unit'].search_count(
                [('account_id', '=', record.id), ('ra', '=', 'Y')])

    def _compute_vendor_fulfillment_count(self):
        for record in self:
            record.vendor_fulfillment_count = (self.env['cgs.fulfillment.workflow'].search_count([
                ('vendor', '=', record.id)
            ]))

    def _compute_vendor_service_count(self):
        for record in self:
            services = (self.env['product.supplierinfo'].read_group(
                domain=[('name', '=', record.id)],
                fields=['name', 'product_tmpl_id'],
                groupby=['product_tmpl_id']
            ))
            record.vendor_service_count = len(services)

    @api.depends('country_id', 'country_id.state_ids', 'country_id.state_required')
    def _compute_country_requires_state(self):
        for record in self:
            record.country_requires_state = bool(len(self.country_id.state_ids) and self.country_id.state_required)

    def action_uum(self):
        context = {'default_account_id': self.id, 'search_default_ra_active': 1}
        return {
            'name': 'Units',
            'type': 'ir.actions.act_window',
            'view_type': 'tree',
            'view_mode': 'list,form',
            'res_model': 'cgs.entity.unit',
            'domain': [('account_id', '=', self.id)],
            'context': context
        }

    def action_entities(self):
        context = {'default_account_id': self.id}
        return {
            'name': 'Entities',
            'type': 'ir.actions.act_window',
            'view_type': 'tree',
            'view_mode': 'list,form',
            'res_model': 'cgs.entity',
            'domain': [('account_id', '=', self.id)],
            'context': context
        }

    def action_vendor_fulfillment(self):
        context = {'default_account_id': self.id}
        return {
            'name': 'Fulfillment Workflow',
            'type': 'ir.actions.act_window',
            'view_type': 'tree',
            'view_mode': 'list,form',
            'res_model': 'cgs.fulfillment.workflow',
            'domain': [('vendor', '=', self.id)],
            'context': context
        }

    def action_vendor_services(self):
        context = {
            'visible_product_tmpl_id': False,
            'search_default_groupby_product': 1,
            'default_name': self.id
        }
        return {
            'name': 'Vendor Pricelists',
            'type': 'ir.actions.act_window',
            'view_type': 'tree',
            'view_mode': 'list,form',
            'res_model': 'product.supplierinfo',
            'domain': [('name', '=', self.id)],
            'context': context
        }
