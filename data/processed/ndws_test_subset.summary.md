# ndws_test_subset.npz

Full file: use raw view or clone. `data/processed/ndws_test_subset.npz` (366,256 bytes).

SHA-256 `d3f7ac3327f2f03e7d694fa3cdad8b8bea6751f3b1f609a742abc12d02387774`

Git blob bytes are authoritative. A local checkout may translate line endings.

**262,144 rows** | [First 50 rows](ndws_test_subset.sample.csv)

Sample columns in order are `tile`, `row`, `col`, `PrevFireMask`, `FireMask`, `elevation`.


Development arrays have shape (64, 64, 64) in tile, row and column order. Samples flatten cells in that order.
- PrevFireMask (float32) ranges from -1.0 to 1.0.
- FireMask (float32) ranges from -1.0 to 1.0.
- elevation (float32) ranges from -3.0 to 3913.0.
