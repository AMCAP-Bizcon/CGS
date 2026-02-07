from odoo.addons.cgs.const import PRODUCT_NAME_AR_OPT_IN, PRODUCT_NAME_RA, PRODUCT_NAME_RA_RENEWAL, PRODUCT_NAME_AR_RENEWAL


def generate_order_line_query(env, company_ids, order_state, date_start=None, date_end=None,
                               include_is_expired_searchable=False, check_invoice=False):
    domain = [('order_id.company_id', 'in', company_ids),
              ('order_id.state', 'in', order_state),
              ('order_id.auto_convert', '=', True),
              ('order_id.payment_status', '!=', 'paid'),
              ('product_template_id', 'in', [
                  env.ref(PRODUCT_NAME_RA).id,
                  env.ref(PRODUCT_NAME_AR_OPT_IN).id,
                  env.ref(PRODUCT_NAME_RA_RENEWAL).id,
                  env.ref(PRODUCT_NAME_AR_RENEWAL).id,
              ]),
              ('state', 'in', order_state)]

    if date_start is not None and date_end is not None:
        domain += [('order_id.validity_date', '>=', date_start),
                   ('order_id.validity_date', '<=', date_end)]
    if include_is_expired_searchable:
        domain += [('order_id.is_expired_searchable', '=', False)]
    if check_invoice:
        domain += [('order_id.invoice_status', '=', 'invoiced')]
    return domain
