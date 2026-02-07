
def migrate(cr, version):
    cr.execute(
        """
            ALTER TABLE account_move
            ADD COLUMN display_partner_id INTEGER;
            
            UPDATE account_move
            SET display_partner_id = partner_id
            WHERE move_type in ('out_invoice', 'out_refund', 'out_receipt');
            
            CREATE INDEX IF NOT EXISTS account_move_display_partner_id_idx
            ON account_move (display_partner_id);
            
            ALTER TABLE account_move
            ADD CONSTRAINT account_move_display_partner_id_fkey
            FOREIGN KEY (display_partner_id)
            REFERENCES res_partner (id)
            ON DELETE SET NULL;
        """
    )