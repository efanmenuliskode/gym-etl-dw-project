# Fit-World Gym ETL Pipeline (OLTP -> Staging -> Data Warehouse)

Implementasi lengkap pipeline ETL menggunakan PostgreSQL dan Python sesuai instruksi pada *Building an ETL Pipeline with OLTP, Staging, and Data Warehouse Databases*.

## Arsitektur Database

1. **`oltp_db`**: Schema operasional (Source 1: `membership`, `member`, `passcategory`, `onedaypass`, `merchandise`, `saletransact`, `soldvia`; Source 2: `special_events`) beserta sample data.
2. **`staging_db`**:
   - Schema `oltp`: salinan tabel dan kolom yang dibutuhkan oleh warehouse (tanpa FK constraint).
   - Schema `dw`: struktur star schema yang identik dengan `dw_db` untuk proses transformasi dan validasi sebelum load.
3. **`dw_db`**: Star schema final (`dim_date`, `dim_member`, `dim_item`, `fact_gym_revenue`).

---

## Step 0: Source-to-Target Mapping, Grain, & SCD Type

### Fact Grain
- **`fact_gym_revenue`**: *One row per revenue-generating transaction line item* (pembayaran membership, pembelian one-day guest pass, item penjualan merchandise, atau sewa special event).

### Slowly Changing Dimension (SCD) Strategy
- **`dim_date`**: Static calendar dimension (generate per hari dari rentang tanggal data ± 30 hari + fallback `19000101`).
- **`dim_member`**: **Type 1 (Overwrite)** — menyimpan atribut terbaru `member_name` dan `zip_code`. (Type 2 history tidak diimplementasikan pada tugas ini).
- **`dim_item`**: **Type 1 (Overwrite)** — menyimpan atribut terbaru `item_type`, `item_name`, dan `unit_price`.

### Source-to-Target Mapping

| Target Table | Target Column | Source Table.Column | Transformation Rule |
|---|---|---|---|
| `dim_date` | `date_key` | Generated | `YYYYMMDD` integer dari `full_date` (fallback `19000101`) |
| `dim_date` | `full_date`, `day`, `month`, `month_name`, `quarter`, `year`, `day_of_week`, `is_weekend` | Generated | Calendar attributes per hari |
| `dim_member` | `member_key` | Generated | Surrogate key integer (`1..N`, unknown = `-1`) |
| `dim_member` | `member_id` | `member.membid` / `special_events.corp_cust_id` | `TRIM()`, deduplikasi berdasarkan business key |
| `dim_member` | `member_name` | `member.membname` / `special_events.corp_name_location` | `TRIM()`; untuk `special_events` ambil bagian sebelum koma |
| `dim_member` | `zip_code` | `member.membzip` / `special_events.corp_name_location` | `TRIM()`, NULL -> `'Unknown'`; untuk `special_events` ekstrak kode pos |
| `dim_item` | `item_key` | Generated | Surrogate key integer (`1..N`, unknown = `-1`) |
| `dim_item` | `item_type` | Constant | `'Membership'`, `'Day Pass'`, `'Merchandise'`, `'Special Event'` |
| `dim_item` | `source_id` | `membership.mshpid` / `passcategory.passcatid` / `merchandise.mrchid` / `special_events.event_type_code` | `TRIM()` |
| `dim_item` | `item_name` | `membership.mshpname` / `passcategory.catname` / `merchandise.mrchname` / `special_events.event_type` | `TRIM()`, hapus trailing koma pada `event_type` |
| `dim_item` | `unit_price` | `membership.mshpprice` / `passcategory.price` / `merchandise.mrchprice` / `special_events.amount_charged` | Numeric `(10, 2)` |
| `fact_gym_revenue` | `revenue_id` | Generated | Surrogate key integer (`1..N`) |
| `fact_gym_revenue` | `date_key` | `msdate_payed` / `passdate` / `trans_date` / `event_date` | Lookup ke `dim_date.date_key` |
| `fact_gym_revenue` | `member_key` | `membid` / `corp_cust_id` | Lookup ke `dim_member.member_key` (fallback `-1`) |
| `fact_gym_revenue` | `item_key` | `(item_type, source_id)` | Lookup ke `dim_item.item_key` (fallback `-1`) |
| `fact_gym_revenue` | `quantity` | `1` (membership/pass/event) atau `soldvia.quantity` | Integer |
| `fact_gym_revenue` | `total_amount` | `mshpprice` / `price` / `quantity * mrchprice` / `amount_charged` | Calculated measure |

### Needed OLTP Columns (`config/tables_config.json`)
- `membership`: `mshpid`, `mshpname`, `mshpprice`
- `member`: `membid`, `membname`, `membzip`, `mshpid`, `msdate_payed`
- `passcategory`: `passcatid`, `catname`, `price`
- `onedaypass`: `passdate`, `passcatid`, `membid` *(kolom `passid` tidak diambil karena tidak dipakai di DW)*
- `merchandise`: `mrchid`, `mrchname`, `mrchprice`
- `saletransact`: `strid`, `trans_date`, `membid`
- `soldvia`: `strid`, `mrchid`, `quantity`
- `special_events`: `corp_cust_id`, `corp_name_location`, `event_type_code`, `event_type`, `event_date`, `amount_charged`

---

## Load Strategy (Step 7)
- **Full Reload** dalam satu transaksi: menghapus `fact_gym_revenue` terlebih dahulu lalu tabel dimensi (`dim_date`, `dim_member`, `dim_item`), kemudian menyalin ulang dari `staging_db.dw` dengan mempertahankan surrogate key yang dihasilkan di staging.

---

## Cara Menjalankan

1. **Siapkan database PostgreSQL**:
   Jalankan script SQL secara berurutan:
   - `sql/00_create_databases.sql` (di database `postgres`)
   - `sql/01_oltp_schema.sql` dan `sql/02_oltp_data.sql` (di `oltp_db`)
   - `sql/03_staging_oltp_schema.sql` dan `sql/04_staging_dw_schema.sql` (di `staging_db`)
   - `sql/05_dw_schema.sql` (di `dw_db`)

2. **Isi kredensial database** di `config/.env` (lihat `config/.env.example`):
   ```env
   DB_HOST=localhost
   DB_PORT=5432
   DB_USER=postgres
   DB_PASSWORD=your_password_here
   ```

3. **Jalankan pipeline ETL**:
   ```bash
   .\venv\Scripts\python.exe main.py
   ```
