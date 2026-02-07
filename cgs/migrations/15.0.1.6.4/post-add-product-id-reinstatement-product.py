
def migrate(cr, version):
    # Enable the Subscription Renewals Emails by Default for CC's accounts.
    # Applicable only for new accounts.
    cr.execute("UPDATE res_company SET default_renewal_email_enabled=True WHERE id=3")