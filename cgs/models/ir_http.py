import logging
from odoo import models
from odoo.http import request
from urllib.parse import urlparse


_logger = logging.getLogger(__name__)

class CustomIrHttp(models.AbstractModel):
    _inherit = 'ir.http'

    @classmethod
    def _redirect(cls, location, code=303):
        """Intercepts redirections and forces HTTPS using the real host URL."""
        _logger.info(f"Intercepting redirection to: {location}")
        if location.startswith("/") and request.httprequest:
            proto = request.httprequest.headers.get('X-Forwarded-Proto')  # Get protocol from request headers
            if proto in {'http', 'https'}:
                host_url = request.httprequest.host_url.split("://", 1)[-1].rstrip("/")  # Get actual request host URL
                # Force the redirect to the same protocol from request.
                location = f"{proto}://{host_url}{location}"  # Construct the full URL
        return super()._redirect(location, code)
