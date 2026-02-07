from . import drivers
from . import events
from . import entity_creation_event
from . import order_event
from . import ar_event
from . import audit_event
from . import evidence_event
from . import supporting_document_event


class Events:
    EntityCreation = entity_creation_event.EntityCreationEvent
    Order = order_event.OrderEvent
    AR = ar_event.AREvent
    Audit = audit_event.AuditEvent
    Evidence = evidence_event.EvidenceEvent
    SupportingDocument = supporting_document_event.SupportingDocumentEvent
    # Add other events here

    @classmethod
    def publish(
        self,
        event: events.BaseEvent,
        driver: type(drivers.BaseDriver) = drivers.DefaultDriver,
        dryrun: bool = False,
    ) -> dict:
        return driver.publish(event, dryrun=dryrun)

    @classmethod
    def get(cls, event_name: str, record, raise_if_not_found=True):
        """Retrieve and instantiate an event class by name.
         Check if it is a subclass of events.BaseEvent and has a non-empty 'name' attribute.

        :param str event_name: The name of the event attribute to retrieve.
        :param record: Singleton BaseModel recordset.
                    The data to pass when instantiating the event.
        :param str raise_if_not_found: KeyError is raised if True and event_name is not a valid Event.

        :rtype: events.BaseEvent | None
        :returns: An instance of the event class, or None if not found or invalid.
        """
        event = getattr(cls, event_name, None)
        if event and issubclass(event, events.BaseEvent) and event.name:
            return event(record)
        if not raise_if_not_found:
            return None

        # Dynamically gather all valid event names
        valid_events = [
            name
            for name in dir(cls)
            if not name.startswith("_")
            and isinstance(getattr(cls, name), type)
            and issubclass(getattr(cls, name), events.BaseEvent)
            and getattr(cls, name).name  # has a non-empty 'name'
        ]

        raise KeyError(
            f"Invalid event name '{event_name}'. Valid events are: {', '.join(valid_events)}"
        )
