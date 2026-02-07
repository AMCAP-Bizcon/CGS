from odoo import api, SUPERUSER_ID, Command


def migrate(cr, version):
    env = api.Environment(cr, SUPERUSER_ID, {})

    service_id = env.ref("cgs.cgs_enrollment_service_gems").id
    legacy_ids = [
        "1-2-22776",
        "2-3-30132",
        "1-4-34192",
        "1-8-130625",
        "1-10-144135",
        "1-10-145196",
        "1-11-157070",
        "1-12-159881",
        "1-12-161012",
        "1-13-164361",
        "1-14-166413",
        "1-14-170589",
        "1-15-171816",
        "1-16-178411",
        "1-17-182228",
        "1-17-183038",
        "1-17-183585",
        "1-17-184604",
        "1-17-184872",
        "1-17-185442",
        "1-17-186086",
        "1-18-189468",
        "1-18-190628",
        "1-18-191995",
        "1-19-197234",
        "1-20-199470",
        "1-21-204549",
        "1-21-206299",
        "1-22-209848",
        "1-22-214055",
        "1-23-216017",
        "1-23-219126",
    ]

    cr.execute("""
            INSERT INTO cgs_enrollment_service_res_partner_rel (cgs_enrollment_service_id, res_partner_id)
            SELECT %s, p.id
            FROM res_partner p
            JOIN res_company c ON p.company_id = c.id
            WHERE c.business_unit = %s
               OR p.legacy_id = ANY(%s)
               AND NOT EXISTS (
                   SELECT 1 
                   FROM cgs_enrollment_service_res_partner_rel rel
                   WHERE rel.res_partner_id = p.id
                     AND rel.cgs_enrollment_service_id = %s
               )
        """, (service_id, 'uag', legacy_ids, service_id))
