# Dữ liệu demo CIC

Chạy `Generate_Demo.cmd` để lấy ngẫu nhiên 1.000 dòng mỗi nhãn từ tập Test của CIC_38. Mỗi lần chạy mặc định sinh seed mới và in seed ra màn hình. Script lưu `Benign.csv`, `DoS.csv` và `DDoS.csv` trong `output/`.

Từ thư mục dự án, có thể chỉnh số mẫu, dùng lại seed để tạo đúng bộ mẫu hoặc chọn tập Test của CIC_39 bằng PowerShell.

```powershell
.\security_ai\demo\Generate_Demo.cmd --rows-per-label 200 --seed 7
.\security_ai\demo\Generate_Demo.cmd --test .\security_ai\dataset\processed\CIC_39\test.parquet
```

Script kiểm tra SHA-256 của tập Test qua `manifest.json` đặt cùng thư mục với file Parquet. Mỗi CSV chỉ chứa các cột đặc trưng theo đúng thứ tự trong manifest. Script dùng nhãn của tập Test để chia mẫu vào ba file. CIC_38 và CIC_39 đã chuẩn hóa ở bước chuẩn bị dataset, vì vậy model dùng trực tiếp các giá trị đã lưu.

Các dòng được lấy mẫu không hoàn lại từ Test và giữ nguyên giá trị đặc trưng. Đây là dữ liệu trình diễn dự đoán offline trên các mẫu Test đã có. Mỗi lần chạy cập nhật ba CSV trong `output/`.
