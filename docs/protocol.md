# PIC16F877A - Python Haberleşme Protokolü

Bu belge, `firmware/` (PIC16F877A Assembly) ile `software/` (Python host uygulaması) arasındaki seri haberleşme sözleşmesinin tek doğruluk kaynağıdır.

## 1. Donanım Katmanı ve Hat Parametreleri

| Parametre | Değer | Donanım / Datasheet Dayanağı |
| --- | --- | --- |
| Arayüz | Hardware USART (`CH340` USB-UART TTL, `5V` lojik modu, `J5`) | Modül `5V` jumper'ı takılı kullanılır; `USB 5V` pini (`J5` Pin 4) harici `J1 +5V` ile birleştirilmez, yalnızca ortak `GND` (`J5` Pin 3) bağlanır |
| Verici Hattı (`PIC -> PC`) | `RC6 / TX` (Pin 25) -> `R15 (1k)` -> `CH340 RXD` | Doğrudan `5.0 V` TTL; `R15` ters bağlantı / geri besleme koruma direnci |
| Alıcı Hattı (`PC -> PIC`) | `CH340 TXD` -> `R16 (1k)` -> `RC7 / RX` (Pin 26) | Doğrudan `5.0 V` TTL (`DS39582B` `D041` Schmitt Trigger `VIH_min = 4.0 V` şartını tam karşılar) |
| Osilatör (`Fosc`) | `4.000 MHz` (`XT` modu) | `Y1` + `C4`/`C5` (`22 pF`) |
| Baud Rate | `9600 bps`, `8N1` (8 veri, eşlik yok, 1 dur biti) | `BRGH = 1`, `SYNC = 0`, `SPBRG = 25` (`9615.38 bps`, hata `+0.16%`) |
| Telemetri Periyodu | `100 ms` (`10 Hz`) | Dahili `Timer1` kesmesi (`0x0004`, Prescaler `1:8`, ön yükleme `0xCF2C`) |

## 2. PIC16F877A USART Kaydedici Referansı

| Kaydedici | Bank | Başlangıç Ayarı | Açıklama |
| --- | --- | --- | --- |
| `TRISC` | Bank 1 | `TRISC<7>=1`, `TRISC<6>=0` | `RC7/RX` giriş, `RC6/TX` çıkış |
| `SPBRG` | Bank 1 | `d'25'` (`0x19`) | `4.000 MHz`, `BRGH=1` için `9600 baud` (`+0.16%` hata) |
| `TXSTA` | Bank 1 | `0b00100100` (`0x24`) | `TXEN=1`, `SYNC=0`, `BRGH=1` |
| `RCSTA` | Bank 0 | `0b10010000` (`0x90`) | `SPEN=1`, `CREN=1` (sürekli alım açık) |
| `TXREG` / `RCREG` | Bank 0 | Veri tamponları | 8-bit TX/RX veri kaydedicileri |

## 3. Önerilen Çerçeve Yapısı (Firmware ve Python Ortak Sözleşmesi)

Assembly tarafında sabit boyutlu ve ayrıştırması hafif ikili çerçeve yapısı kullanılır:

```text
[START: 0xAA] [CMD: 1 B] [LEN: 1 B] [PAYLOAD: 0..8 B] [CHK: XOR(CMD..PAYLOAD)] [END: 0x55]
```

### Komut Kodları (Host -> PIC ve PIC -> Host)

| Kod | Yön | Ad | Yük (Payload) | Açıklama |
| --- | --- | --- | --- | --- |
| `0x01` | Host -> PIC | `SET_DAC` (`SET_CURRENT`) | `1 B` (`DAC_8: 0..255`) | `YL-40 PCF8591` (I2C `0x48`, kontrol `0x40`) 8-bit çıkışını doğrudan ayarlar (`0..255` -> `0.00 - 4.65 V` `IRF540N` Gate sürümü) |
| `0x02` | Host -> PIC | `SET_CUTOFF` | `2 B` (`ADC_H`, `ADC_L`, 10-bit) | Düşük gerilim kesme eşiğini (`AN0` ham ADC değeri) ayarlar |
| `0x03` | Host -> PIC | `SET_LOAD_STATE` | `1 B` (`0=OFF`, `1=ON`) | Aktif-LOW güvenlik rölesini (`RB2`: `0=ON`, `1=OFF`) ve aktif yük LED'ini (`RB4`) kontrol eder |
| `0x04` | Host -> PIC | `SET_PWM_MODE` | `2 B` (`MODE: 0=AUTO/1=MANUAL`, `DUTY: 0..255`) | Sıcaklığa bağlı otomatik veya manuel PWM LED (`RC2/CCP1`) parlaklık kontrolü |
| `0x05` | Host -> PIC | `CLEAR_FAULT` | `0 B` | E-Stop / cut-off alarm kilidini ve buzzer'ı (`RB5`, `RB6`) sıfırlar |
| `0x81` | PIC -> Host | `TELEMETRY` | `8 B` (`VIN_H/L`, `VDR_H/L`, `TMP_H/L`, `PWM_DUTY`, `FLAGS`) | Her `100 ms`'de bir ham 10-bit ADC (`AN0`: `V_DUT`, `AN1`: Drain gerilimi `V_DRAIN`, `AN2`: sıcaklık), PWM duty ve durum bayrakları (Python: `LOAD_ON=1` iken `I = (V_DUT - V_DRAIN) / 1 Ω`) |

### `FLAGS` Baytı Bit Tanımları (`TELEMETRY` 8. Bayt)

| Bit | Ad | Anlam |
| --- | --- | --- |
| `bit 0` | `LOAD_ON` | `1`: Yük rölesi aktif, `0`: Yük kesili |
| `bit 1` | `FAULT_ESTOP` | `1`: Fiziksel Acil Stop (`RB0/INT`) tetiklendi |
| `bit 2` | `FAULT_UVLO` | `1`: Giriş gerilimi cut-off eşiğinin altına düştü |
| `bit 3` | `FAULT_OVERTEMP` | `1`: Soğutucu sıcaklığı güvenli üst sınırı aştı |
| `bit 4` | `PWM_MANUAL` | `1`: PWM LED manuel modda, `0`: Sıcaklığa bağlı otomatik modda |
| `bit 5..7` | `RESERVED` | `0` gönderilir |

## 4. Hata Yönetimi ve Doğrulama Kuralları

1. **PIC `OERR` / `FERR` Kurtarma:** `RCSTA<1>` (`OERR`) set olduğunda alıcı donanımı kilitlenir; firmware `CREN` bitini sıfırlayıp tekrar `1` yaparak tamponu temizler. `FERR` durumunda hatalı `RCREG` baytı okunup atılır.
2. **Donanım Öncelikli Koruma:** `RB0/INT` (Acil Stop) veya düşük gerilim (`UVLO`) / aşırı sıcaklık oluştuğunda PIC, Python istemcisini beklemeden Aktif-LOW röleyi (`RB2 = 1`, `+5V`) kapatır, `YL-40 PCF8591` çıkışını `0x00` yapar (`R8 = 10 kΩ` Gate'i `0 V` tutar) ve `LED_FAULT` + `BUZZER_CTRL` çıkışlarını aktif eder.
3. **Python Birim Testleri:** Çerçeve kodlama, çözme ve XOR checksum doğrulama fonksiyonları `software/tests/` altında birim testleriyle kapsanır; seri port yolu koda sabitlenmez.
