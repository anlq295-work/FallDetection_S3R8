# FallDetection S3R8 – Sơ đồ nối chân

## Pinout theo firmware hiện tại

| Thiết bị | ESP32-S3 | Ghi chú |
|---|---:|---|
| PIR AM312 OUT | GPIO4 | VCC 3.3V, GND chung |
| Buzzer module IN | GPIO5 | Dùng transistor/MOSFET, không kéo tải trực tiếp từ GPIO |
| WS2812B DIN | GPIO6 | LED cấp 5V riêng, GND LED nối chung GND ESP32 |
| VL53L1X SDA | GPIO8 | I2C, mức logic 3.3V |
| VL53L1X SCL | GPIO9 | I2C, mức logic 3.3V |
| LD2410B TX | GPIO18 / Serial2 RX | TX radar → RX ESP32 |
| LD2410B RX | GPIO17 / Serial2 TX | RX radar ← TX ESP32 |
| Module touch OUT | GPIO7 | Active HIGH; VCC 3.3V, GND chung |
| Đo áp Pin 4S (`VBAT_ADC`) | GPIO1 (ADC1_CH0) | Cầu phân áp `R12 = 100kΩ 1%` / `R13 = 20kΩ 1%` (tỷ lệ `1/6`: `16.8V → 2.80V`), lọc `C16 = 100nF` + Zener `D6 = 3.3V` |
| USB Native (Flash / JTAG) | GPIO19 (D-), GPIO20 (D+) | Cổng USB Type-C `J2` (qua trở nối tiếp `R9/R10 = 22Ω`) |

## Kiến trúc Nguồn Auto-UPS 4S & Sạc Type-C Hàn Trực Tiếp trên PCB

```text
[Cáp USB Type-C 5V/3A] ──► Cổng Type-C trên module sạc CN3304 4S1A (18x39mm, đặt sát mép trên PCB)
                             ├──► J11 (VIN / GND) ──► /+5V_DC_IN ──┬──► Diode D4 (SS54) ──► Rail +5V hệ thống
                             │                                     └──► Cực Gate P-MOSFET Q1 (AO3401A) [Ngắt xả pin khi có 5V]
                             └──► J12 (BAT+ / GND) ──► /+VBAT_4S ◄──► Domino J10 (Pin 4S 14.8V-16.8V có BMS)
                                                           │
                                                           └──► Tụ C15 (100uF/25V) ──► J13 (IN+/IN-) [Module Buck 5V 3A 18x13mm]
                                                                                          │
                                                           Rail +5V ◄── Diode D5 (SS54) ◄── Q1 (AO3401A) ◄── J14 (VO+/VO-)
```

- **Chế độ cắm sạc (qua cổng Type-C của module CN3304 ở mép trên bo)**:
  - Nguồn 5V từ cổng Type-C của CN3304 vừa cấp cho mạch Boost sạc khối pin 4S qua `J12` (`16.8V / 1A`), vừa xuất qua 2 pad góc trên `J11` (`/+5V_DC_IN`) đi qua diode Schottky `D4` để nuôi trực tiếp toàn bộ hệ thống (`+5V` và `U2 AMS1117-3.3`).
  - Đồng thời `/+5V_DC_IN` đẩy cực Gate của P-MOSFET `Q1 (AO3401A)` lên mức cao, khóa hoàn toàn nhánh xả từ module `Buck 5V 3A (J14)`, giúp pin 4S không bị vừa sạc vừa xả.
- **Chế độ mất điện / rút cáp sạc (Auto-UPS 0ms)**:
  - Khi rút cáp Type-C khỏi module CN3304, `/+5V_DC_IN` về `0V` qua trở xả `R14 (10kΩ)`, P-MOSFET `Q1` tự động dẫn bão hòa, chuyển sang lấy nguồn 5V từ module `Buck 5V 3A (J13 → J14)` nuôi hệ thống liên tục không gián đoạn.
- **Lưu ý bắt buộc khi lắp ráp**:
  1. **Chỉnh áp module Buck 5V 3A (`18×13 mm`) trước khi hàn xuống `J13/J14`**: Cấp áp `15V–16V` rời bên ngoài và chỉnh biến trở (hoặc hàn cầu jump `5V` mặt dưới module Buck) để đo xác nhận áp ra chuẩn **`5.0V – 5.1V`** trước khi hàn cố định lên PCB.
  2. Không cấp nguồn ngoài vào chân `3V3`.
  3. WS2812B 24 bóng có tụ đệm `C4 (470µF/16V)` sát header `J8` và đầu vào `+5V` có tụ chính `C1 (1000µF/16V)`; nên dùng củ sạc USB `5V / 3A` khi vừa sạc pin vừa chạy toàn tải.

## Vì sao USB-UART chạy nhưng nguồn ngoài mất BLE?

Khả năng cao là nguồn ngoài bị sụt áp khi LED/cảm biến khởi động, bị thiếu GND chung, hoặc cấp nhầm chân nguồn. Cũng cần kiểm tra GPIO0 không bị kéo xuống LOW vì ESP32 sẽ vào chế độ nạp firmware thay vì chạy chương trình.

Khi thử lại, đo đồng thời tại chân 5V và 3V3 trong 1–2 giây đầu. Nếu đường 3V3 tụt dưới khoảng 3.1V, hãy đổi nguồn 5V khỏe hơn và giảm tải LED lúc khởi động.
