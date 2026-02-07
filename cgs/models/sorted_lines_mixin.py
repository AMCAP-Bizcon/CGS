from odoo import models, fields
from ..const import BANKRUPTCY_NAMES, FBN_SEARCH_NAMES, MECHANIC_LIENS_NAMES, \
    UCC_RESULTS_REPORT_EXCLUDED_PRODUCTS


class SortedLinesMixin(models.AbstractModel):
    _name = "sorted.lines.mixin"
    _description = "Sale order lines and account lines mixin model"

    search_term_id = fields.Many2one("search.term")
    search_term = fields.Char(related="search_term_id.name", readonly=False)
    search_reference = fields.Char(related="search_term_id.search_term_info_id.name", readonly=False)
    search_timeframe = fields.Selection(related="search_term_id.search_term_info_id.timeframe", readonly=False)
    search_from_date = fields.Date(related="search_term_id.search_term_info_id.ucc_regarding_from_date", readonly=False)
    search_through_date = fields.Date(related="search_term_id.search_term_info_id.ucc_regarding_through_date", readonly=False)
    search_result = fields.Char(related="search_term_id.search_term_info_id.ucc_regarding_result", readonly=False)
    search_copies = fields.Selection(related="search_term_id.search_term_info_id.copies", readonly=False)

    def get_sorted_records(self):
        is_ucc = self.filtered(lambda line: line.product_id.is_ucc_product())
        # XXX: If there are any UCC line then sort all the lines else do no sorting.
        if is_ucc:
            return self.sorted(key=lambda item: item.get_sort_order())
        else:
            return self

    def get_sort_order(self):
        self.ensure_one()
        jurisdiction = getattr(self.jurisdiction_id, "name", self.jurisdiction_id) or ""
        jurisdiction_type_sort = self._get_jurisdiction_type_sort()
        service_name = (self.product_id.name or "").lower()
        sub_jurisdiction = getattr(self.sub_jurisdiction_id, "name", self.sub_jurisdiction_id) or ""
        search_term_sort = self._get_search_term_sort()
        return jurisdiction, jurisdiction_type_sort, service_name, sub_jurisdiction, search_term_sort

    def _get_jurisdiction_type_sort(self):
        self.ensure_one()
        service_name = (self.product_id.name or "").lower()
        jurisdiction_type = (getattr(self.jurisdiction_type_id, "name", self.jurisdiction_type_id) or "").lower()
        res = 2 if jurisdiction_type else 99  # Default is for County level
        if any(name in service_name for name in MECHANIC_LIENS_NAMES):
            res = 4
        elif any(name in service_name for name in FBN_SEARCH_NAMES):
            res = 5
        elif any(name in service_name for name in BANKRUPTCY_NAMES):
            res = 7
        elif jurisdiction_type == 'state':
            res = 1
        elif any(keyword in jurisdiction_type for keyword in
                 ['family', 'civil', 'clerk of']):
            res = 3
        elif 'district' in jurisdiction_type:
            res = 6
        return res

    def _get_search_term_sort(self):
        self.ensure_one()
        search_term = (self.search_term or "").lower()
        search_reference = (self.search_reference or "").lower()
        res = 3 if search_term else 9  # Default is for County level
        if search_term and search_reference:
            res = 1
        elif "trust" in search_term:
            res = 2
        elif "," in search_term:
            res = 4
        return f"{res}{search_term}{search_reference}"

    def get_excluded_products(self):
        return UCC_RESULTS_REPORT_EXCLUDED_PRODUCTS