# Hướng dẫn chạy test

Thư mục này chứa các file test của dự án, được tổ chức theo hai loại:

- `tests/unit` – unit test nhanh, không yêu cầu dịch vụ bên ngoài.
  - Ví dụ: `tests/unit/test_normalizer.py`
- `tests/integration` – script tích hợp/tiện ích có thể kết nối tới dịch vụ như PostgreSQL.
  - Ví dụ: `tests/integration/test_insert.py`, `tests/integration/test_query.py`

Cách chạy:

1. Cài đặt phụ thuộc cho phát triển (nếu bạn chưa có pytest):

```powershell
python -m pip install pytest
```

2. Chạy unit tests:

```powershell
Set-Location -Path 'e:\KLTN'
python -m pytest tests/unit -q
```

3. Chạy các script integration (những script này sẽ kết nối tới cơ sở dữ liệu cục bộ và có thể thay đổi dữ liệu). Chạy cẩn thận và chỉ dùng trong môi trường phát triển:

```powershell
Set-Location -Path 'e:\KLTN'
python tests/integration/test_insert.py
python tests/integration/test_query.py
```

Ghi chú:
- `tests/integration/*` là script tiện ích cho mục đích debug cục bộ. Không chạy chúng trong CI trừ khi bạn đã cấu hình một cơ sở dữ liệu test.
- Giữ các file test trong thư mục `tests/` để dễ quản lý và tích hợp với CI sau này.
