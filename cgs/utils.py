from odoo import api, SUPERUSER_ID
def get_record_name_by_xml_id(self, xml_id, raise_if_not_found = False):
    """Fetch the record's name dynamically using its XML ID."""
    record = self.ref(xml_id, raise_if_not_found)
    return record.name if record else None
# Extend Odoo's Environment with the new method
api.Environment.get_record_name_by_xml_id = get_record_name_by_xml_id