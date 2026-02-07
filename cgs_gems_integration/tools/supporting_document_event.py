from .evidence_event import EvidenceEvent


class SupportingDocumentEvent(EvidenceEvent):
    name = "SupportingDocumentEvent"

    def _get_s3_object_key(self, record):
        return record._get_attachment().s3_path

    def _validate_model(self):
        if self.record._name == "cgs.entity.supporting.document":
            return True
        else:
            raise ValueError(
                f"{self.name} can only be associated with evidence records.  Received {self.record._name}"
            )
