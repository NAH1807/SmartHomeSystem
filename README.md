# Smart Home System

Ứng dụng quản lý hệ thống nhà thông minh, cho phép người dùng đăng ký và đăng nhập, theo dõi và điều khiển thiết bị, cấu hình lịch tự động hóa và quản lý camera. Ứng dụng di động giao tiếp với REST API của server; server lưu dữ liệu trong MariaDB và gửi/nhận thông điệp thiết bị qua MQTT.

## Công nghệ và phiên bản khuyến nghị

Các phiên bản dưới đây phù hợp với cấu hình hiện tại của dự án. Phiên bản package của backend và Flutter được khai báo trong `smart_home_server/package.json` và `smart_home_app/pubspec.yaml`; npm/pub sẽ cài các phiên bản tương thích theo những khai báo này.

| Công nghệ | Phiên bản khuyến nghị | Vai trò |
| --- | --- | --- |
| Node.js | 24.x LTS | Môi trường chạy backend JavaScript |
| npm | 11.x | Cài đặt và quản lý package Node.js |
| Flutter SDK | Bản ổn định có Dart 3.13 trở lên | Phát triển và chạy ứng dụng di động |
| Dart SDK | 3.13 trở lên | Ngôn ngữ của ứng dụng Flutter |
| MariaDB Server | 10.6 trở lên | Lưu tài khoản, thiết bị và cấu hình |
| MQTT broker | MQTT 3.1.1/5 tương thích với cấu hình broker | Trao đổi thông điệp với thiết bị IoT |

### Package chính

- **Backend:** Express 5 (`^5.1.0`) cung cấp REST API; MariaDB driver (`^3.4.5`) kết nối cơ sở dữ liệu; MQTT.js (`^5.14.0`) giao tiếp broker; JWT (`^9.0.3`) xác thực; bcrypt (`^6.0.0`) băm mật khẩu; Nodemailer (`^10.6.1`) gửi email; dotenv (`^16.6.1`) nạp cấu hình; CORS (`^2.8.5`) xử lý truy cập khác nguồn; Nodemon (`^3.1.10`) tự khởi động lại server khi phát triển.
- **Ứng dụng:** Flutter packages gồm `http` (`^1.6.0`) gọi API, `provider` (`^6.1.5+1`) quản lý trạng thái, `flutter_inappwebview` (`^6.1.5`) hiển thị nội dung web, `video_player` (`^2.14.1`) phát video, `flutter_secure_storage` (`^11.2.0`) lưu token an toàn và `cupertino_icons` (`^1.0.8`) cung cấp biểu tượng. Công cụ phát triển gồm `flutter_test` và `flutter_lints` (`^6.0.0`).

## Yêu cầu trước khi chạy

- Cài các công cụ và phiên bản khuyến nghị ở trên. Kiểm tra cài đặt bằng `node --version`, `npm --version`, `flutter --version` và `dart --version`.
- Khởi động MariaDB và một MQTT broker có thể truy cập được từ server.
- Trong Android Emulator, địa chỉ `10.0.2.2` trỏ về máy phát triển. API URL hiện được app đặt là `http://10.0.2.2:3000/api`.

## Chạy dự án

### 1. Chuẩn bị cơ sở dữ liệu

Tạo database và các bảng bằng script có sẵn:

```bash
mariadb -u root -p < smart_home_server/database.sql
```

Lệnh này tạo database `smart_home`. Có thể chạy script bằng một công cụ quản trị MariaDB nếu không dùng CLI.

### 2. Cấu hình và chạy backend

Mở terminal tại thư mục server:

```bash
cd smart_home_server
```

Tạo file cấu hình cục bộ từ mẫu rồi điền thông tin MariaDB, MQTT, xác thực và email:

```bash
Copy-Item .env.example .env
```

Trong `.env`, đặt `PORT` thành `3000` (hoặc cổng mong muốn), và điền `DB_HOST`, `DB_PORT`, `DB_USER`, `DB_PASSWORD`, `DB_NAME`, `MQTT_HOST`, `MQTT_PORT`, `MQTT_USERNAME`, `MQTT_PASSWORD` cùng `JWT_SECRET` để ký token. Đặt `DB_NAME=smart_home` nếu đã dùng script SQL phía trên. Để dùng chức năng gửi mã OTP qua email, cấu hình thêm `SMTP_HOST`, `SMTP_PORT`, `SMTP_SECURE`, `SMTP_USER`, `SMTP_PASS` và `SMTP_FROM` (tùy chọn).

Cài dependency từ lockfile và chạy server ở chế độ phát triển:

```bash
npm ci
npm run dev
```

Hoặc chạy chế độ thông thường bằng `npm start`. Mặc định server lắng nghe cổng `3000`.

### 3. Cài và chạy ứng dụng Flutter

Giữ server đang chạy, mở terminal khác tại thư mục ứng dụng:

```bash
cd smart_home_app
flutter pub get
flutter run
```

Chọn Android Emulator làm thiết bị chạy trong Flutter. Ứng dụng hiện gọi API qua `http://10.0.2.2:3000/api`, vì vậy cần bảo đảm emulator truy cập được server ở cổng `3000`. Để chạy trên thiết bị thật hoặc nền tảng khác, địa chỉ API cần trỏ tới địa chỉ mà thiết bị đó truy cập được.

## Cài dependency nhanh

Các lệnh cài package nằm trong [requirement.txt](requirement.txt). Backend và ứng dụng có bộ quản lý dependency riêng; không dùng `pip` cho dự án này.
