from urllib.parse import urlparse

import base64
import requests
import sys

from odoo.tests import TransactionCase


class TestAntivirus(TransactionCase):

#Eicar test file value looks like this:
#b'WDVPIVAlQEFQWzRcUFpYNTQoUF4pN0NDKTd9JEVJQ0FSLVNUQU5EQVJELUFOVElWSVJVUy1URVNU\nLUZJTEUhJEgrSCo=\n'
    def test_main(self):

        eicar = b'WDVPIVAlQEFQWzRcUFpYNTQoUF4pN0NDKTd9JEVJQ0FSLVNUQU5EQVJELUFOVElWSVJVUy1URVNU\nLUZJTEUhJEgrSCo=\n'
        # white_pixel = b"iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNkYAAAAAYAAjCB0C8AAAAASUVORK5CYII="
        attachment = (
            self.env["ir.attachment"]
                # .with_context(force_s3=True)
                .create({"name": "Attachment", "datas": eicar})
        )
