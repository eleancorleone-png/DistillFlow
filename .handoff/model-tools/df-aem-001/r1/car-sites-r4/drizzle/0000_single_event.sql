CREATE TABLE car_smoke_v1 (
  slot INTEGER PRIMARY KEY CHECK (slot=1),
  subject_pin TEXT NOT NULL CHECK(length(subject_pin)=64),
  task_id TEXT NOT NULL CHECK(task_id='CAR-AEM-R3-SMOKE-001'),
  receipt_id TEXT NOT NULL CHECK(receipt_id='CAR-AEM-R3-RECEIPT-001'),
  original_text TEXT NOT NULL CHECK(length(original_text) BETWEEN 1 AND 512),
  digest TEXT NOT NULL CHECK(length(digest)=64)
);
