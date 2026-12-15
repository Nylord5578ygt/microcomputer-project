# PIC16F877A-IP Pin Haritası ve Donanım Eşleşmesi

Bu belge, `hardware/kicad/micro.kicad_sch` şeması ile `firmware/` Assembly tanımları arasındaki tek doğruluk kaynağıdır. Şemada bir pin bağlantısı eklendiğinde veya değiştirildiğinde bu tablo aynı Pull Request içinde güncellenir.

## 1. Mikrokontrolcü ve Besleme Özeti

| Özellik | Değer |
| --- | --- |
| Referans Tasarımcısı | `U1` |
| Parça Adı | `PIC16F877A-IP` |
| KiCad Sembolü | `MCU_Microchip_PIC16:PIC16F877A-IP` |
| Kılıf | DIP-40 (PDIP-40) |
| Flash / SRAM / EEPROM | 8K x 14-bit Flash / 368 B SRAM / 256 B EEPROM |
| Besleme Hattı | `+5V` / `GND` |
| Mevcut Şema Durumu | `U1` yerleştirildi; Pin 12 ve Pin 31 `GND` bağlı, `+5V` sembolü yerleştirildi ve çevre birimi bağlantıları tasarım aşamasında |

## 2. DIP-40 Pin Tablosu

| Pin | KiCad Sembol Adı | Elektriksel Tip | KiCad Net Adı | Yön / Mod | İşlev ve Notlar |
| --- | --- | --- | --- | --- | --- |
| 1 | `~{MCLR}/Vpp` | `input` | Atanmadı | Reset / Vpp | Harici pull-up ve reset devresi eklenecek |
| 2 | `AN0/RA0` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 3 | `AN1/RA1` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 4 | `CVref/Vref-/AN2/RA2` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 5 | `Vref+/AN3/RA3` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 6 | `C1OUT/T0CKI/RA4` | `bidirectional` | Atanmadı | Açık Drenaj / Timer0 | Çıkış olarak kullanılırsa harici pull-up gerekir |
| 7 | `~{SS}/C2OUT/AN4/RA5` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 8 | `RE0/~{RD}/AN5` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 9 | `RE1/~{WR}/AN6` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 10 | `RE2/~{CS}/AN7` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 11 | `VDD` | `power_in` | Atanmadı | Güç Girişi | `+5V` ve 100 nF dekuplaj kondansatörü bağlanacak |
| 12 | `VSS` | `power_in` | `GND` | Toprak | `#PWR01` ile `GND` hattına bağlı |
| 13 | `OSC1/CLKI` | `input` | Atanmadı | Saat Girişi | Harici kristal / osilatör devresi bağlanacak |
| 14 | `OSC2/CLKO` | `output` | Atanmadı | Saat Çıkışı | Harici kristal / osilatör devresi bağlanacak |
| 15 | `T1OSO/T1CKI/RC0` | `bidirectional` | Atanmadı | Dijital I/O / Timer1 | Genel amaçlı I/O veya Timer1 osilatörü |
| 16 | `T1OSI/CCP2/RC1` | `bidirectional` | Atanmadı | Dijital I/O / CCP2 | Genel amaçlı I/O veya PWM2 |
| 17 | `CCP1/RC2` | `bidirectional` | Atanmadı | Dijital I/O / CCP1 | Genel amaçlı I/O veya PWM1 |
| 18 | `SCK/SCL/RC3` | `bidirectional` | Atanmadı | Dijital I/O / MSSP | SPI SCK veya I2C SCL hattı |
| 19 | `RD0/PSP0` | `bidirectional` | Atanmadı | Dijital I/O | PORTD bit 0 |
| 20 | `RD1/PSP1` | `bidirectional` | Atanmadı | Dijital I/O | PORTD bit 1 |
| 21 | `RD2/PSP2` | `bidirectional` | Atanmadı | Dijital I/O | PORTD bit 2 |
| 22 | `RD3/PSP3` | `bidirectional` | Atanmadı | Dijital I/O | PORTD bit 3 |
| 23 | `SDI/SDA/RC4` | `bidirectional` | Atanmadı | Dijital I/O / MSSP | SPI SDI veya I2C SDA hattı |
| 24 | `SDO/RC5` | `bidirectional` | Atanmadı | Dijital I/O / MSSP | SPI SDO hattı |
| 25 | `CK/TX/RC6` | `bidirectional` | Atanmadı | USART TX | Seri haberleşme verici hattı adayı |
| 26 | `DT/RX/RC7` | `bidirectional` | Atanmadı | USART RX | Seri haberleşme alıcı hattı adayı |
| 27 | `RD4/PSP4` | `bidirectional` | Atanmadı | Dijital I/O | PORTD bit 4 |
| 28 | `RD5/PSP5` | `bidirectional` | Atanmadı | Dijital I/O | PORTD bit 5 |
| 29 | `RD6/PSP6` | `bidirectional` | Atanmadı | Dijital I/O | PORTD bit 6 |
| 30 | `RD7/PSP7` | `bidirectional` | Atanmadı | Dijital I/O | PORTD bit 7 |
| 31 | `VSS` | `power_in` | `GND` | Toprak | `#PWR02` ile `GND` hattına bağlı |
| 32 | `VDD` | `power_in` | Atanmadı | Güç Girişi | `+5V` ve 100 nF dekuplaj kondansatörü bağlanacak |
| 33 | `INT/RB0` | `bidirectional` | Atanmadı | Dijital I/O / Harici Kesme | Harici kesme girişi destekler |
| 34 | `RB1` | `bidirectional` | Atanmadı | Dijital I/O | PORTB bit 1 |
| 35 | `RB2` | `bidirectional` | Atanmadı | Dijital I/O | PORTB bit 2 |
| 36 | `PGM/RB3` | `bidirectional` | Atanmadı | Dijital I/O / LVP | Dijital I/O kullanımı için `LVP` kapalı olmalıdır |
| 37 | `RB4` | `bidirectional` | Atanmadı | Dijital I/O / IOC | Pin değişim kesmesi destekler |
| 38 | `RB5` | `bidirectional` | Atanmadı | Dijital I/O / IOC | Pin değişim kesmesi destekler |
| 39 | `PGC/RB6` | `bidirectional` | Atanmadı | ICSP Saat / IOC | Devre içi programlama (ICSP) saati |
| 40 | `PGD/RB7` | `bidirectional` | Atanmadı | ICSP Veri / IOC | Devre içi programlama (ICSP) verisi |

## 3. Osilatör ve Konfigürasyon Kaydı

Saat devresi ve MPLAB X projesi eklendiğinde aşağıdaki parametreler kesinleştirilip bu bölüme işlenir:

- **Kristal Frekansı (`Fosc`):** Donanım saat devresi PR'ı ile belirlenecek.
- **Komut Çevrimi (`Fcy`):** `Fosc / 4`.
- **`CONFIG` Bitleri:** Osilatör modu (`HS` / `XT`), `WDT`, `PWRTE`, `BODEN` ve `LVP` ayarları firmware kaynak kodundaki konfigürasyon direktifleriyle birebir aynı tutulur.
