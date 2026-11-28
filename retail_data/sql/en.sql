CREATE DATABASE IF NOT EXISTS `retail_data_en`;

CREATE TABLE IF NOT EXISTS `retail_data_en`.`divisions` (
  `division_id` UInt32 COMMENT 'Unique division key',
  `parent_id` Nullable(UInt32) COMMENT 'Parent in the organisation hierarchy',
  `name` String COMMENT 'Division name',
  `kind` LowCardinality(String) COMMENT 'Store, warehouse or office',
  `city` LowCardinality(String) COMMENT 'Location city',
  `region` LowCardinality(String) COMMENT 'Management region',
  `format` LowCardinality(String) COMMENT 'Mall, high street, warehouse or office',
  `open_date` Date COMMENT 'Opening date; precedes facts'
)
ENGINE = MergeTree
ORDER BY (`division_id`)
COMMENT 'Company stores, central warehouse and head office. One row per division';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`employees` (
  `employee_id` UInt32 COMMENT 'Employee key',
  `division_id` UInt32 COMMENT 'Assigned division',
  `full_name` String COMMENT 'Fictional name, transliterated in English',
  `position` LowCardinality(String) COMMENT 'Employee position',
  `hire_date` Date COMMENT 'Hire date before first sale',
  `monthly_salary` Decimal(14,2) COMMENT 'Monthly salary in RUB, not annual'
)
ENGINE = MergeTree
ORDER BY (`employee_id`)
COMMENT 'Synthetic chain employees. One row per employee, current assignment';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`suppliers` (
  `supplier_id` UInt32 COMMENT 'Supplier key',
  `name` String COMMENT 'Fictional company name',
  `lead_days` UInt16 COMMENT 'Standard replenishment lead time in days'
)
ENGINE = MergeTree
ORDER BY (`supplier_id`)
COMMENT 'Fictional jewellery manufacturers. One row per supplier';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`gemstones` (
  `gemstone_id` UInt32 COMMENT 'Gemstone type key',
  `name` String COMMENT 'Gemstone name',
  `origin` LowCardinality(String) COMMENT 'Natural or synthetic stone'
)
ENGINE = MergeTree
ORDER BY (`gemstone_id`)
COMMENT 'Jewellery gemstone types. One row per gemstone type';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`products` (
  `product_id` UInt32 COMMENT 'Design key',
  `article` String COMMENT 'Article code; identical in RU and EN',
  `name` String COMMENT 'Jewellery name',
  `category` LowCardinality(String) COMMENT 'Rings, earrings, chains, bracelets, pendants, brooches',
  `metal` LowCardinality(String) COMMENT 'Precious metal',
  `fineness` UInt16 COMMENT 'Metal fineness in parts per thousand',
  `collection` LowCardinality(String) COMMENT 'Design collection',
  `supplier_id` UInt32 COMMENT 'Manufacturer',
  `gemstone_id` Nullable(UInt32) COMMENT 'Stone type; NULL means no stones',
  `stone_carat` Decimal(8,3) COMMENT 'Total design gemstone weight in carats',
  `description` String COMMENT 'Product card text for RAG'
)
ENGINE = MergeTree
ORDER BY (`product_id`)
COMMENT 'Jewellery product designs. One row per design article, excluding size';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`product_variants` (
  `variant_id` UInt32 COMMENT 'Size variant key',
  `product_id` UInt32 COMMENT 'Product design',
  `sku` String COMMENT 'Unique article-and-size code',
  `size` String COMMENT 'Ring size, length in cm or one size',
  `weight_g` Decimal(8,3) COMMENT 'Nominal item weight in grams',
  `list_price` Decimal(14,2) COMMENT 'Base unit price in RUB, VAT included',
  `unit_cost` Decimal(14,2) COMMENT 'Unit accounting cost in RUB'
)
ENGINE = MergeTree
ORDER BY (`variant_id`)
COMMENT 'Size variants of designs. One row per article and size; SKU is the stock unit';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`customers` (
  `customer_id` UInt32 COMMENT 'Customer key; no phone or email',
  `alias` String COMMENT 'Fictional customer alias',
  `loyalty_tier` LowCardinality(String) COMMENT 'Loyalty tier',
  `registered_date` Date COMMENT 'Registration before first purchase'
)
ENGINE = MergeTree
ORDER BY (`customer_id`)
COMMENT 'Synthetic anonymous customers. One row per loyalty customer';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`promotions` (
  `promotion_id` UInt32 COMMENT 'Promotion key',
  `name` String COMMENT 'Promotion name',
  `start_date` Date COMMENT 'First day inclusive',
  `end_date` Date COMMENT 'Last day inclusive',
  `discount_pct` UInt8 COMMENT 'Discount percentage, 0–100',
  `terms` String COMMENT 'Eligibility; promotions do not stack'
)
ENGINE = MergeTree
ORDER BY (`promotion_id`)
COMMENT 'Company promotions and validity. One row per promotion';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`promotion_products` (
  `promotion_id` UInt32 COMMENT 'Promotion',
  `product_id` UInt32 COMMENT 'Eligible design'
)
ENGINE = MergeTree
ORDER BY (`promotion_id`, `product_id`)
COMMENT 'Promotion assortment. One row per promotion and design';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`online_orders` (
  `order_id` UInt64 COMMENT 'Order key',
  `created_at` DateTime('Europe/Moscow') COMMENT 'Order placement timestamp',
  `customer_id` UInt32 COMMENT 'Customer',
  `division_id` UInt32 COMMENT 'Fulfilment warehouse or store',
  `status` LowCardinality(String) COMMENT 'Completed or cancelled',
  `delivery_method` LowCardinality(String) COMMENT 'Pickup or delivery',
  `order_amount` Decimal(14,2) COMMENT 'Discounted item total; not additive revenue'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`created_at`)
ORDER BY (`created_at`, `order_id`)
COMMENT 'All online orders, including cancellations. One row per order, final status';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`online_order_items` (
  `order_line_id` UInt64 COMMENT 'Unique order line key',
  `order_id` UInt64 COMMENT 'Parent order',
  `variant_id` UInt32 COMMENT 'Size variant',
  `quantity` UInt16 COMMENT 'Ordered quantity',
  `line_amount` Decimal(14,2) COMMENT 'Discounted line amount RUB'
)
ENGINE = MergeTree
ORDER BY (`order_id`, `order_line_id`)
COMMENT 'Online order item lines. One row per order line';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`receipts` (
  `receipt_id` UInt64 COMMENT 'Receipt key',
  `sold_at` DateTime('Europe/Moscow') COMMENT 'Sale timestamp',
  `division_id` UInt32 COMMENT 'Selling or fulfilment division',
  `employee_id` UInt32 COMMENT 'Responsible division employee',
  `customer_id` UInt32 COMMENT 'Customer',
  `channel` LowCardinality(String) COMMENT 'Store or online',
  `order_id` Nullable(UInt64) COMMENT 'Online order; NULL for offline'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`sold_at`)
ORDER BY (`sold_at`, `receipt_id`)
COMMENT 'Completed purchases across channels. One row per receipt, not per item';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`sales` (
  `sale_id` UInt64 COMMENT 'Unique sale line key',
  `receipt_id` UInt64 COMMENT 'Parent receipt',
  `sale_date` Date COMMENT 'Business date of sale',
  `division_id` UInt32 COMMENT 'Selling division; warehouse for delivery',
  `employee_id` UInt32 COMMENT 'Responsible employee',
  `variant_id` UInt32 COMMENT 'Product and size via SKU',
  `promotion_id` Nullable(UInt32) COMMENT 'Applied promotion; no stacking',
  `quantity` UInt16 COMMENT 'Positive quantity sold',
  `unit_price` Decimal(14,2) COMMENT 'Pre-discount unit price',
  `discount_amount` Decimal(14,2) COMMENT 'Discount for the entire line RUB',
  `revenue` Decimal(14,2) COMMENT 'quantity × unit_price − discount_amount, RUB including VAT',
  `cost_amount` Decimal(14,2) COMMENT 'Cost of the entire line RUB'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`sale_date`)
ORDER BY (`sale_date`, `division_id`, `sale_id`)
COMMENT 'Sold items across channels. One receipt line per SKU; returns stored separately';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`returns` (
  `return_id` UInt64 COMMENT 'Return key',
  `sale_id` UInt64 COMMENT 'Original sale line',
  `return_date` Date COMMENT 'Date on or after sale',
  `division_id` UInt32 COMMENT 'Receiving division',
  `variant_id` UInt32 COMMENT 'Returned variant',
  `quantity` UInt16 COMMENT 'Positive returned quantity',
  `refund_amount` Decimal(14,2) COMMENT 'Refund after original discount',
  `cost_amount` Decimal(14,2) COMMENT 'Reversed cost',
  `reason` LowCardinality(String) COMMENT 'Synthetic reason; not a legal policy'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`return_date`)
ORDER BY (`return_date`, `return_id`)
COMMENT 'Synthetic returns of sold items. One return per sale line at most';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`stock_movements` (
  `movement_id` UInt64 COMMENT 'Movement key',
  `movement_date` Date COMMENT 'Business movement date',
  `division_id` UInt32 COMMENT 'Stock location',
  `variant_id` UInt32 COMMENT 'Size variant',
  `kind` LowCardinality(String) COMMENT 'Opening, receipt, transfer, sale, return',
  `quantity_delta` Int32 COMMENT 'Signed change; outbound negative',
  `reference_id` UInt64 COMMENT 'sale_id/return_id/transfer_id; 0 for opening'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`movement_date`)
ORDER BY (`movement_date`, `division_id`, `variant_id`, `movement_id`)
COMMENT 'All changes in physical stock. One signed SKU change in a division';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`inventory` (
  `snapshot_date` Date COMMENT 'End-of-day snapshot; do not sum across dates',
  `division_id` UInt32 COMMENT 'Store or central warehouse, not office',
  `variant_id` UInt32 COMMENT 'Article and size via product_variants',
  `on_hand` Int32 COMMENT 'Physical stock, always >= 0',
  `reserved` UInt16 COMMENT 'All orders finalised within day in this model, hence 0',
  `available` Int32 COMMENT 'on_hand − reserved'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`snapshot_date`)
ORDER BY (`snapshot_date`, `division_id`, `variant_id`)
COMMENT 'Daily stock history. Date × stock location × SKU; zero balances included';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`sales_plans` (
  `month` Date COMMENT 'First day of month',
  `division_id` UInt32 COMMENT 'Division',
  `revenue_target` Decimal(16,2) COMMENT 'Gross sales revenue target before returns RUB',
  `receipt_target` UInt32 COMMENT 'Completed receipt count target'
)
ENGINE = MergeTree
ORDER BY (`month`, `division_id`)
COMMENT 'Division sales targets. Month × selling division';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`store_traffic` (
  `visit_date` Date COMMENT 'Business date',
  `division_id` UInt32 COMMENT 'Physical store',
  `visitors` UInt32 COMMENT 'Visit count, not unique people'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`visit_date`)
ORDER BY (`visit_date`, `division_id`)
COMMENT 'Physical store visits. One row per store and day';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`customer_reviews` (
  `review_id` UInt64 COMMENT 'Review key',
  `receipt_id` UInt64 COMMENT 'Completed purchase',
  `review_date` Date COMMENT 'Review date on or after purchase',
  `division_id` UInt32 COMMENT 'Reviewed division',
  `customer_id` UInt32 COMMENT 'Review author',
  `rating` UInt8 COMMENT 'Rating from 1 to 5',
  `topic` LowCardinality(String) COMMENT 'Reference topic for text experiments',
  `text` String COMMENT 'Synthetic text with equivalent RU/EN meaning'
)
ENGINE = MergeTree
PARTITION BY toYYYYMM(`review_date`)
ORDER BY (`review_date`, `review_id`)
COMMENT 'Paired synthetic customer reviews. One review of a completed purchase';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`hh_vacancies` (
  `id` String COMMENT 'Source identifier; duplicate records are retained',
  `name` Nullable(String) COMMENT 'Vacancy title',
  `area` Nullable(String) COMMENT 'Vacancy locality in source representation',
  `url` Nullable(String) COMMENT 'Technical source URL, retained verbatim',
  `alternate_url` Nullable(String) COMMENT 'Public vacancy URL, retained verbatim',
  `requirement` Nullable(String) COMMENT 'Candidate requirements; may contain HTML',
  `responsibility` Nullable(String) COMMENT 'Job responsibilities; may contain HTML',
  `description` Nullable(String) COMMENT 'Full vacancy description; HTML tags are retained',
  `employer` Nullable(String) COMMENT 'Employer name from the source',
  `experience` Nullable(String) COMMENT 'Textual experience requirement',
  `employment` Nullable(String) COMMENT 'Employment type in source representation',
  `schedule` Nullable(String) COMMENT 'Working arrangement or schedule',
  `published_at` Nullable(DateTime) COMMENT 'Source vacancy publication time, if known',
  `created_at` Nullable(DateTime) COMMENT 'Source vacancy creation time, if known',
  `salary_from` Nullable(Float64) COMMENT 'Salary lower bound in salary_currency; NULL if unknown',
  `salary_to` Nullable(Float64) COMMENT 'Salary upper bound in salary_currency; NULL if unknown',
  `salary_currency` Nullable(String) COMMENT 'Source salary currency code; not necessarily RUB',
  `salary_gross` Nullable(Bool) COMMENT 'TRUE is before tax, FALSE after tax; NULL is unknown',
  `search_query` Nullable(String) COMMENT 'Search phrase used when collecting the record',
  `area_id` Nullable(Int32) COMMENT 'Technical locality identifier in the source',
  `parsed_date` DateTime COMMENT 'Collection timestamp; not publication date or proof of current availability',
  `source` Nullable(String) COMMENT 'Technical provenance label; not translated'
)
ENGINE = MergeTree
ORDER BY (parsed_date, id)
SETTINGS index_granularity = 8192
COMMENT 'Source HR records; human-readable content translated locally';

CREATE TABLE IF NOT EXISTS `retail_data_en`.`hh_resumes` (
  `id` String COMMENT 'Source identifier; duplicate records are retained',
  `title` Nullable(String) COMMENT 'Resume title or desired position',
  `url` Nullable(String) COMMENT 'Technical source URL, retained verbatim',
  `specialization` Array(Nullable(String)) COMMENT 'Specialisation array; elements may be NULL',
  `last_company` Nullable(String) COMMENT 'Most recently listed company',
  `last_position` Nullable(String) COMMENT 'Most recently listed position',
  `last_experience_description` Nullable(String) COMMENT 'Last work experience description; may contain personal information',
  `last_company_experience_period` Nullable(String) COMMENT 'Textual employment period at the last company, not numeric tenure',
  `skills` Array(String) COMMENT 'Skill array; technical terms without Cyrillic are retained',
  `education` Array(String) COMMENT 'Education details array',
  `courses` Array(String) COMMENT 'Courses and further training array',
  `salary` Nullable(String) COMMENT 'Original textual salary expectation; parse before numerical use',
  `age` Nullable(Int32) COMMENT 'Source age; not used as a ranking criterion',
  `total_experience` Nullable(String) COMMENT 'Original textual total experience',
  `experience_months` Nullable(Int32) COMMENT 'Total experience in months if provided; NULL is not zero',
  `location` Nullable(String) COMMENT 'Candidate location in the source',
  `gender` Nullable(String) COMMENT 'Source gender field; not used as a ranking criterion',
  `applicant_status` Nullable(String) COMMENT 'Job search status at collection time',
  `search_query` Nullable(String) COMMENT 'Search phrase used when collecting the record',
  `parsed_date` DateTime COMMENT 'Collection timestamp; not publication date or proof of current availability',
  `source` Nullable(String) COMMENT 'Technical provenance label; not translated'
)
ENGINE = MergeTree
ORDER BY (parsed_date, id)
SETTINGS index_granularity = 8192
COMMENT 'Source HR records; human-readable content translated locally';
