# Smart Home MQTT System

**Hướng dẫn cài đặt và chạy dự án**
### Quy trình tổng quát
  ------------------
  Cài công cụ → tạo môi trường Python → cấu hình mạng và broker → nạp
  firmware → chạy launcher → mở Training Studio và Simulation Studio.

  Mosquitto chuyển lệnh và trạng thái MQTT. ESP32-CAM gửi video HTTP trực
  tiếp đến Video Server. Có thể xem hình và truy vấn bản ghi qua API của
  Video Server. AI Server quan sát lưu lượng qua Wireshark. Xiaozhi Gateway
  chuyển lệnh từ Xiaozhi sang MQTT.

  Hướng dẫn áp dụng cho thư mục SmartHome_MQTT chứa Start_Servers.cmd, gồm
  Video Server, AI Server, hai Studio, Xiaozhi Gateway và firmware relay,
  quạt, ESP32-CAM, Xiaozhi.
## 1. Cài công cụ và mở thư mục bản nộp
  -----------------------------------
  - Python 3.13 bản Windows x64, dùng installer đầy đủ có pip.
    Có thể bật tùy chọn thêm Python vào PATH khi cài.
    https://www.python.org/downloads/windows/
  - Eclipse Mosquitto cho Windows x64, gồm mosquitto.exe và mosquitto_passwd.exe.
    https://mosquitto.org/download/
  - FFmpeg Windows x64. Chọn bản có cả ffmpeg.exe và ffprobe.exe. Thêm thư
    mục bin vào PATH hoặc ghi đường dẫn vào launcher ở mục 3.
    https://ffmpeg.org/download.html
  - Wireshark cùng Npcap cho AI Live. Chọn thư mục cài mặc định để có
    C:\Program Files\Wireshark\dumpcap.exe và tshark.exe. AI Server dùng
    hai đường dẫn này trực tiếp.
    https://www.wireshark.org/download.html
  - VS Code với extension PlatformIO IDE cho relay và quạt. Mở PlatformIO
    Terminal để dùng lệnh pio.
    https://docs.platformio.org/en/latest/integration/ide/vscode.html
  - Arduino IDE, gói esp32 by Espressif Systems và thư viện PubSubClient
    để nạp ESP32-CAM.
    https://docs.espressif.com/projects/arduino-esp32/en/latest/installing.html

  Giải nén bản nộp vào thư mục có quyền ghi. Mở PowerShell tại thư mục
  SmartHome_MQTT chứa Start_Servers.cmd. Chạy lệnh dưới đây để kiểm tra.

      Test-Path .\Start_Servers.cmd

  Kết quả cần là True. Các lệnh tiếp theo chạy tại thư mục này,
  trừ khi có chỉ dẫn riêng.
## 2. Tạo môi trường Python
  ------------------------
  Dùng đường dẫn đến Python 3.13 x64 trên máy. Ví dụ:

      $Python = "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe"
      & $Python -c "import struct, sys; print(sys.version); print(struct.calcsize('P') * 8)"

  Kết quả cần có Python 3.13 và 64 bit. Nếu cài ở vị trí khác,
  điền đường dẫn thực vào $Python. Mỗi ứng dụng có môi trường và nhóm gói riêng.

      & $Python -m venv .\security_ai\.studio-venv
      & .\security_ai\.studio-venv\Scripts\python.exe -m pip install -r .\security_ai\requirements.txt

      & $Python -m venv .\security_simulator\.venv
      & .\security_simulator\.venv\Scripts\python.exe -m pip install -r .\security_simulator\requirements.txt

      & $Python -m venv .\xiaozhi_gateway\.venv
      & .\xiaozhi_gateway\.venv\Scripts\python.exe -m pip install -r .\xiaozhi_gateway\requirements.txt

  Chạy từng nhóm và xử lý lỗi pip trước khi sang nhóm tiếp theo. Các lệnh
  gọi thẳng python.exe trong từng môi trường. Video Server dùng Python và
  các chương trình FFmpeg/FFprobe.
## 3. Cấu hình cho máy cài đặt
  --------------------------
### 3.1 Địa chỉ IP và cổng
  Chạy ipconfig để tìm IPv4 của card mạng nối tới thiết bị. Dùng IP LAN
  có thể truy cập từ các ESP32. Ví dụ một máy chạy cả broker và các server,
  IP Windows và IP ESP32-CAM là 192.168.1.252. Đổi các IP
  ví dụ và ai.interface theo máy thực tế trong system.network.json.

      {
        "mqtt": { "host": "", "port": 1883 },
        "video": { "host": "", "port": 8765 },
        "ai": {
          "host": "",
          "capture_host": "",
          "port": 8767,
          "interface": "Ethernet"
        },
        "xiaozhi": {
          "host": "",
          "metrics_port": 8768,
          "mqtt_broker": { "host": null, "port": null }
        },
        "camera_streams": {
          "ESP32-CAM-01": "http://192.168.1.252:81/stream"
        }
      }

  - video.host và ai.host là địa chỉ để client truy cập. Khi cần tách nơi
    lắng nghe, đặt thêm video.bind_host hoặc ai.bind_host tùy server.
    ai.capture_host là IP mà card mạng nhìn thấy của phía Video Server.
  - xiaozhi.mqtt_broker có thể ghi đè IP và cổng riêng cho Gateway.
    Mỗi giá trị null kế thừa giá trị tương ứng trong mqtt.
  - ESP32 lấy địa chỉ broker từ biến trong firmware. Nếu đổi broker, cập
    nhật cả MQTT_SERVER và MQTT_PORT khi nạp lại thiết bị.
  - Có thể để cấu hình mạng ở tệp riêng và đặt SMARTHOME_NETWORK_CONFIG
    thành đường dẫn tuyệt đối trong PowerShell trước khi mở launcher và UI.
  - Cổng 8766 dành cho Training Studio trên 127.0.0.1. Trong ví dụ này AI
    và metrics Xiaozhi cũng dùng loopback. Cho phép MQTT và Video Server
    qua Windows Firewall trong mạng nội bộ nếu thiết bị cần truy cập.

  Xem tên card mà AI Server nhận diện bằng lệnh sau. Điền đúng tên mô tả
  khớp duy nhất hoặc mã định danh card vào ai.interface.

      & 'C:\Program Files\Wireshark\dumpcap.exe' -D
### 3.2 Đường dẫn launcher và lưu bản ghi
  Trong servers.launch.json, kiểm tra các giá trị bên dưới. Đường dẫn
  tương đối của launcher tính từ thư mục SmartHome_MQTT.

  - video.python trỏ đến Python 3.13 đã cài. Nếu cài theo đường dẫn mặc
    định của installer, giữ giá trị đi kèm.
  - video.path_entries là mảng các thư mục chứa FFmpeg, ví dụ
    ["C:/ffmpeg/bin"]. Dùng [] nếu ffmpeg và ffprobe đã có trên PATH.
  - ai.python dùng "security_ai/.studio-venv/Scripts/python.exe" để AI
    Server có các gói đã cài ở mục 2, bao gồm psutil.
  - ai.config dùng "security_ai/config/xgboost_cic38_6300589c_live.json"
    để chạy model trong kho. Giữ đường dẫn Python của worker trong tệp
    model trỏ đến security_ai/.studio-venv/Scripts/python.exe.
  - network_config dùng "system.network.json" khi dùng tệp mặc định.

  Trong recording_service/config.json, đặt storage_dir thành "storage"
  để ghi vào recording_service/storage hoặc dùng đường dẫn tuyệt đối đến
  thư mục có quyền ghi trên ổ đĩa còn đủ trống. Có thể dùng dấu / trong
  đường dẫn Windows để dễ viết JSON. Với lần cài mới, đặt metadata_db thành
  tên tệp SQLite mới, ví dụ "footage.local.sqlite3". Giữ camera_id trùng
  khóa trong camera_streams. Chỉnh độ dài mỗi đoạn bằng segment_seconds.
  Khi cleanup_enabled bật, Video Server dọn bản ghi theo max_storage_gib
  và cleanup_target_gib.
## 4. Cấu hình và chạy broker MQTT
  -------------------------------
  Dùng ba tệp đi kèm trong thư mục SmartHome_MQTT.

  - mosquitto.conf là cấu hình broker cần chỉnh theo máy cài.
  - password.txt chứa mật khẩu đã băm của các tài khoản MQTT.
  - acl.conf quy định quyền đọc và ghi topic của từng tài khoản.
### 4.1 Sửa mosquitto.conf
  Mở PowerShell ở thư mục SmartHome_MQTT. Tạo thư mục chứa dữ liệu broker,
  in đường dẫn thực của ba tệp và mở mosquitto.conf để chỉnh.

      $Mosq = 'C:\Program Files\mosquitto'
      $BrokerDir = Join-Path $env:LOCALAPPDATA 'SmartHomeRuntime\mosquitto'
      New-Item -ItemType Directory -Force -Path $BrokerDir | Out-Null
      Resolve-Path -LiteralPath '.\mosquitto.conf', '.\password.txt', '.\acl.conf' | ForEach-Object { $_.Path.Replace('\', '/') }
      $BrokerDir.Replace('\', '/') + '/'
      notepad .\mosquitto.conf

  Tìm các dòng đang có hiệu lực ở cuối tệp và sửa tại chỗ theo ví dụ.
  Thay đường dẫn ví dụ bằng đường dẫn vừa in. Có thể dùng dấu / trong
  đường dẫn trên Windows.

      listener 1883 0.0.0.0
      allow_anonymous false
      password_file C:/SmartHome/SmartHome_MQTT/password.txt
      acl_file C:/SmartHome/SmartHome_MQTT/acl.conf
      persistence true
      persistence_location C:/Users/TEN_WINDOWS/AppData/Local/SmartHomeRuntime/mosquitto/
      log_dest stdout

  - listener dùng cổng trùng mqtt.port trong system.network.json.
    0.0.0.0 lắng nghe trên các card IPv4. Để chỉ lắng nghe trên một card,
    thay bằng IP LAN của máy chạy broker.
  - password_file và acl_file trỏ đến hai tệp đi kèm bản nộp.
    allow_anonymous false yêu cầu client xác thực theo password.txt.
  - persistence_location trỏ đến thư mục dữ liệu có quyền ghi và kết
    thúc bằng dấu /. Mosquitto lưu mosquitto.db trong thư mục này.
  - Đổi dòng log_dest file có sẵn thành log_dest stdout để xem log trong
    cửa sổ PowerShell. Lưu mosquitto.conf sau khi sửa.

  Dùng thông tin đăng nhập tương ứng với bộ cài khi cấu hình ESP32 và
  Gateway. Nếu cần đặt lại mật khẩu của một tài khoản, ví dụ xiaozhi_gateway,
  chạy lệnh dưới đây và cập nhật mật khẩu ở client tương ứng.

      & "$Mosq\mosquitto_passwd.exe" .\password.txt xiaozhi_gateway

  Lệnh này cập nhật tài khoản trong tệp có sẵn. Tham số -c tạo lại cả tệp
  mật khẩu và chỉ dùng khi khởi tạo một tệp mới.
### 4.2 Khởi động và kiểm tra
  Nếu một service Mosquitto khác đã dùng cùng cổng, dừng đúng service đó
  trước khi chạy broker theo cách bên dưới. Đổi $Mosq nếu cài Mosquitto ở
  thư mục khác. Chạy broker với mosquitto.conf đi kèm đã chỉnh và giữ cửa
  sổ này mở.

      $MosqConf = (Resolve-Path -LiteralPath .\mosquitto.conf).Path
      & "$Mosq\mosquitto.exe" -c $MosqConf -v

  Từ PowerShell khác tại thư mục SmartHome_MQTT, kiểm tra cổng TCP của
  broker theo cấu hình mạng đang dùng.

      $NetworkFile = if ($env:SMARTHOME_NETWORK_CONFIG) { $env:SMARTHOME_NETWORK_CONFIG } else { '.\system.network.json' }
      $Network = Get-Content -LiteralPath $NetworkFile -Raw | ConvertFrom-Json
      Test-NetConnection -ComputerName $Network.mqtt.host -Port $Network.mqtt.port

  Giữ cổng MQTT 1883 trong mạng nội bộ tin cậy. Cấu hình mẫu dùng MQTT
  qua TCP thường với mật khẩu và ACL để kiểm soát quyền truy cập.
  Tài liệu Mosquitto — https://mosquitto.org/man/mosquitto-conf-5.html
  Tài liệu mật khẩu — https://mosquitto.org/man/mosquitto_passwd-1.html
## 5. Chuẩn bị thiết bị
  ---------------------
  Nếu đã có thiết bị được nạp đúng firmware và kết nối được broker mới,
  có thể vào thẳng bước kiểm tra trạng thái ở mục 7. Khi build firmware
  cho lần cài mới, điền SSID, mật khẩu Wi-Fi và thông tin đúng cho tài
  khoản MQTT của thiết bị. Giữ bí mật mạng trong bản cài của bạn.
### 5.1 ESP32 relay và ESP32 quạt
  - platformio_relay/src/main.cpp dùng tài khoản esp32_relay01.
  - platformio_fan/src/main.cpp dùng tài khoản esp32_fan01.
  - Điền WIFI_SSID, WIFI_PASSWORD, MQTT_SERVER, MQTT_PORT,
    MQTT_USERNAME và MQTT_PASSWORD trong bản cài firmware.
  - platformio_relay/platformio.ini và platformio_fan/platformio.ini đều
    dùng target esp32dev. Xác định đúng COM của từng board trong Device
    Manager hoặc bằng pio device list.
  - Relay có chân điều khiển kênh 1–4 lần lượt GPIO21, 22, 23, 19.
    PIR 01–04 lần lượt GPIO16, 17, 25, 26. Quạt dùng L298N kênh B với ENB,
    IN3, IN4 lần lượt GPIO25, 26, 27, DHT11 GPIO4 và PIR GPIO22. Đối chiếu
    kết nối trên phần cứng trước khi cấp nguồn cho tải.

  Trong PlatformIO Terminal, chạy từ thư mục SmartHome_MQTT. Thay <COM> bằng cổng của relay và quạt.

      pio device list
      pio run -d .\platformio_relay
      pio run -d .\platformio_relay -t upload --upload-port <COM>
      pio run -d .\platformio_fan
      pio run -d .\platformio_fan -t upload --upload-port <COM>
      pio device monitor --port COM3 --baud 115200

  Serial Monitor dùng 115200 baud cho hai board. Xem thông báo nối Wi-Fi,
  MQTT và device ID. Đóng Serial Monitor trước khi nạp lại cùng cổng COM.
### 5.2 ESP32-CAM
  - Mở camera_mqtt/camera_mqtt_vga30/camera_mqtt_vga30.ino trong Arduino
    IDE. Pinout trong sketch là loại AI Thinker ESP32-CAM. Chọn board
    tương ứng, cổng COM và giữ header mqtt_secrets.h cùng sketch.
  - Điền WIFI_SSID, WIFI_PASSWORD, MQTT_SERVER và MQTT_PORT trong sketch.
    Đặt MQTT_USERNAME và MQTT_PASSWORD trong mqtt_secrets.h cho tài khoản
    esp32_cam01.
  - Với board dùng USB–UART rời, thực hiện chế độ nạp theo hướng dẫn board
    rồi trở về chế độ chạy sau khi upload. Mở Serial Monitor 115200 để
    lấy IPv4 Wi-Fi. Dùng địa chỉ đó trong camera_streams cho ESP32-CAM-01.
  - Khi cần xác nhận lần đầu, mở http://IP_CAMERA:81/stream từ máy Windows
    rồi đóng trang trước khi Video Server khai thác luồng. Khi vận hành,
    xem video từ Video Server theo mục 7.
### 5.3 Thiết bị giọng nói Xiaozhi
  Thiết bị đã có firmware phù hợp chỉ cần kết nối Wi-Fi và ghép với tài
  khoản trợ lý trên máy chủ Xiaozhi. Kho có xiaozhi_firmware/merged-binary.bin
  dành cho ESP32-S3 với bảng phân vùng cần flash 16 MiB. Đối chiếu đúng model
  board, màn hình, mạch âm thanh và flash trước khi dùng image này. Khi
  model board chưa xác định, lấy firmware phù hợp từ nhà cung cấp hoặc
  bản phát hành Xiaozhi tương ứng với board.

  Nếu dùng đúng board cho image đi kèm, có thể kiểm tra chip và flash bằng
  esptool 5, sao lưu cấu hình thiết bị, rồi nạp từ offset 0x0. Thay COM5
  bằng cổng của thiết bị Xiaozhi.

      & $Python -m venv "$env:LOCALAPPDATA\SmartHomeRuntime\esptool-venv"
      $EspPython = "$env:LOCALAPPDATA\SmartHomeRuntime\esptool-venv\Scripts\python.exe"
      & $EspPython -m pip install 'esptool>=5,<6'
      & $EspPython -m esptool --chip esp32s3 --port COM5 flash-id
      & $EspPython -m esptool --chip esp32s3 --port COM5 write-flash 0x0 .\xiaozhi_firmware\merged-binary.bin

  Espressif — https://docs.espressif.com/projects/esptool/en/latest/esp32s3/esptool/basic-commands.html
  Xiaozhi firmware — https://github.com/78/xiaozhi-esp32/releases
## 6. Cấu hình Xiaozhi Gateway
  ---------------------------
  Trong trang quản trị của trợ lý Xiaozhi đã ghép thiết bị, lấy WebSocket
  MCP endpoint của trợ lý. Endpoint bắt đầu bằng wss:// và chứa thông tin
  xác thực. Gateway cần Internet để kết nối đến máy chủ Xiaozhi.

  Tạo tệp cấu hình riêng xiaozhi_gateway/start.local.txt trong cùng thư mục
  với mcp_config.json và .venv, dùng định dạng gán biến PowerShell sau.
  Thay các giá trị giữ chỗ bằng thông tin của bản cài.

      $env:MQTT_USER = 'xiaozhi_gateway'
      $env:MQTT_PASSWORD = 'MAT_KHAU_MQTT_CUA_GATEWAY'
      $env:STATUS_MAX_AGE = '90'
      $env:MCP_ENDPOINT = 'wss://DIA_CHI_MCP_DO_XIAOZHI_CAP'

  Đặt xiaozhi.start_command trong servers.launch.json thành
  "xiaozhi_gateway/start.local.txt" và giữ xiaozhi.server là "smarthome".
  Launcher đọc bốn dòng gán trên và lấy địa chỉ broker theo
  system.network.json. xiaozhi_gateway/mcp_config.json khai báo smarthome
  chạy server.py qua stdio. Giữ tệp bí mật cục bộ ngoài commit. Khi chưa có tài khoản
  Xiaozhi, lưu bản sao servers.no-xiaozhi.json với hai mục video và ai
  cùng các thiết lập chung của launcher, rồi chạy lệnh dưới đây.

      .\Start_Servers.cmd --config .\servers.no-xiaozhi.json

  Tham khảo cầu nối MCP — https://pypi.org/project/mcp2xiaozhi/
## 7. Chạy các server và kiểm tra thiết bị
  ---------------------------------------
  Khi broker đã chạy và đường dẫn đã cấu hình xong, mở PowerShell tại
  SmartHome_MQTT và chạy.

      .\Start_Servers.cmd --check
      .\Start_Servers.cmd

  --check kiểm tra cấu hình launcher và FFmpeg/FFprobe. Lệnh thứ hai mở
  các cửa sổ Video Server, AI Server và Xiaozhi Gateway. Một instance đang
  trả health hợp lệ được dùng lại. Xem log khởi động trong thư mục sau.

      explorer "$env:LOCALAPPDATA\SmartHomeAI\ServerLogs"

  Kiểm tra các endpoint. Thay IP/cổng ví dụ bằng giá trị theo mục 3.

      Invoke-RestMethod 'http://192.168.1.1:8765/health'
      Invoke-RestMethod 'http://127.0.0.1:8767/health'
      Invoke-RestMethod 'http://127.0.0.1:8768/health'

  - Video Server trả trạng thái dịch vụ và camera. Kiểm tra ffmpeg_available,
    camera đã có hình và dung lượng lưu trữ. Chờ đủ segment_seconds để có
    đoạn ghi hoàn chỉnh trước khi kiểm tra lịch sử. Log ghi hình nằm trong
    recording_service/logs.
  - AI Server cần báo worker READY và capture ACTIVE hoặc
    WAITING_FOR_TRAFFIC. Để xem dự đoán, cần lưu lượng thật qua card đã chọn
    và đủ gói cho cửa sổ của từng luồng.
  - Gateway cần hiện WebSocket connected hoặc connected=true trong health.
    Nếu health báo degraded, kiểm tra endpoint MCP, tài khoản và kết nối
    Internet. WebSocket connected là trạng thái cầu nối. Thử đọc trạng
    thái relay hoặc quạt từ Xiaozhi để kiểm tra cả nhánh MQTT.

  Kiểm tra log Serial của ESP32-RELAY-01, ESP32-FAN-01 và ESP32-CAM-01
  để xác nhận từng thiết bị kết nối Wi-Fi và MQTT. Dùng Xiaozhi đọc trạng
  thái relay/quạt và kiểm tra điều khiển ở điều kiện tải an toàn. Các lệnh
  cấu hình lịch hoặc PIR yêu cầu profile MQTT đã được thiết bị áp dụng
  và trùng phiên bản thiết bị đang báo.

  Xem camera live qua Video Server. Thay $VideoUrl theo cấu hình mạng.

      $VideoUrl = 'http://192.168.1.1:8765'
      $Body = @{ camera_id = 'ESP32-CAM-01' } | ConvertTo-Json
      $Live = Invoke-RestMethod -Method Post -Uri "$VideoUrl/api/live-sessions" -ContentType 'application/json' -Body $Body
      Start-Process "$VideoUrl$($Live.stream_url)"

  Sau khi đóng tab xem live, kết thúc phiên xem bằng lệnh dưới đây.

      Invoke-RestMethod -Method Delete -Uri "$VideoUrl/api/live-sessions/$($Live.session_id)"

  Để liệt kê đoạn ghi của ngày hiện tại theo múi giờ máy xem, chạy.

      $Day = Get-Date -Format 'yyyy-MM-dd'
      $Offset = [int]([DateTimeOffset]::Now.Offset.TotalMinutes)
      $Footage = Invoke-RestMethod "$VideoUrl/api/footage?camera_id=ESP32-CAM-01&date=$Day&utc_offset_minutes=$Offset"
      $Footage.segments | Select-Object recording_id, status, file_exists

  Dùng recording_id của đoạn có status complete và file_exists True để
  mở http://IP_VIDEO:8765/api/recordings/RECORDING_ID/file trong trình duyệt.
## 8. Chạy Training Studio và Simulation Studio
  --------------------------------------------
### 8.1 Training Studio
      .\security_ai\Start_Training_Studio.cmd

  Mở http://127.0.0.1:8766/ nếu trình duyệt chưa mở. Chọn CIC_38 hoặc
  CIC_39 dưới Dataset đã lưu. Kho đã có manifest, preprocessing và các
  tệp Train, Validation, Test của hai bộ, nên có thể dùng trực tiếp.
  Training Studio chạy độc lập với broker và các thiết bị.

  Ở mục Huấn luyện, chọn XGBOOST và QUICK_EXPERIMENT để thử nhanh hoặc
  FULL_TRAINING để chạy đầy đủ. Xem tham số và kết quả trong lượt chạy.
  Số Validation dùng để chọn cấu hình. Xem kết quả Test ở phần đánh giá
  Test. Lượt chạy, report.json và model.joblib được lưu trong
  security_ai/train theo dataset. Model Live đi kèm có run ID bắt đầu
  bằng 6300589c và sẵn sàng để dùng lần đầu. Huấn luyện lại là tùy chọn.
  Để dùng lượt chạy khác trong Live và Demo, dùng model XGBoost khớp thứ
  tự 38 đặc trưng và mapping nhãn trong cấu hình mặc định. Đặt run_id,
  artifact và sha256 của lượt chạy trong tệp JSON mà ai.config trỏ tới.
  Giữ report.json cạnh model.joblib và trỏ cic38_dataset tới đúng bộ dữ
  liệu đã chuẩn bị.
  Khởi động lại AI Server rồi kiểm tra model bằng --diagnose ở mục 8.2.

  Khi cần tự chuẩn bị dữ liệu, tải CSV CICIoT2023 từ UNB và giải nén vào
  thư mục nguồn riêng. Ví dụ sau tạo CIC_38 và CIC_39 ở hai thư mục mới.
  Tham số --work mở Studio tại bộ dữ liệu vừa tạo.

      & .\security_ai\.studio-venv\Scripts\python.exe -X utf8 -B -m security_ai.dataset.prepare_dataset --source 'D:\CIC-IoT-2023' --output 'D:\CIC-prepared\CIC_38'
      & .\security_ai\.studio-venv\Scripts\python.exe -X utf8 -B -m security_ai.dataset.prepare_dataset_full --baseline 'D:\CIC-prepared\CIC_38' --output 'D:\CIC-prepared\CIC_39'
      .\security_ai\Start_Training_Studio.cmd --work 'D:\CIC-prepared\CIC_38'

  Nguồn dữ liệu — https://www.unb.ca/cic/datasets/iotdataset-2023.html
### 8.2 Simulation Studio
      .\security_simulator\Start_Simulation_Studio.cmd

  - Live đọc dự đoán của AI Server. Dùng cùng tài khoản Windows với AI Server
    để Studio đọc token tự sinh trong LocalAppData. Kiểm tra model và worker
    ở phần Live. WAITING_FOR_WINDOW cho biết luồng đang chờ đủ gói phù hợp.
  - Demo chạy dự đoán offline bằng model CIC_38 trong launcher. Chọn
    Benign.csv, DoS.csv và DDoS.csv trong security_ai/demo/output, rồi nhấn
    Chạy dự đoán. CSV chỉ chứa các đặc trưng và đã được tiền xử lý. Demo
    hiển thị số dự đoán và điểm, còn kết quả Validation/Test ở Training Studio.
  - Phần hiệu năng hiển thị thời gian dự đoán, CPU, RAM và lưu lượng theo phạm
    vi được chọn. Chế độ Live CIC_38 hiện dùng để quan sát và chấm điểm.
  - Nếu cần tạo bộ CSV mẫu mới từ Test của CIC_38, chạy lệnh dưới đây. Lệnh
    cập nhật ba CSV mẫu trong thư mục output.

      .\security_ai\demo\Generate_Demo.cmd --rows-per-label 1000 --seed 7

  Chẩn đoán model, dịch vụ và API Live khi Studio báo lỗi.

      .\security_simulator\Start_Simulation_Studio.cmd --diagnose
## 9. Khắc phục lỗi và dừng hệ thống
  --------------------------------
  - ffmpeg not found hoặc ffprobe not found. Kiểm tra video.path_entries,
    ffmpeg_path và ffprobe_path. Nếu dùng PATH, mở PowerShell mới sau khi
    cập nhật PATH rồi chạy lại --check.
  - Unsupported 16-Bit Application hoặc lỗi DLL Win32 trong một venv.
    Kiểm tra Python 3.13 x64. Dừng chương trình dùng venv, đổi tên thư mục
    venv cũ để sao lưu rồi tạo và cài lại theo mục 2. Tạo venv trên chính
    máy cài đặt để đường dẫn Python và các thư viện khớp.
  - Không bind được cổng. So sánh IP đang gán cho card với system.network.json.
    Dùng Get-NetTCPConnection -State Listen để xác định cổng đang có tiến
    trình lắng nghe. Khi đổi cổng, cập nhật cấu hình của các client liên quan.
  - Gateway KeyError MQTT_USER hoặc báo thiếu biến. Chạy qua launcher để
    launcher cấp cấu hình từ xiaozhi.start_command. Kiểm tra MQTT_USER,
    MQTT_PASSWORD, STATUS_MAX_AGE, MCP_ENDPOINT trong tệp cục bộ.
  - Broker từ chối đăng nhập hoặc thiết bị không hiện. Kiểm tra thông tin
    đăng nhập, ACL, IP broker trong firmware, log Serial và log Mosquitto.
    Cấu hình dùng một tài khoản riêng cho từng thiết bị.
  - Camera health có lỗi hoặc chưa có bản ghi. Kiểm tra URL :81/stream,
    camera_id, quyền ghi thư mục storage, dung lượng và log Video Server.
  - AI không bắt được gói. Kiểm tra Npcap, quyền bắt gói và tên card qua
    dumpcap -D. Đảm bảo card nhìn thấy lưu lượng tới broker và Video Server.
  - Model artifact không tìm thấy hoặc hash sai. Đối chiếu ai.config,
    artifact và sha256. Dùng model và report.json cùng lượt chạy trong
    security_ai/train, cùng bộ đặc trưng CIC_38 cho Live và Demo mặc định.

  Để dừng hệ thống, đóng các giao diện rồi nhấn Ctrl+C trong từng cửa sổ
  Xiaozhi Gateway, AI Server, Video Server và cuối cùng là broker. Nếu đang
  dùng Training Studio, dừng công việc huấn luyện trước khi đóng cửa sổ.

# Smart Home Mobile App

  Ứng dụng quản lý hệ thống nhà thông minh, cho phép người dùng đăng ký và đăng nhập, theo dõi và điều khiển thiết bị, cấu hình lịch tự động hóa và quản lý camera. Ứng dụng di động giao tiếp với REST API của server; server lưu dữ liệu trong MariaDB và gửi/nhận thông điệp thiết bị qua MQTT.
### 1. Công nghệ và phiên bản khuyến nghị
  Các phiên bản dưới đây phù hợp với cấu hình hiện tại của dự án. Phiên bản package của backend và Flutter được khai báo trong `smart_home_server/package.json` và `smart_home_app/pubspec.yaml`; npm/pub sẽ cài các phiên bản tương thích theo những khai báo này.

  | Công nghệ | Phiên bản khuyến nghị | Vai trò |
  | --- | --- | --- |
  | Node.js | 24.x LTS | Môi trường chạy backend JavaScript |
  | npm | 11.x | Cài đặt và quản lý package Node.js |
  | Flutter SDK | Bản ổn định có Dart 3.13 trở lên | Phát triển và chạy ứng dụng di động |
  | Dart SDK | 3.13 trở lên (theo `pubspec.yaml`) | Ngôn ngữ của ứng dụng Flutter |
  | MariaDB Server | 10.6 trở lên | Lưu tài khoản, thiết bị và cấu hình |
  | MQTT broker | MQTT 3.1.1/5 tương thích với cấu hình broker | Trao đổi thông điệp với thiết bị IoT |
### 2. Package chính
  - Backend:
      Express 5 `version 5.1.0` cung cấp REST API.
      MariaDB driver `version 3.4.5` kết nối cơ sở dữ liệu.
      MQTT.js `version 5.14.0` giao tiếp broker.
      JWT `version 9.0.3` xác thực.
      bcrypt `version 6.0.0` mã hóa mật khẩu.
      Nodemailer `version 10.6.1` gửi email.
      dotenv `version 16.6.1` nạp cấu hình.
      CORS `version 2.8.5` xử lý truy cập khác nguồn.
      Nodemon `version 3.1.10` tự khởi động lại server khi phát triển.
  - Ứng dụng:
      `http` `version 1.6.0` gọi API.
      `provider` `version 6.1.5+1` quản lý trạng thái.
      `flutter_inappwebview` `version 6.1.5` hiển thị nội dung web.
      `video_player` `version 2.14.1` phát video.
      `flutter_secure_storage` `version 11.2.0` lưu token an toàn.
      `cupertino_icons` `version 1.0.8` cung cấp biểu tượng.
      -Công cụ phát triển: `flutter_test` và `flutter_lints` `version 6.0.0`.
### 3. Yêu cầu trước khi chạy
    - Cài các công cụ và phiên bản khuyến nghị ở trên. Kiểm tra cài đặt bằng `node --version`, `npm --version`, `flutter --version` và `dart --version`.
    - Khởi động MariaDB và MQTT broker có thể truy cập được từ server.
    - Trong Android Emulator, địa chỉ `10.0.2.2` trỏ về máy phát triển.

    - Tạo project Flutter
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
### 4. Chạy dự án
### 4.1 Chuẩn bị cơ sở dữ liệu
    Tạo database và các bảng bằng script có sẵn:

    ```bash
    mariadb -u root -p < smart_home_server/database.sql
    ```
### 4.2 Cấu hình và chạy backend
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
### 4.3 Cài và chạy ứng dụng Flutter
    Giữ server đang chạy, mở terminal khác tại thư mục ứng dụng:

    ```bash
    cd smart_home_app
    flutter pub get
    flutter run
    ```

    - Cài dependency nhanh

    Các lệnh cài package nằm trong [requirement.txt](requirement.txt). Backend và ứng dụng có bộ quản lý dependency riêng.
