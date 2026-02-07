from odoo import models, fields


class PortalMixin(models.AbstractModel):
    _inherit = 'portal.mixin'

    partner_portal_access_url = fields.Char(
        'Partner Portal Access URL', compute='_compute_partner_portal_access_url',
        help='Partner Portal URL', store=False)

    def _compute_partner_portal_access_url(self):
        for record in self:
            record.partner_portal_access_url = '#'

    def get_partner_portal_url(self, suffix=None, report_type=None, download=None, query_string=None, anchor=None):
        self.ensure_one()
        url = self.partner_portal_access_url + '%s?access_token=%s%s%s%s%s' % (
            suffix if suffix else '',
            self._portal_ensure_token(),
            '&report_type=%s' % report_type if report_type else '',
            '&download=true' if download else '',
            '&%s' % query_string if query_string else '',
            '#%s' % anchor if anchor else ''
        )
        return url
