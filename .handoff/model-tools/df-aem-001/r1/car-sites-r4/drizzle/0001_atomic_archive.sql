CREATE TABLE car_r4_outbox (
  slot INTEGER PRIMARY KEY CHECK(slot=1),
  subject_pin TEXT NOT NULL CHECK(length(subject_pin)=64),
  task_id TEXT NOT NULL CHECK(task_id='CAR-AEM-R4-SMOKE-001'),
  receipt_id TEXT NOT NULL CHECK(receipt_id='CAR-AEM-R4-RECEIPT-001'),
  original_text TEXT NOT NULL CHECK(length(original_text) BETWEEN 1 AND 512),
  digest TEXT NOT NULL CHECK(length(digest)=64),
  seal_nonce TEXT NOT NULL CHECK(length(seal_nonce)=36)
);
--> statement-breakpoint
CREATE TABLE car_r4_archive (
  slot INTEGER PRIMARY KEY CHECK(slot=1) REFERENCES car_r4_outbox(slot),
  digest TEXT NOT NULL CHECK(length(digest)=64),
  body BLOB NOT NULL CHECK(typeof(body)='blob' AND length(body) BETWEEN 1 AND 512)
);
--> statement-breakpoint
CREATE TABLE car_r4_mapping (
  slot INTEGER PRIMARY KEY CHECK(slot=1) REFERENCES car_r4_archive(slot),
  task_id TEXT NOT NULL CHECK(task_id='CAR-AEM-R4-SMOKE-001'),
  receipt_id TEXT NOT NULL CHECK(receipt_id='CAR-AEM-R4-RECEIPT-001'),
  blob_sha256 TEXT NOT NULL CHECK(length(blob_sha256)=64)
);
