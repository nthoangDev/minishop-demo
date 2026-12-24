# MiniShop – Quản lý đơn hàng (bài test IT-ERP)

App nhỏ quản lý đơn hàng viết bằng **Django 5.2** + **MySQL 8.4** (chạy bằng Docker).
Giao diện dùng Django Admin có sẵn, thêm một trang báo cáo doanh thu theo ngày.

Mọi quy tắc nghiệp vụ nằm ở **server** (model), không phụ thuộc form hay giao diện:
thành tiền tự tính, số lượng và đơn giá phải lớn hơn 0, và đơn đã chốt thì bị khóa.

## Yêu cầu

- Python 3.10 trở lên (đã chạy thử với 3.12)
- Docker (để chạy MySQL) – hoặc một MySQL 8.0.16+ có sẵn, xem mục "Dùng MySQL có sẵn"
- Linux/macOS: gói `mysqlclient` cần thư viện hệ thống, ví dụ Debian/Ubuntu:
  `sudo apt install pkg-config default-libmysqlclient-dev build-essential`.
  Windows có sẵn bản dựng nên không cần cài thêm.

## Cài đặt và chạy

```bash
# 1. Lấy mã nguồn
git clone https://github.com/nthoangDev/minishop-demo.git
cd minishop-demo

# 2. Chạy MySQL (lần đầu sẽ tự tạo database "minishop" và user ứng dụng)
docker compose up -d

# 3. Môi trường Python
python -m venv .venv
#   Windows PowerShell: .\.venv\Scripts\Activate.ps1
#   Linux/macOS:        source .venv/bin/activate
pip install -r requirements.txt

# 4. Tạo bảng, tạo tài khoản quản trị, chạy
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

Mở http://127.0.0.1:8000/admin/ và đăng nhập bằng tài khoản vừa tạo.

- **Đơn hàng:** http://127.0.0.1:8000/admin/orders/order/
- **Báo cáo doanh thu:** nút "Báo cáo doanh thu" trên danh sách đơn, hoặc http://127.0.0.1:8000/reports/revenue/
  (cần đăng nhập tài khoản staff; có thể lọc "từ ngày – đến ngày")

### Chạy test tự động

```bash
python manage.py test
```
33 test, Django tự tạo rồi xóa database `test_minishop` nên không đụng dữ liệu thật.
Script khởi tạo MySQL đã cấp sẵn quyền cho việc này.

### Cấu hình kết nối DB

`settings.py` đọc các biến môi trường sau, mặc định trùng với `docker-compose.yml`:

| Biến | Mặc định |
|---|---|
| `DB_NAME` | `minishop` |
| `DB_USER` | `minishop` |
| `DB_PASSWORD` | `minishop` |
| `DB_HOST` | `127.0.0.1` |
| `DB_PORT` | `3306` |

Nếu cổng 3306 đã bận, đặt biến `DB_PORT` (ví dụ 3307) trong terminal **trước khi** chạy cả
`docker compose up -d` và `python manage.py ...`; cả hai cùng đọc biến này.

### Dùng MySQL có sẵn (không Docker)

Tạo database và user rồi đặt các biến `DB_*` ở trên. User cần quyền `ALL` trên database
đó và trên `test\_%` (để chạy test). MySQL phải có **bảng múi giờ** (`mysql_tzinfo_to_sql`),
nếu không báo cáo theo ngày sẽ trống; image Docker `mysql:8.4` đã có sẵn.

## Quy tắc nghiệp vụ và nơi cài đặt

| Yêu cầu | Cách làm | File |
|---|---|---|
| Thành tiền = số lượng × đơn giá, do server tính | `save()` luôn ghi đè `total`; field `editable=False` | `orders/models.py` |
| Số lượng và đơn giá > 0 | Validator + `full_clean()` trong `save()` + `CheckConstraint` ở DB | `orders/models.py` |
| Đơn mới là **Mới** | Tạo mới mà không phải Mới thì bị từ chối; form thêm mới không có ô trạng thái | `orders/models.py`, `orders/admin.py` |
| Mới → Đã giao hoặc Hủy | Bảng `ALLOWED_TRANSITIONS` | `orders/models.py` |
| Đã giao / Hủy thì khóa | `_check_status_rules()` đọc trạng thái **cũ từ DB** (không tin giá trị trong bộ nhớ) | `orders/models.py` |
| Báo cáo doanh thu theo ngày | Lọc Đã giao, nhóm theo ngày tạo, đếm đơn + cộng thành tiền | `orders/reports.py`, `orders/views.py` |

Luật trạng thái nằm trong `clean()` của model nên cả `save()` (shell, code) lẫn form Admin
đều đi qua cùng một chỗ, và Admin hiện lỗi đẹp thay vì lỗi 500.

## Giả định đã đặt

- **Số lượng** là số nguyên (không có 1,5 kg). **Đơn giá và thành tiền** dùng `Decimal` với 2 chữ số thập phân
  (không dùng `float` để tránh sai số tiền); đơn giá nhỏ nhất hợp lệ là 0,01.
- **Ngày tạo đơn** tính theo múi giờ Việt Nam (`Asia/Ho_Chi_Minh`). Đơn tạo lúc 00:30 sáng thuộc ngày hôm đó, không phải ngày hôm trước theo UTC.
- **Báo cáo:** ngày không có đơn Đã giao nào thì không có dòng. Lọc ngày là tùy chọn và bao gồm cả hai đầu mút.
- **Đơn Mới** vẫn sửa được (khách hàng, mặt hàng, số lượng, đơn giá); khi sửa, thành tiền được tính lại.
  Có thể vừa sửa vừa đổi trạng thái trong cùng một lần lưu.
- **Đơn đã chốt** (Đã giao/Hủy) chỉ xem được, không có nút Lưu; sửa hay đổi trạng thái đều bị từ chối.
- **Không cho xóa đơn** trong Admin (đề không nói tới, và xóa sẽ làm sai số liệu báo cáo).
- Đổi trạng thái qua form sửa đơn hoặc qua action hàng loạt "Đánh dấu Đã giao" / "Đánh dấu Hủy" trong danh sách.
  Action hàng loạt xử lý từng đơn; đơn nào không đổi được thì hiện lý do, các đơn còn lại vẫn đổi.

## Giới hạn đã biết / chưa làm

- Luật khóa trạng thái cài trong `save()`/`clean()`, nên `QuerySet.update()` và `bulk_update()` (không gọi `save()`)
  **đi vòng qua được**. Với ràng buộc số > 0 thì DB vẫn chặn; với khóa trạng thái thì chưa có ràng buộc ở DB (có thể
  thêm trigger). Quy ước của dự án: mọi thay đổi đơn hàng phải qua `save()`.
- Chưa xử lý hai người cùng sửa một đơn đồng thời (chưa dùng `select_for_update`).
- Chưa có API REST và chưa có phân quyền theo vai trò; chỉ dùng quyền mặc định của Django Admin.
- Báo cáo chưa có xuất file và chưa có phân trang.
- `SECRET_KEY` trong `settings.py` là khóa mặc định cho môi trường dev, **không dùng cho production**.
  Mật khẩu DB trong `docker-compose.yml` cũng chỉ để chạy thử trên máy cá nhân.

## Cấu trúc

```
minishop/            cấu hình project (settings, urls)
orders/
  models.py          Order: field, ràng buộc, thành tiền, máy trạng thái
  admin.py           màn hình Admin: khóa đơn đã chốt, action đổi trạng thái
  reports.py         revenue_by_day(): truy vấn báo cáo
  views.py           trang báo cáo (chỉ staff)
  templates/         trang báo cáo + nút trên danh sách đơn
  tests.py           33 test tự động
  migrations/        migration tạo bảng và ràng buộc
docker-compose.yml   MySQL 8.4
docker/mysql-init/   script cấp quyền tạo DB test
```

## Ảnh chụp màn hình

Chụp từ bản chạy thật trên MySQL với dữ liệu mẫu.

**1. Tạo đơn** – nhập khách hàng, mặt hàng, số lượng, đơn giá. Thành tiền và ngày tạo do server điền; trạng thái luôn là Mới.

![Tạo đơn](docs/screenshots/01-tao-don.png)

**2. Tạo thành công** – thành tiền được server tính: 12 × 85.000 = 1.020.000, trạng thái Mới.

![Tạo đơn thành công](docs/screenshots/02-tao-don-thanh-cong.png)

**3. Đổi trạng thái** – chọn đơn Mới, dùng action "Đánh dấu Đã giao" (hoặc "Đánh dấu Hủy").

![Đổi trạng thái](docs/screenshots/03-doi-trang-thai.png)

**4. Khóa đơn đã chốt** – chọn cùng lúc một đơn Mới và một đơn Đã giao rồi bấm "Đánh dấu Hủy": đơn Mới đổi được, đơn Đã giao bị từ chối kèm lý do.

![Đơn đã chốt không đổi được](docs/screenshots/04-khoa-don-da-chot.png)

**5. Đơn đã chốt chỉ xem** – không có nút Lưu.

![Đơn đã chốt chỉ xem](docs/screenshots/05-don-da-chot-chi-xem.png)

**6. Báo cáo doanh thu theo ngày** – mỗi ngày một dòng, chỉ tính đơn Đã giao.

![Báo cáo doanh thu](docs/screenshots/06-bao-cao-doanh-thu.png)
