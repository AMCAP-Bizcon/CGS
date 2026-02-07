import os
import csv
import re
from odoo import api, SUPERUSER_ID
from odoo.addons.cgs.const import STATE_LINK_TYPE


def migrate(cr, version):
    """Reads CSV and inserts data into the Odoo table."""
    env = api.Environment(cr, SUPERUSER_ID, {})

    # Get the directory of the current migration script
    migration_path = os.path.dirname(os.path.abspath(__file__))
    input_file = os.path.join(migration_path, "states-chart-export.csv")
    url_regex = re.compile(
        r'https?:\/\/(www\.)?[-a-zA-Z0-9@:%._\+~#=]{1,256}\.[a-zA-Z0-9()]{1,6}\b([-a-zA-Z0-9()@:%_\+.~#?&//=]*)')

    with open(input_file, newline='', encoding='utf-8') as csvfile:
        reader = csv.DictReader(csvfile)
        headers = reader.fieldnames[2:]  # Skip "State" and "Nation"

        records = []
        for row in reader:
            state = row["State"]
            nation = row["Nation"]
            state_id = env["res.country.state"].search([
                ('name', '=', state),
                ('country_id.name', '=', nation),
            ], limit=1)

            for header in headers:
                if row[header] and re.match(url_regex, row[header]) is not None:
                    record = {
                        "state_id": state_id.id,
                        "link_type": next((k for k, v in STATE_LINK_TYPE if v == header), None),
                        "link": row[header]
                    }
                    records.append(record)

        # Insert records in batch for performance
        if records:
            env["cgs.state.link"].create(records)
