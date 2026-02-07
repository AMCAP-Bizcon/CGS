from odoo import models, exceptions
from ..tools import Events


class Base(models.AbstractModel):
    _inherit = 'base'

    def publish_gems_event(self, event_name, dryrun=False):
        """Publish a GEMS event by name if it exists and should be sent.

        Looks up the event by name, ensures it is valid, and publishes it unless `dryrun` is True.

        :param str event_name: The name of the event to publish.
        :param bool dryrun: If True, the event will not be actually sent (dry-run mode).
        :raises exceptions.ValidationError: If the event is not found, not valid,
                                            or should not be sent.

        :rtype: dict
        :returns: An action dictionary to display a success notification in the UI.
        """
        self.ensure_one()
        try:
            event = Events.get(event_name, self)
        except (ValueError, KeyError) as e:
            raise exceptions.ValidationError(str(e))
        if not event.should_be_sent():
            raise exceptions.ValidationError("Event %s doesn't need to be sent" % event_name)
        res = Events.publish(event, dryrun=dryrun)
        return {
            "type": "ir.actions.client",
            "tag": "display_notification",
            "params": {
                "title": "Success",
                "message": (
                    f"Event published successfully (result: {res})"
                ),
                "type": "success",
                "sticky": False,
            },
        }
