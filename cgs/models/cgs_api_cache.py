from odoo import api, fields, models, tools


class CgsApiCache(models.AbstractModel):
    _name = "cgs.api.cache"
    _description = "API Cache"
    _order = "expiration_date desc,key"
    _no_value = None

    key = fields.Char(required=True, index=True)

    value = fields.Char()

    invalidated = fields.Boolean()

    expiration_date = fields.Datetime()

    _ttl = "cgs.api_cache_ttl"

    def valid(self):
        return self.filtered_domain(self._is_valid_domain())

    @staticmethod
    def _is_valid_domain():
        return [
            ("invalidated", "=", False),
            ("expiration_date", ">", fields.Datetime.now()),
        ]

    @api.model
    def get_cache(self, key):
        return self.get_cache_multi({key})[key]

    @api.model
    def get_cache_multi(self, keys: set):
        missing_keys = set()
        res = {}
        base_domain = self._is_valid_domain()
        for key in keys:
            cache = self.search([("key", "=", key)] + base_domain, limit=1)
            if not cache:
                missing_keys.add(key)
            else:
                res[key] = cache.value
        if missing_keys:
            res.update(self.reload_cache(missing_keys))
        return res

    @api.model
    def set_cache(self, key, value, ttl=None):
        config = self.env['ir.config_parameter'].sudo()
        api_cache_ttl = config.get_param('cgs.api_cache_ttl')
        ttl = ttl if ttl is not None else int(api_cache_ttl)
        expiration_date = fields.Datetime.add(fields.Datetime.now(), seconds=ttl)
        cache = self.search([("key", "=", key)], limit=1)
        if cache:
            cache.write(
                {
                    "value": value,
                    "expiration_date": expiration_date,
                    "invalidated": False,
                }
            )
        else:
            cache = self.create(
                {"key": key, "value": value, "expiration_date": expiration_date}
            )
        return cache

    @api.model
    def clear_expired_cache(self):
        self.search(self._is_valid_domain()).unlink()

    @api.model
    def reload_cache(self, forced_keys=None):
        api_response_data = self.get_values_from_api()
        res = {}
        forced_keys = forced_keys or []
        for key, value in api_response_data.items():
            record = self.set_cache(key, value)
            if key in forced_keys:
                res[key] = record.value
        for key in forced_keys or []:
            if key not in res:
                record = self.set_cache(key, self._no_value)
                if key in forced_keys:
                    res[key] = record.value
        return res

    def get_values_from_api(self, keys=None):
        raise NotImplementedError()

    @tools.ormcache()
    def get_key(self, **kwargs):
        return "-".join(str(v) for v in kwargs.values())

    @tools.ormcache('default')
    def get_ttl(self, default=3600):  # replace the literal with an constant
        config = self.env['ir.config_parameter'].sudo()
        api_cache_ttl = config.get_param(self._ttl, default)
        return int(api_cache_ttl)
