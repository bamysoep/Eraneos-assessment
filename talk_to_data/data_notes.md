# Data notes

- `customer_id` is per order; `customer_unique_id` identifies a person. Use `customer_unique_id` for "customers", "repeat buyers".
- Orders were placed between 2016-09 and 2018-10. "Now" has no meaning; ask or state the assumption.
- `order_reviews`: `review_id` is not unique (some orders have several reviews). `review_score` is 1–5. Comments are Portuguese and mostly null.
- `order_status`: delivered, shipped, canceled, unavailable, invoiced, processing, created, approved. Delivery dates are null for undelivered orders.
- **Revenue** = `SUM(order_items.price)` on delivered orders, freight excluded. `order_payments.payment_value` is a different total.
- **Late order** = `order_delivered_customer_date > order_estimated_delivery_date`.
- Product category names are Portuguese; join `product_category_name_translation` for English.
- Column spelling in `products`: `product_name_lenght`, `product_description_lenght` (sic).
