# Smart Home Mobile App

Ứng dụng quản lý hệ thống nhà thông minh, cho phép người dùng đăng ký và đăng nhập, theo dõi và điều khiển thiết bị, cấu hình lịch tự động hóa và quản lý camera. Ứng dụng di động giao tiếp với REST API của server; server lưu dữ liệu trong MariaDB và gửi/nhận thông điệp thiết bị qua MQTT.

## Công nghệ và phiên bản khuyến nghị

Các phiên bản dưới đây phù hợp với cấu hình hiện tại của dự án. Phiên bản package của backend và Flutter được khai báo trong `smart_home_server/package.json` và `smart_home_app/pubspec.yaml`; npm/pub sẽ cài các phiên bản tương thích theo những khai báo này.

| Công nghệ | Phiên bản khuyến nghị | Vai trò |
| --- | --- | --- |
| Node.js | 24.x LTS | Môi trường chạy backend JavaScript |
| npm | 11.x | Cài đặt và quản lý package Node.js |
| Flutter SDK | Bản ổn định có Dart 3.13 trở lên | Phát triển và chạy ứng dụng di động |
| Dart SDK | 3.13 trở lên (theo `pubspec.yaml`) | Ngôn ngữ của ứng dụng Flutter |
| MariaDB Server | 10.6 trở lên | Lưu tài khoản, thiết bị và cấu hình |
| MQTT broker | MQTT 3.1.1/5 tương thích với cấu hình broker | Trao đổi thông điệp với thiết bị IoT |

### Package chính

- **Backend:**
  - Express 5 `version 5.1.0` cung cấp REST API.
  - MariaDB driver `version 3.4.5` kết nối cơ sở dữ liệu.
  - MQTT.js `version 5.14.0` giao tiếp broker.
  - JWT `version 9.0.3` xác thực.
  - bcrypt `version 6.0.0` mã hóa mật khẩu.
  - Nodemailer `version 10.6.1` gửi email.
  - dotenv `version 16.6.1` nạp cấu hình.
  - CORS `version 2.8.5` xử lý truy cập khác nguồn.
  - Nodemon `version 3.1.10` tự khởi động lại server khi phát triển.
- **Ứng dụng:**
  - `http` `version 1.6.0` gọi API.
  - `provider` `version 6.1.5+1` quản lý trạng thái.
  - `flutter_inappwebview` `version 6.1.5` hiển thị nội dung web.
  - `video_player` `version 2.14.1` phát video.
  - `flutter_secure_storage` `version 11.2.0` lưu token an toàn.
  - `cupertino_icons` `version 1.0.8` cung cấp biểu tượng.
  - Công cụ phát triển: `flutter_test` và `flutter_lints` `version 6.0.0`.

## Yêu cầu trước khi chạy
- Tạo dự án Flutter app (Xem hướng dẫn).
- Cài các công cụ và phiên bản khuyến nghị ở trên. Kiểm tra cài đặt bằng `node --version`, `npm --version`, `flutter --version` và `dart --version`.
- Khởi động MariaDB và MQTT broker có thể truy cập được từ server.
- Trong Android Emulator, địa chỉ `10.0.2.2` trỏ về máy phát triển.

### Tạo project Flutter

Nếu muốn tạo một project Flutter riêng từ mã nguồn mobile hiện có, mở PowerShell tại thư mục gốc repository và tạo bộ khung Android. Cần đặt tên project là `smart_home_app` vì các tệp Dart đang import mã nội bộ bằng tiền tố `package:smart_home_app/...`:

```powershell
flutter create --platforms android --project-name smart_home_app smart_home_mobile
```

Sao chép mã nguồn và các tệp cấu hình cần thiết từ app hiện tại vào project mới:

```powershell
Copy-Item .\smart_home_app\lib .\smart_home_mobile\ -Recurse -Force
Copy-Item .\smart_home_app\pubspec.yaml .\smart_home_mobile\ -Force
Copy-Item .\smart_home_app\pubspec.lock .\smart_home_mobile\ -Force
Copy-Item .\smart_home_app\analysis_options.yaml .\smart_home_mobile\ -Force
Copy-Item .\smart_home_app\android\app\src\main\AndroidManifest.xml .\smart_home_mobile\android\app\src\main\AndroidManifest.xml -Force
```

Tệp manifest được sao chép để giữ cấu hình cho phép app truy cập HTTP trong môi trường phát triển.

Project này được tạo cho Android. Để chạy trên iOS, cần tạo và cấu hình nền tảng iOS trên macOS. 

## Chạy dự án

### 1. Chuẩn bị cơ sở dữ liệu

Tạo database và các bảng bằng script có sẵn:

```bash
mariadb -u root -p < smart_home_server/database.sql
```

### 2. Cấu hình và chạy backend

Mở terminal tại thư mục server:

```bash
cd smart_home_server
```

Tạo file .env cấu hình các thông tin MariaDB, MQTT, xác thực và email theo mẫu file env.example.

Lệnh khởi tạo server:

```bash
npm init -y
npm install express mariadb cors dotenv
npm install --save-dev nodemon 
```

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

## Cài dependency nhanh

Các lệnh cài package nằm trong [requirement.txt](requirement.txt). Backend và ứng dụng có bộ quản lý dependency riêng.
