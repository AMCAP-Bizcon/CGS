from odoo import models, fields, api
from odoo.exceptions import ValidationError
from odoo.addons.cgs.const import EVIDENCE_TYPE_STATUSES


class EntityEvidence(models.Model):
    _name = 'cgs.entity.evidence'
    _description = 'Evidence'
    _check_company_auto = True
    _inherit = 'cgs.entity.document.mixin'

    account_id = fields.Many2one(related="entity_id.account_id", store=True)
    entity_id = fields.Many2one('cgs.entity', string='Entity', required=True, tracking=True)

    company_id = fields.Many2one(related='entity_id.company_id', string='Company', store=True, readonly=False)

    # Only 1 attachment is allowed per evidence item.
    # This was done in order to be able to use the many2many_binary widget.
    attachment_ids = fields.Many2many('ir.attachment', inverse='_inverse_attachment_ids', string='File', required=False,
                                      tracking=True)

    jurisdiction_id = fields.Many2one('res.country.state')

    type = fields.Selection(tracking=True, selection=sorted(EVIDENCE_TYPE_STATUSES, key=lambda x: x[1]))

    signed_s3_evidence_url = fields.Char(default='none', string='Signed s3 evidence url')

    url = fields.Char(string='URL')

    def _inverse_attachment_ids(self):
        for evidence in self:
            evidence.attachment_ids.write({
                'res_id': evidence.id,
            })

    @api.onchange('attachment_ids')
    def _allow_one_attachment(self):
        max_size_mb = float(self.env['ir.config_parameter'].sudo().get_param('cgs.evidence_email_max_size_mb', 10))
        max_size_bytes = max_size_mb * 1024 * 1024
        for record in self:
            if len(record.attachment_ids) > 1:
                raise ValidationError("Please upload 1 item at a time.")
            for attachment in record.attachment_ids:
                if attachment.file_size > max_size_bytes:
                    return {
                    'warning': {
                        'title': 'Large File Detected',
                        'message': f"The file '{attachment.name}' exceeds the recommended size of {max_size_mb} MB.\n\n"
                                   "NOTE: This evidence will need to be delivered manually and cannot be automatically emailed."
                    }
                }
            

    def _validate_attachments(self):
        for record in self:
            if not record.attachment_ids and not record.env.context.get('import_file'):
                raise ValidationError("Please attach a file to all evidence records before saving.")

    def prepare_attachment_values_from_url(self):
        return {
            "name": f'evidence_url_{self.id}',
            "type": "url",
            "url": self.url
        }

    def _update_attachment_url(self, vals):
        url = vals.get('url', False)
        if url:
            for record in self:
                if len(record.attachment_ids) > 0 and record.attachment_ids[0].type == 'url':
                    self.attachment_ids[0].url = url
                elif not record.attachment_ids:
                    record.attachment_ids = [fields.Command.create(record.prepare_attachment_values_from_url())]
                else:
                    raise ValidationError("You cannot associate a URL with an attachment of a different type.")

    def write(self, vals):
        result = super(EntityEvidence, self).write(vals)
        self._update_attachment_url(vals)
        self._validate_attachments()
        return result

    @api.model_create_multi
    def create(self, vals_list):
        result = super(EntityEvidence, self).create(vals_list)
        for record, values in zip(result, vals_list):
            url = values.get('url')
            if url:
                record.attachment_ids = [fields.Command.create(record.prepare_attachment_values_from_url())]
        result._validate_attachments()
        return result
