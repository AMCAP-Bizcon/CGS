
def migrate(cr, version):
    cr.execute("""
-- Fix external_status values for cancelled orders
UPDATE sale_order
SET external_status = 'Cancelled'
WHERE external_status <> 'Cancelled'
  AND NOT EXISTS (
    SELECT 1
    FROM sale_order_line AS sol
    WHERE sol.order_id = sale_order.id
      AND (sol.fulfillment_status IS NOT NULL AND sol.fulfillment_status <> 'cancelled')
  );

-- Add column for new computed field "completion_timestamp"
ALTER TABLE sale_order
ADD COLUMN IF NOT EXISTS completion_timestamp TIMESTAMP WITHOUT TIME ZONE;

-- Set completion_timestamp to fulfillment_status_updated_timestamp for orders with external_status = 'Complete'
UPDATE sale_order
SET completion_timestamp = fulfillment_status_updated_timestamp
WHERE external_status = 'Complete';
    """)
