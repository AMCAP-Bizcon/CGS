import logging
from odoo import api, fields, models

_logger = logging.getLogger(__name__)


class CgsEvidenceAttachmentUtil(models.TransientModel):
    _name = "cgs.evidence.attachment.util"

    @api.model
    def _update_attachments(self):

        self._cr.execute('SELECT cgs_entity_evidence_id, ir_attachment_id FROM cgs_entity_evidence_ir_attachment_rel')
        total_evidence_attachment_count = len(self._cr.fetchall())

        _logger.info('%s total evidence attachments', total_evidence_attachment_count)

        id_set = 0
        updated = 0

        evidence = self.env['cgs.entity.evidence'].search([])
        for e in evidence:
            for a in e.attachment_ids:
                if not a.res_id:
                    a.write({
                        'res_id': e.id,
                    })
                    updated += 1
                    _logger.info('Updated evidence id %s on attachment: %s', e.id, a)
                else:
                    id_set += 1

        _logger.info('%s attachments updated', updated)
        _logger.info('%s attachments already have id set', id_set)
