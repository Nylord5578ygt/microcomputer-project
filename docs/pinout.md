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
| Besleme Hattı | Harici regüleli `+5V` / `GND` (`J1: 5V_PWR_IN`, DUT hattından bağımsız) |
| Mevcut Şema Durumu | Bölüm 1 (besleme, `VDD` dekuplaj, `~MCLR` RCR, `4.000 MHz` XT) ve Bölüm 2 (`J2` + `BT1` DUT girişi, `J3`/`J4` 5V güvenlik rölesi, `U2` `LM358P` + `Q1` `IRL540N` + `R5` `1R 5W` sabit akım katı) tamamlandı |

## 2. DIP-40 Pin Tablosu

| Pin | KiCad Sembol Adı | Elektriksel Tip | KiCad Net Adı | Yön / Mod | İşlev ve Notlar |
| --- | --- | --- | --- | --- | --- |
| 1 | `~{MCLR}/Vpp` | `input` | `MCLR` (R2 çıkış) | Reset | DS39582B Fig. 14-5 RCR ağı: `R1=10k` (+5V), `C6=100nF` (GND), `R2=1k` (Pin 1) |
| 2 | `AN0/RA0` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 3 | `AN1/RA1` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 4 | `CVref/Vref-/AN2/RA2` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 5 | `Vref+/AN3/RA3` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 6 | `C1OUT/T0CKI/RA4` | `bidirectional` | Atanmadı | Açık Drenaj / Timer0 | Çıkış olarak kullanılırsa harici pull-up gerekir |
| 7 | `~{SS}/C2OUT/AN4/RA5` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 8 | `RE0/~{RD}/AN5` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 9 | `RE1/~{WR}/AN6` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 10 | `RE2/~{CS}/AN7` | `bidirectional` | Atanmadı | Analog / Dijital I/O | Reset sonrası analog moddadır (`ADCON1`) |
| 11 | `VDD` | `power_in` | `+5V` | Güç Girişi | `+5V` hattına bağlı; `C2` (`100 nF`) yakın dekuplaj |
| 12 | `VSS` | `power_in` | `GND` | Toprak | `GND` hattına bağlı; `C2` (`100 nF`) dönüş yolu |
| 13 | `OSC1/CLKI` | `input` | `OSC1` | Saat Girişi | `Y1` (`4.000 MHz`) Pin 1 ve `C4` (`22 pF` -> `GND`) |
| 14 | `OSC2/CLKO` | `output` | `OSC2` | Saat Çıkışı | `Y1` (`4.000 MHz`) Pin 2 ve `C5` (`22 pF` -> `GND`) |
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
| 31 | `VSS` | `power_in` | `GND` | Toprak | `GND` hattına bağlı; `C3` (`100 nF`) dönüş yolu |
| 32 | `VDD` | `power_in` | `+5V` | Güç Girişi | `+5V` hattına bağlı; `C3` (`100 nF`) yakın dekuplaj |
| 33 | `INT/RB0` | `bidirectional` | Atanmadı | Dijital I/O / Harici Kesme | Harici kesme girişi destekler |
| 34 | `RB1` | `bidirectional` | Atanmadı | Dijital I/O | PORTB bit 1 |
| 35 | `RB2` | `bidirectional` | Atanmadı | Dijital I/O | PORTB bit 2 |
| 36 | `PGM/RB3` | `bidirectional` | Atanmadı | Dijital I/O / LVP | Dijital I/O kullanımı için `LVP` kapalı olmalıdır |
| 37 | `RB4` | `bidirectional` | Atanmadı | Dijital I/O / IOC | Pin değişim kesmesi destekler |
| 38 | `RB5` | `bidirectional` | Atanmadı | Dijital I/O / IOC | Pin değişim kesmesi destekler |
| 39 | `PGC/RB6` | `bidirectional` | Atanmadı | ICSP Saat / IOC | Devre içi programlama (ICSP) saati |
| 40 | `PGD/RB7` | `bidirectional` | Atanmadı | ICSP Veri / IOC | Devre içi programlama (ICSP) verisi |

## 3. Osilatör, Besleme ve Konfigürasyon Kaydı

- **Kontrol Beslemesi:** Harici regüleli `+5V` (`J1` 2-pin 5.08 mm klemens, `C1 = 100 uF 25V` ve `C7 = 100 nF` giriş filtresi; `U1` yanında `C2 = 100 nF` ve `C3 = 100 nF` yerel `VDD` dekuplajı). Test edilen DUT kaynağından ayrıdır, yalnızca ortak `GND` paylaşır.
- **Kristal Frekansı (`Fosc`):** `4.000 MHz` HC-49S (`Y1`) + `2 x 22 pF` (`C4`, `C5`).
- **Komut Çevrimi (`Fcy` / `Tcy`):** `Fcy = Fosc / 4 = 1.000 MHz`, `Tcy = 1.0 us`.
- **Hedef DUT Aralığı:** `0 - 15 V` giriş gerilimi, `0 - 1.0 A` sabit akım yükü.
- **Programlama Yöntemi:** Çip breadboard'dan sökülerek harici programlayıcıda programlanır (devrede ICSP header yoktur).
- **Önerilen `CONFIG` Bitleri:** `FOSC = XT`, `WDTE = OFF`, `PWRTE = ON`, `BOREN = ON`, `LVP = OFF`, `CPD = OFF`, `WRT = OFF`, `CP = OFF`.

## 4. Bölüm 2 — Sabit Akım (CC) Yük Katı ve Arayüz Netleri

| Net Adı | Kaynak (Bölüm 2) | Hedef (Sonraki Bölümler) | Elektriksel Aralık ve Görev |
| --- | --- | --- | --- |
| `DUT_V_SENSE` | `J2` / `BT1` (`DUT+`, röle `COM` öncesi) | Bölüm 3: `V_in` gerilim bölücüsü -> `U1` `AN0` | `0 - 15 V` (röle kapalıyken de yüksüz gerilim okunur) |
| `RELAY_CTRL` | `J3` Pin 3 (`5V` röle kartı `IN`) | Bölüm 4: `U1` dijital çıkış pini | `5V` lojik röle kontrolü (`COM -> NO` fail-safe seri) |
| `I_SET_REF` | `U2A` (`LM358P`) Pin 3 (`+`) | Bölüm 3: `MCP4921` SPI DAC çıkış katı | `0.00 - 1.00 V` referans -> `0 - 1.0 A` yük akımı (`1 V/A`) |
| `I_SHUNT_SENSE` | `Q1` (`IRL540N`) Source / `R5` (`1R 5W`) üstü | Bölüm 3: `U1` `AN1` akım ölçüm girişi | `0.00 - 1.00 V` gerçek akım geri bildirimi (`1 V = 1 A`) |

Bölüm 2 bileşenleri: `J2` (`DUT_PWR_IN`, 2-pin 5.08 mm klemens), `BT1` (`18650` pil yuvası — `J2` ile paraleldir, aynı anda yalnızca tek kaynak bağlanır), `J3`/`J4` (`5V` 1-kanal röle kartı; `J4` Pin 3 `NC` boş), `U2` (`LM358P` + `C8` `100 nF` yerel dekuplaj), `Q1` (`IRL540N` + TO-220 soğutucu), `R3` (`1 kΩ` kapı izolasyon), `R4` (`1 kΩ` geri besleme), `C9` (`100 nF` kompanzasyon, `τ = 100 µs`), `R5` (`1 Ω 5W` şönt).
