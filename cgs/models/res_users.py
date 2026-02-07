from odoo import fields, models


class User(models.Model):
    _inherit = 'res.users'

    # A user will be able to update his FinCEN ID
    fincen_id = fields.Char(string="FinCEN ID")

    @property
    def SELF_READABLE_FIELDS(self):
        return super().SELF_READABLE_FIELDS + ['fincen_id']

    @property
    def SELF_WRITEABLE_FIELDS(self):
        return super().SELF_WRITEABLE_FIELDS + ['fincen_id']

    def send_user_notification(self, title, message, sticky=True, warning=True):
        """
        Send a simple notification message to the user's partner.

        The method sends a notification with given title and message to the user's linked
        partner through the 'bus.bus' model. Notifications can be marked as sticky and/or
        warning based on the provided parameters.

        Args:
            title (str): The title of the notification.
            message (str): The message content of the notification.
            sticky (bool): Indicates whether the notification is sticky. Defaults to True.
            warning (bool): Indicates whether the notification is a warning. Defaults to True.
        """
        for user in self:
            self.env['bus.bus']._sendone(user.partner_id, 'simple_notification', {
                'title': title,
                'message': message,
                'sticky': sticky,
                'warning': warning,
            })