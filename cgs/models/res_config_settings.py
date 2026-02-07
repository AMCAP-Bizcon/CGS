from odoo import fields, models
from odoo.tools import config


class ResConfigSettings(models.TransientModel):
    _inherit = ['res.config.settings']

    governance_collector_api_key = fields.Char(config_parameter='cgs.governance_collector_api_key')

    ra_export_data_host = fields.Char(config_parameter='cgs.ra_export_data_host')
    ra_export_data_user = fields.Char(config_parameter='cgs.ra_export_data_user')
    ra_export_data_pass = fields.Char(config_parameter='cgs.ra_export_data_pass')
    ra_export_data_db = fields.Char(config_parameter='cgs.ra_export_data_db')
    allow_audit_manual_selection = fields.Boolean(config_parameter='cgs.allow_audit_manual_selection')
    disabled_order_templates = fields.Char(config_parameter='cgs.disabled_order_templates')
    api_cache_ttl = fields.Integer(config_parameter='cgs.api_cache_ttl', default=14400)

    def set_values(self):
        super(ResConfigSettings, self).set_values()
        self._toggle_audit_menu()

    def _toggle_audit_menu(self):
        param = self.env['ir.config_parameter'].sudo().get_param('cgs.allow_audit_order_template')
        menu = self.env.ref('cgs_audit.audit_menu_root', raise_if_not_found=False)
        if menu:
            menu.sudo().write({'active': param == 'True'})

class IrConfigParameter(models.Model):
    _inherit = 'ir.config_parameter'

    @staticmethod
    def get_config_parameter_value(name, raise_if_not_found=True):
        """Expose odoo config parameter values.

        Allows to make queries to know the current config parameter
        values of the system. Can be used from server actions.

        :param str name: system parameter's name.
        :param bool raise_if_not_found: True (default) or False to not raise on KeyError.
        :return: The current value for the given system parameter.
        :rtype: str
        :raise KeyError: if the parameter is not found and raise_if_not_found is True.
        """
        try:
            return str(config[str(name)])
        except KeyError:
            if raise_if_not_found:
                raise
            return None
