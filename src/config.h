#ifndef CONFIG_H
#define CONFIG_H

#include <Arduino.h>

// Phiên bản Firmware hệ thống
#define FIRMWARE_VERSION            "pre-release1.4.0"

// =========================================================================
// 1. PINOUT AN TOÀN CHO ESP32-S3R8 & CẤU HÌNH CẢM BIẾN
// (LƯU Ý CỰC KỲ QUAN TRỌNG: TRÁNH TUYỆT ĐỐI CÁC CHÂN TỪ GPIO 33 ĐẾN 37 VÌ DÀNH CHO OCTAL PSRAM/OPI FLASH)
// =========================================================================
#define ENABLE_PIR_SENSOR     1     // Đặt 1: Bật cảm biến hồng ngoại PIR AM312 (chân GPIO 4 ngắt ngoài RTC)
#define PIN_PIR               4     // PIR AM312 (Ngắt ngoài RTC)
#define PIN_BUZZER            5     // Active Buzzer 5V

// Cấu hình phân cực Còi Báo Động (Active Buzzer Module Polarity):
// • Đặt 0: Mặc định chuẩn module còi 3 chân kích mức Thấp (Active-LOW, chân IN nối đất 0V mới kêu).
// • Đặt 1: Dành cho còi kích mức Cao (Active-HIGH, chân IN mức 3.3V mới kêu).
// Ở trạng thái im lặng, hệ thống luôn đưa chân GPIO 5 về chế độ High-Z (Tri-State),
// triệt tiêu 100% dòng điện cho cả hai loại còi và chống tự kêu khi cắm nguồn.
#define BUZZER_ACTIVE_HIGH    0     // 0: Active LOW (Mặc định chuẩn module 3 chân); 1: Active HIGH
#define ENABLE_STARTUP_BEEP   0     // 0: TẮT HOÀN TOÀN âm bíp khởi động khi cắm nguồn; 1: Bật 2 tiếng bíp chào mừng
#define BUZZER_DEFAULT_MUTED  0     // 0: Còi sẵn sàng báo động; 1: Mute hoàn toàn còi khi test lab yên tĩnh
#ifdef PIN_NEOPIXEL
  #undef PIN_NEOPIXEL
#endif
#define PIN_NEOPIXEL          6     // WS2812B DIN (8 bóng RGB)
#define PIN_CANCEL_BTN        7     // OUT module touch (GPIO7, tránh GPIO0/BOOT)
#define TOUCH_ACTIVE_HIGH     1     // Module touch thường xuất HIGH khi chạm
#define NUM_LEDS              24     // Cấu hình 8 bóng LED cho thanh LED WS2812B
#define LED_BRIGHTNESS        100    // Độ sáng LED (0 - 255): 200 (~80%) sáng rõ đẹp, không bị mờ

#define PIN_I2C_SDA           8     // ToF VL53L1X SDA
#define PIN_I2C_SCL           9     // ToF VL53L1X SCL

#define PIN_RADAR_RX          18    // Nối chân TX của LD2410B
#define PIN_RADAR_TX          17    // Nối chân RX của LD2410B

// Giám sát điện áp Pin 4S Li-ion (12.0V - 16.8V) qua cầu phân áp R12=100kΩ (1%) / R13=20kΩ (1%)
#define PIN_VBAT_ADC          1     // GPIO1 (ADC1_CH0) đo áp pin 4S (/VBAT_ADC)
#define VBAT_DIVIDER_RATIO    6.0f  // Hệ số nhân cầu phân áp: (100k + 20k) / 20k = 6.0
#define VBAT_4S_FULL_V        16.8f // Điện áp đầy 4S (4.2V/cell -> 2.80V tại GPIO1)
#define VBAT_4S_NOMINAL_V     14.8f // Điện áp danh định 4S (3.7V/cell -> 2.47V tại GPIO1)
#define VBAT_4S_LOW_WARN_V    13.2f // Ngưỡng cảnh báo pin yếu 4S (3.3V/cell -> 2.20V tại GPIO1)
#define VBAT_4S_CUTOFF_V      12.0f // Ngưỡng cạn pin 4S BMS ngắt (3.0V/cell -> 2.00V tại GPIO1)

// =========================================================================
// 2. THÔNG SỐ LẤY MẪU VÀ CỬA SỔ TRƯỢT
// =========================================================================
#define SAMPLE_RATE_HZ        20    // 20 Hz (50ms mỗi chu kỳ lấy mẫu)
#define WINDOW_SIZE           40    // Cửa sổ trượt 2.0 giây (40 mẫu x 50ms)
#define NUM_FEATURES          12    // 12 đặc trưng đa phương thức (ToF Multi-ROI + Radar 9 cổng + Động học)
#define ENABLE_TOF_MULTI_ROI  1     // 1: Quét 3 vùng SPAD Cao/Giữa/Thấp trên VL53L1X; 0: 1 vùng toàn khung

// =========================================================================
// 3. NGƯỠNG ĐỘ CHÍNH XÁC NHẬN DIỆN TÉ NGÃ (KINEMATIC & RADAR THRESHOLDS)
// =========================================================================
#define FALL_VELOCITY_THRESH_MM_S   550.0f  // Tốc độ sụt giảm ToF tối thiểu (>= 550 mm/s)
#define FALL_STRONG_VELOCITY_MM_S   700.0f  // Van toc cao yeu cau them bang chung san
#define FALL_RADAR_MOTION_THRESH    40      // Đỉnh năng lượng chuyển động va chạm LD2410 (>= 40/100)
#define FALL_STRONG_MOTION_THRESH   70      // Chuyen dong rat manh co the bu cho van toc ToF thap
#define POST_FALL_RADAR_MOTION_MAX  25      // Năng lượng chuyển động sau ngã (bất động <= 25/100)
#define POST_FALL_RADAR_STATIC_MIN  15      // Năng lượng tĩnh hô hấp/sự hiện diện (>= 15/100)
#define FLOOR_HEIGHT_DEFAULT_MM     450     // Chiều cao sàn: <= 450mm là tư thế nằm sàn
#define STAND_HEIGHT_MIN_MM         900     // Chiều cao đứng: >= 900mm
#define SIT_HEIGHT_MIN_MM           480     // Chiều cao ngồi: 480mm - 900mm
#define POSTURE_FLOOR_MAX_MM       450     // ToF vung than sat san: nam

#define IMMOBILE_VERIFY_TIME_MS     2000    // 2 giây theo dõi bất động sau chấn động
#define PRE_ALARM_TIMEOUT_MS        30000   // 30 giây Pre-alarm tại chỗ trước khi gửi SOS
#define RECOVERY_CONFIRM_TIME_MS    1500    // 1.5 giây đứng vững liên tục để tự giải trừ cảnh báo

// =========================================================================
// 4. CÁC TÍNH NĂNG MỞ RỘNG (SMART NIGHTLIGHT, SLOW FALL, SOS BUTTON, WATCHDOG)
// =========================================================================
#define SLOW_FALL_FLOOR_TIME_MS     15000   // 15 giây nằm sàn bất động -> Kích hoạt ngã chậm / ngất
#define MANUAL_SOS_HOLD_TIME_MS     3000    // 3 giây giữ nút BOOT -> Kích hoạt SOS thủ công khẩn cấp
#define NIGHTLIGHT_TIMEOUT_MS       40000   // 40 giây sáng đèn ngủ thông minh khi phát hiện bước chân
#define WDT_TIMEOUT_SECONDS         10      // 10 giây Hardware Watchdog chống treo hệ thống

// Cấu hình SMS Gateway & Multi-Channel Alert Bot qua Wi-Fi
#define DEFAULT_SMS_GATEWAY_URL     "https://api.speedsms.vn/index.php/sms/send"
#define DEFAULT_SMS_TOKEN           "YOUR_DEFAULT_SMS_ACCESS_TOKEN"
#define DEFAULT_ALERT_BOT_URL       "https://hearth-alert-bot.onrender.com"
#define DEFAULT_ALERT_BOT_API_KEY   ""

// Bitmask bật/tắt kênh cảnh báo từ xa (Telegram + Call, không dùng SMS)
#define CH_MASK_SMS                 0x01
#define CH_MASK_TELEGRAM            0x02
#define CH_MASK_CALL                0x04
#define CH_MASK_ALL                 (CH_MASK_TELEGRAM | CH_MASK_CALL)

// =========================================================================
// 5. ĐỊNH NGHĨA KẾT QUẢ PHÂN LOẠI VÀ TRẠNG THÁI HỆ THỐNG
// =========================================================================
enum AIClass {
  CLASS_STAND = 0,
  CLASS_SIT   = 1,
  CLASS_LIE   = 2,
  CLASS_FALL  = 3
};

enum SystemState {
  STATE_NORMAL,
  STATE_SUSPECTED,
  STATE_PRE_ALARM,
  STATE_ALERT,
  STATE_ACKNOWLEDGED,
  STATE_RESOLVED,
  STATE_DEVICE_FAULT
};

enum FallEventType {
  EVENT_NONE = 0,
  EVENT_FALL_IMPACT = 1,
  EVENT_SLOW_FALL   = 2,
  EVENT_MANUAL_SOS  = 3
};

#endif
