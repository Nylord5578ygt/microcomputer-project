# PIC16F877A-IP Pin Haritası ve Donanım Eşleşmesi

Bu belge, `hardware/kicad/micro.kicad_sch` (Rev 1.0) şeması ile `firmware/` Assembly tanımları arasındaki tek doğruluk kaynağıdır. Şemada bir pin bağlantısı değiştirildiğinde bu tablo ve firmware tanımları birlikte güncellenir.

## 1. Mikrokontrolcü ve Besleme Özeti

| Özellik | Değer |
| --- | --- |
| Referans Tasarımcısı | `U1` |
| Parça Adı | `PIC16F877A-IP` |
| KiCad Sembolü | `MCU_Microchip_PIC16:PIC16F877A-IP` |
| Kılıf | DIP-40 (PDIP-40, breadboard / soketli programlama) |
| Flash / SRAM / EEPROM | 8K x 14-bit Flash / 368 B SRAM / 256 B EEPROM |
| Kontrol Beslemesi | Harici regüleli `+5V` / `GND` (`J1: 5V_PWR_IN`, DUT hattından bağımsız; `C1 = 100 uF`, `C7 = 100 nF` giriş filtresi; `C2`/`C3 = 100 nF` `U1` yerel dekuplajı) |
| Saat ve Komut Çevrimi | `Y1 = 4.000 MHz` HC-49S + `C4`/`C5 = 22 pF` (`XT` modu, `Fcy = 1.000 MHz`, `Tcy = 1.0 us`) |
| Hedef DUT Aralığı | `0 - 15 V` giriş gerilimi, `0 - 1.0 A` sabit akım yükü (`R5 = 1R 5W` şönt) |
| Mevcut Şema Durumu | Tüm 4 bölüm tamamlandı ve `kicad-cli sch erc` doğrulamasında 0 hata, 0 bağlantı uyarısı verdi |

## 2. DIP-40 Tam Pin Tablosu

| Pin | KiCad Sembol Adı | KiCad Net Adı | Yön / Mod | TRIS / Konfigürasyon | Bağlı Devre ve Görev |
| --- | --- | --- | --- | --- | --- |
| 1 | `~{MCLR}/Vpp` | `MCLR` | Reset Girişi | RCR Ağı | DS39582B Fig. 14-5: `R1=10k` (`+5V`), `C6=100nF` (`GND`), `R2=1k` (Pin 1) |
| 2 | `AN0/RA0` | `ADC_VIN` | Analog Giriş | `TRISA<0>=1` (`PCFG=0010`) | `DUT_V_SENSE` (`0-15.68 V`) -> `R9=4.7k / R10=2.2k / C12=100nF` (`0-5 V`, `Rth=1.50k`) |
| 3 | `AN1/RA1` | `ADC_ISHUNT` | Analog Giriş | `TRISA<1>=1` (`PCFG=0010`) | `I_SHUNT_SENSE` (`0-1.00 V = 0-1.0 A`) -> `R11=1k / C13=100nF` |
| 4 | `CVref/Vref-/AN2/RA2` | `ADC_TEMP` | Analog Giriş | `TRISA<2>=1` (`PCFG=0010`) | `U4` (`LM35DZ`) -> `U2B` (`LM358P` x2 yükseltici, `20 mV/C`) -> `R14=1k / C15=100nF` |
| 5 | `Vref+/AN3/RA3` | `NC` | Kullanılmıyor | `TRISA<3>=0` (LOW) | Şemada `no_connect` (`ADCON1` `Vref+=VDD`) |
| 6 | `C1OUT/T0CKI/RA4` | `NC` | Kullanılmıyor | `TRISA<4>=0` (LOW) | Şemada `no_connect` (açık drenaj pin) |
| 7 | `~{SS}/C2OUT/AN4/RA5` | `NC` | Kullanılmıyor | `TRISA<5>=0` (LOW) | Şemada `no_connect` |
| 8 | `RE0/~{RD}/AN5` | `NC` | Kullanılmıyor | `TRISE<0>=0` (LOW) | Şemada `no_connect` (genişleme portu, `PCFG=0010` dijital) |
| 9 | `RE1/~{WR}/AN6` | `NC` | Kullanılmıyor | `TRISE<1>=0` (LOW) | Şemada `no_connect` |
| 10 | `RE2/~{CS}/AN7` | `NC` | Kullanılmıyor | `TRISE<2>=0` (LOW) | Şemada `no_connect` |
| 11 | `VDD` | `+5V` | Güç Girişi | Besleme | `+5V` hattı; `C2` (`100 nF`) fiziksel olarak Pin 11-12 yanına takılır |
| 12 | `VSS` | `GND` | Toprak | Besleme | `GND` hattı |
| 13 | `OSC1/CLKI` | `OSC1` | Saat Girişi | `FOSC = XT` | `Y1` (`4.000 MHz`) Pin 1 ve `C4` (`22 pF` -> `GND`) |
| 14 | `OSC2/CLKO` | `OSC2` | Saat Çıkışı | `FOSC = XT` | `Y1` (`4.000 MHz`) Pin 2 ve `C5` (`22 pF` -> `GND`) |
| 15 | `T1OSO/T1CKI/RC0` | `DAC_CS` | Dijital Çıkış | `TRISC<0>=0` (Idle HIGH) | `U3` (`MCP4921`) Pin 2 (`~CS`), `R6=10k` `+5V` pull-up |
| 16 | `T1OSI/CCP2/RC1` | `NC` | Kullanılmıyor | `TRISC<1>=0` (LOW) | Şemada `no_connect` |
| 17 | `CCP1/RC2` | `PWM_FAN` | Hardware PWM | `TRISC<2>=0` (`CCP1`) | `R19=1k / R20=10k -> Q2 (2N2222A) -> M1 (5V Fan) + D1 (1N4007)` ve `R21=1k -> D4` (Yeşil PWM LED) |
| 18 | `SCK/SCL/RC3` | `SPI_SCK` | Hardware SPI | `TRISC<3>=0` (`MSSP`) | `U3` (`MCP4921`) Pin 3 (`SCK`) |
| 19 | `RD0/PSP0` | `NC` | Kullanılmıyor | `TRISD<0>=0` (LOW) | Şemada `no_connect` (`PORTD` genişleme için serbest) |
| 20 | `RD1/PSP1` | `NC` | Kullanılmıyor | `TRISD<1>=0` (LOW) | Şemada `no_connect` |
| 21 | `RD2/PSP2` | `NC` | Kullanılmıyor | `TRISD<2>=0` (LOW) | Şemada `no_connect` |
| 22 | `RD3/PSP3` | `NC` | Kullanılmıyor | `TRISD<3>=0` (LOW) | Şemada `no_connect` |
| 23 | `SDI/SDA/RC4` | `NC` | SPI SDI | `TRISC<4>=1` (`MSSP`) | `MCP4921` yalnızca yazma yaptığı için şemada `no_connect` |
| 24 | `SDO/RC5` | `SPI_SDO` | Hardware SPI | `TRISC<5>=0` (`MSSP`) | `U3` (`MCP4921`) Pin 4 (`SDI`) |
| 25 | `CK/TX/RC6` | `UART_TX` | Hardware UART | `TRISC<6>=0` (`TXSTA`) | `R15=1k / R16=2.2k` (`5V -> 3.44V`) -> `J5` (`CP2102`) Pin 3 (`RXD`) |
| 26 | `DT/RX/RC7` | `UART_RX` | Hardware UART | `TRISC<7>=1` (`RCSTA`) | `J5` (`CP2102`) Pin 2 (`TXD`) -> `Q4 (2N2222A)` + `R17=10k` (`3V3`) + `R18=10k` (`+5V`) evirmeyen seviye yükseltici |
| 27 | `RD4/PSP4` | `NC` | Kullanılmıyor | `TRISD<4>=0` (LOW) | Şemada `no_connect` |
| 28 | `RD5/PSP5` | `NC` | Kullanılmıyor | `TRISD<5>=0` (LOW) | Şemada `no_connect` |
| 29 | `RD6/PSP6` | `NC` | Kullanılmıyor | `TRISD<6>=0` (LOW) | Şemada `no_connect` |
| 30 | `RD7/PSP7` | `NC` | Kullanılmıyor | `TRISD<7>=0` (LOW) | Şemada `no_connect` |
| 31 | `VSS` | `GND` | Toprak | Besleme | `GND` hattı |
| 32 | `VDD` | `+5V` | Güç Girişi | Besleme | `+5V` hattı; `C3` (`100 nF`) fiziksel olarak Pin 32-31 yanına takılır |
| 33 | `INT/RB0` | `BTN_ESTOP` | Dijital Giriş (`INT`) | `TRISB<0>=1` (Düşen kenar) | `SW1` (Acil Stop, Aktif-LOW), `R22=10k` pull-up + `C16=100nF` debounce |
| 34 | `RB1` | `BTN_START` | Dijital Giriş | `TRISB<1>=1` | `SW2` (Lokal Başlat/Durdur, Aktif-LOW), `R23=10k` pull-up + `C17=100nF` debounce |
| 35 | `RB2` | `RELAY_CTRL` | Dijital Çıkış | `TRISB<2>=0` | `J3` Pin 3 (`5V` 1-Kanal Röle Kartı `IN`, `COM -> NO` fail-safe seri) |
| 36 | `PGM/RB3` | `NC` | Kullanılmıyor | `TRISB<3>=0` (`LVP=OFF`) | Şemada `no_connect` |
| 37 | `RB4` | `LED_ACTIVE` | Dijital Çıkış | `TRISB<4>=0` | `R25=1k -> D3` (Yeşil Yük Aktif LED -> `GND`) |
| 38 | `RB5` | `LED_FAULT` | Dijital Çıkış | `TRISB<5>=0` | `R24=1k -> D2` (Kırmızı Arıza / E-Stop LED -> `GND`) |
| 39 | `PGC/RB6` | `BUZZER_CTRL` | Dijital Çıkış | `TRISB<6>=0` | `R26=1k / R27=10k -> Q3 (2N2222A) -> BZ1` (`5V` aktif alarm buzzer) |
| 40 | `PGD/RB7` | `NC` | Kullanılmıyor | `TRISB<7>=0` | Şemada `no_connect` |

## 3. Firmware İçin Kaydedici ve Ölçekleme Özeti

### Konfigürasyon ve Port Başlangıç Değerleri

- **`CONFIG` Bitleri:** `FOSC = XT`, `WDTE = OFF`, `PWRTE = ON`, `BOREN = ON`, `LVP = OFF`, `CPD = OFF`, `WRT = OFF`, `CP = OFF`.
- **Port Yönleri (`Bank 1`):**
  - `TRISA = 0b00000111` (`RA0..RA2` analog giriş, diğerleri çıkış)
  - `TRISB = 0b00000011` (`RB0/INT` ve `RB1` buton girişi, `RB2, RB4..RB6` çıkış)
  - `TRISC = 0b10010000` (`RC7/RX` ve `RC4/SDI` giriş; `RC0/DAC_CS`, `RC2/PWM`, `RC3/SCK`, `RC5/SDO`, `RC6/TX` çıkış)
  - `TRISD = 0b00000000`, `TRISE = 0b00000000` (kullanılmayan pinler çıkış LOW)
- **ADC Ayarı (`Bank 1` `ADCON1`):** `ADFM = 1` (sağa yaslı 10-bit), `ADCS2 = 0`, `PCFG<3:0> = 0010` (`AN0..AN4` analog, `RE0..RE2` dijital, `Vref+ = VDD`, `Vref- = VSS`). `ADCON0` saat seçimi `Fosc / 8` (`Tad = 2.0 us >= 1.6 us` DS39582B şartını sağlar).
- **Timer1 100 ms Kesmesi (`Fcy = 1.000 MHz`):** Prescaler `1:8` (`125 kHz`, `8 us/tick`) ile `12500` sayım = `100.0 ms` -> `TMR1` ön yükleme değeri `65536 - 12500 = 53036` (`0xCF2C`).
- **Hardware SPI (`MCP4921`):** Master modu, Mode `(0,0)` (`CKP = 0`, `CKE = 1`), `Fosc / 4 = 1 MHz` (`SSPCON = 0x20`, `SSPSTAT = 0x40`). `MCP4921` 16-bit komut üst 4 biti `0x3` (`BUF=0`, `GA=1 (1x)`, `SHDN=1`).

### Analog Ölçüm ve DAC Dönüşüm Formülleri (`VDD = 5.00 V`, 10-bit ADC / 12-bit DAC)

| Kanal / Hat | Donanım Ölçeği | Formül | Çözünürlük ve Sınır |
| --- | --- | --- | --- |
| `AN0` (`ADC_VIN`) | `R9=4.7k`, `R10=2.2k` (`2.2 / 6.9 = 0.31884`) | `V_in = ADC_0 * 5.00 / 1023 * (6.9 / 2.2)` | `0 - 15.68 V` (`15.3 mV/LSB`) |
| `AN1` (`ADC_ISHUNT`) | `R5 = 1.00 Ω` (`1 V/A`) | `I_mA = ADC_1 * 5000 / 1023` | `0 - 1.00 A` (`4.89 mA/LSB`) |
| `AN2` (`ADC_TEMP`) | `LM35DZ` (`10 mV/C`) x `U2B` (`G = 2.0`) = `20 mV/C` | `T_C = ADC_2 * 5.00 / 1023 / 0.020` | `0 - 150 C` (`0.244 C/LSB`, `150 C = 3.0 V < 3.5 V`) |
| `U3` (`MCP4921` -> `I_SET_REF`) | `R7=10k`, `R8=2.7k` (`2.7 / 12.7 = 0.21260`) | `DAC_12 = I_target_A * 4095 / 1.063` | `0 - 1.063 A` donanımsal üst sınır (`0.26 mA/LSB`) |

## 4. Şemaya Göre Ek Küçük Parça Özeti (Başlangıç `docs/proje.md` Listesine Ek)

`hardware/kicad/micro.kicad_sch` içindeki 67 bileşenin büyük çoğunluğu `docs/proje.md` malzeme listesindedir. Breadboard kurulumu için eklenmesi gereken ufak tamamlayıcı parçalar:

| Parça | Adet | Şema Referansları | Görevi |
| --- | --- | --- | --- |
| `5V` Mini Fan | 1 | `M1` | `IRL540N` soğutucu aktif PWM soğutması |
| `2N2222A` / `PN2222A` NPN Transistör | 3 | `Q2`, `Q3`, `Q4` | PWM fan sürücü, buzzer sürücü ve `CP2102 TXD -> PIC RC7/RX` `3.3V->5V` seviye yükseltici |
| `1N4007` Diyot | 1 | `D1` | 5V fan endüktif geri dönüş (flyback) koruması |
| `5V` Aktif Buzzer | 1 | `BZ1` | Acil Stop / düşük gerilim / aşırı sıcaklık alarmı |
| `100 nF` Seramik Kondansatör (ek) | 4 | `C2,C3,C6..C17` (toplam 14 adet; mevcut BOM'da 10 adet) | Dekuplaj, RC filtre ve buton debounce |
| `4.7 kΩ` 1/4W Direnç | 1 | `R9` | `DUT_V_SENSE` gerilim bölücü üst kolu (`Rth = 1.50 kΩ < 2.5 kΩ`) |
| `2.2 kΩ` 1/4W Direnç | 2 | `R10`, `R16` | `DUT_V_SENSE` alt kolu ve `UART_TX` `5V -> 3.44V` koruma bölücüsü |
| `2.7 kΩ` 1/4W Direnç | 1 | `R8` | `MCP4921` çıkışını donanımsal olarak `1.06 V` (`1.06 A`) ile sınırlayan alt kol |
