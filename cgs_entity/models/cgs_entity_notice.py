from odoo import models, fields


class EntityNotice(models.Model):
    _name = 'cgs.entity.notice'
    _description = 'Notice'

    entity_unit_id = fields.Many2one('cgs.entity.unit', string='Entity Unit', required=True, tracking=True)

    attachment_id = fields.Many2one('ir.attachment', ondelete='cascade', tracking=True)

    name = fields.Char(required=True, tracking=True)


    # def write(self, vals):
    #     result = super(EntityEvidence, self).write(vals)
    #     self._validate_attachments()
    #     return result
    #
    # @api.model
    # def create(self, vals):
    #     result = super(EntityEvidence, self).create(vals)
    #     result._validate_attachments()
    #     return result
