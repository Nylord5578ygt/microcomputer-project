# PIC16F877A-IP Pin Haritası ve Donanım Eşleşmesi

Bu belge, `hardware/kicad/micro.kicad_sch` (Rev 2.0) şeması ile `firmware/` Assembly tanımları arasındaki tek doğruluk kaynağıdır. Şemada bir pin bağlantısı değiştirildiğinde bu tablo ve firmware tanımları birlikte güncellenir.

## 1. Mikrokontrolcü ve Besleme Özeti

| Özellik | Değer |
| --- | --- |
| Referans Tasarımcısı | `U1` |
| Parça Adı | `PIC16F877A-IP` |
| KiCad Sembolü | `MCU_Microchip_PIC16:PIC16F877A-IP` |
| Kılıf | DIP-40 (PDIP-40, breadboard / soketli programlama) |
| Flash / SRAM / EEPROM | 8K x 14-bit Flash / 368 B SRAM / 256 B EEPROM |
| Kontrol Beslemesi | Tek harici regüleli `+5V` / `GND` (`J1: 5V_PWR_IN`, DUT hattından bağımsız; `C1 = 100 uF`, `C7 = 100 nF`, `C2 = 100 nF`, `C8 = 100 nF`) |
| Saat ve Komut Çevrimi | `Y1 = 4.000 MHz` HC-49S + `C4`/`C5 = 22 pF` (`XT` modu, `Fcy = 1.000 MHz`, `Tcy = 1.0 us`) |
| DAC Modülü | `YL-40 PCF8591 Modülü` (`J6: YL40_I2C`, `J7: YL40_ANA`; 8-bit Hardware I2C DAC, 7-bit adres `0x48` / yazma `0x90`, `0..255` -> `0..4.65 V`; dahili `2x 10 kΩ` SDA/SCL pull-up, `A0-A2=GND`, `EXT=GND`, `VREF=VCC` ve besleme dekuplajı modül üzerindedir) |
| Hedef DUT ve Yük Katı | `0 - 15 V` giriş gerilimi; op-amp'sız doğrudan DAC -> MOSFET yük katı (`YL-40 AOUT -> R3=1k -> Q1 IRF540N Gate`, `R8=10k` + `C11=100nF` Gate-GND koruma/filtre; **`Q1 Source -> doğrudan GND`** -> tam `V_GS = 0..4.65 V`; **`R5 = 1R 5W` üst/Drain tarafında**, Röle `NO` ile `Q1 Drain` arasında); `LM358P` yalnızca sıcaklık katında (`U2B` x2) kullanılır, kullanılmayan `U2A` GND takipçi olarak sonlandırılır |
| Mevcut Şema Durumu | Tüm 4 bölüm tek `+5V` sistemde `YL-40 PCF8591` doğrudan `IRF540N` sürümü, Aktif-LOW `5V` röle (`R20=10k` boot pull-up), `LM35DZ + U2B` x2 sıcaklık ölçümü, `CH340` 5V UART, `RC2/CCP1` PWM LED ve doğrudan Gate'li `2N7000` buzzer ile tamamlandı; `kicad-cli sch erc` 0 hata, 0 uyarı |

## 2. DIP-40 Tam Pin Tablosu

| Pin | KiCad Sembol Adı | KiCad Net Adı | Yön / Mod | TRIS / Konfigürasyon | Bağlı Devre ve Görev |
| --- | --- | --- | --- | --- | --- |
| 1 | `~{MCLR}/Vpp` | `MCLR` | Reset Girişi | RCR Ağı | DS39582B Fig. 14-5: `R1=10k` (`+5V`), `C6=100nF` (`GND`), `R2=1k` (Pin 1) |
| 2 | `AN0/RA0` | `ADC_VIN` | Analog Giriş | `TRISA<0>=1` (`PCFG=0010`) | `DUT_V_SENSE` (`0-15.68 V`) -> `R9=4.7k / R10=2.2k / C12=100nF` (`0-5 V`, `Rth=1.50k`) |
| 3 | `AN1/RA1` | `ADC_ISHUNT` | Analog Giriş | `TRISA<1>=1` (`PCFG=0010`) | `DRAIN_V_SENSE` (`R5=1R 5W` altı / `Q1 Drain`, `0-15.68 V`) -> `R11=4.7k / R17=2.2k / C13=100nF` (`0-5 V`, `Rth=1.50k`; alternatif `10k/4.7k`); Python `I = (V_DUT - V_DRAIN) / 1R` hesaplar |
| 4 | `CVref/Vref-/AN2/RA2` | `ADC_TEMP` | Analog Giriş | `TRISA<2>=1` (`PCFG=0010`) | `U4` (`LM35DZ`) -> `U2B` (`LM358P` x2 yükseltici, `20 mV/C`) -> `R14=1k / C15=100nF` |
| 5 | `Vref+/AN3/RA3` | `NC` | Kullanılmıyor | `TRISA<3>=0` (LOW) | Şemada `no_connect` (`ADCON1` `Vref+=VDD`) |
| 6 | `C1OUT/T0CKI/RA4` | `NC` | Kullanılmıyor | `TRISA<4>=0` (LOW) | Şemada `no_connect` (açık drenaj pin) |
| 7 | `~{SS}/C2OUT/AN4/RA5` | `NC` | Kullanılmıyor | `TRISA<5>=0` (LOW) | Şemada `no_connect` |
| 8 | `RE0/~{RD}/AN5` | `NC` | Kullanılmıyor | `TRISE<0>=0` (LOW) | Şemada `no_connect` (genişleme portu, `PCFG=0010` dijital) |
| 9 | `RE1/~{WR}/AN6` | `NC` | Kullanılmıyor | `TRISE<1>=0` (LOW) | Şemada `no_connect` |
| 10 | `RE2/~{CS}/AN7` | `NC` | Kullanılmıyor | `TRISE<2>=0` (LOW) | Şemada `no_connect` |
| 11 | `VDD` | `+5V` | Güç Girişi | Besleme | `+5V` hattı; `C2` (`100 nF`) yerel dekuplaj |
| 12 | `VSS` | `GND` | Toprak | Besleme | `GND` hattı |
| 13 | `OSC1/CLKI` | `OSC1` | Saat Girişi | `FOSC = XT` | `Y1` (`4.000 MHz`) Pin 1 ve `C4` (`22 pF` -> `GND`) |
| 14 | `OSC2/CLKO` | `OSC2` | Saat Çıkışı | `FOSC = XT` | `Y1` (`4.000 MHz`) Pin 2 ve `C5` (`22 pF` -> `GND`) |
| 15 | `T1OSO/T1CKI/RC0` | `NC` | Kullanılmıyor | `TRISC<0>=0` (LOW) | Şemada `no_connect` (I2C geçişiyle serbest kaldı) |
| 16 | `T1OSI/CCP2/RC1` | `NC` | Kullanılmıyor | `TRISC<1>=0` (LOW) | Şemada `no_connect` |
| 17 | `CCP1/RC2` | `PWM_LED` | Hardware PWM | `TRISC<2>=0` (`CCP1`) | `R21=1k -> D4` (5mm Yeşil PWM LED -> `GND`, doğrudan `~3 mA`) |
| 18 | `SCK/SCL/RC3` | `I2C_SCL` | Hardware I2C | `TRISC<3>=1` (`MSSP`) | `J6` (`YL-40 PCF8591`) `SCL` pini (harici direnç gerekmez; modülde dahili `10 kΩ` pull-up vardır) |
| 19 | `RD0/PSP0` | `NC` | Kullanılmıyor | `TRISD<0>=0` (LOW) | Şemada `no_connect` (`PORTD` genişleme için serbest) |
| 20 | `RD1/PSP1` | `NC` | Kullanılmıyor | `TRISD<1>=0` (LOW) | Şemada `no_connect` |
| 21 | `RD2/PSP2` | `NC` | Kullanılmıyor | `TRISD<2>=0` (LOW) | Şemada `no_connect` |
| 22 | `RD3/PSP3` | `NC` | Kullanılmıyor | `TRISD<3>=0` (LOW) | Şemada `no_connect` |
| 23 | `SDI/SDA/RC4` | `I2C_SDA` | Hardware I2C | `TRISC<4>=1` (`MSSP`) | `J6` (`YL-40 PCF8591`) `SDA` pini (harici direnç gerekmez; modülde dahili `10 kΩ` pull-up vardır) |
| 24 | `SDO/RC5` | `NC` | Kullanılmıyor | `TRISC<5>=0` (LOW) | Şemada `no_connect` (I2C geçişiyle serbest kaldı) |
| 25 | `CK/TX/RC6` | `UART_TX` | Hardware UART | `TRISC<6>=0` (`TXSTA`) | `R15=1k` (seri koruma) -> `J5` (`CH340` 5V) Pin 2 (`RXD`) |
| 26 | `DT/RX/RC7` | `UART_RX` | Hardware UART | `TRISC<7>=1` (`RCSTA`) | `J5` (`CH340` 5V) Pin 1 (`TXD`) -> `R16=1k` (seri koruma) -> `RC7/RX` (`5V` doğrudan uyumlu) |
| 27 | `RD4/PSP4` | `NC` | Kullanılmıyor | `TRISD<4>=0` (LOW) | Şemada `no_connect` |
| 28 | `RD5/PSP5` | `NC` | Kullanılmıyor | `TRISD<5>=0` (LOW) | Şemada `no_connect` |
| 29 | `RD6/PSP6` | `NC` | Kullanılmıyor | `TRISD<6>=0` (LOW) | Şemada `no_connect` |
| 30 | `RD7/PSP7` | `NC` | Kullanılmıyor | `TRISD<7>=0` (LOW) | Şemada `no_connect` |
| 31 | `VSS` | `GND` | Toprak | Besleme | `GND` hattı |
| 32 | `VDD` | `+5V` | Güç Girişi | Besleme | `+5V` hattı |
| 33 | `INT/RB0` | `BTN_ESTOP` | Dijital Giriş (`INT`) | `TRISB<0>=1` (Düşen kenar) | `SW1` (Acil Stop, Aktif-LOW), `R22=10k` pull-up + `C16=100nF` debounce |
| 34 | `RB1` | `BTN_START` | Dijital Giriş | `TRISB<1>=1` | `SW2` (Lokal Başlat/Durdur, Aktif-LOW), `R23=10k` pull-up + `C17=100nF` debounce |
| 35 | `RB2` | `RELAY_CTRL` | Dijital Çıkış (Aktif-LOW) | `TRISB<2>=0` (başlangıç `1`) | `J3` Pin 3 (`5V` Aktif-LOW 1-Kanal Röle `IN`: `0V=Yük Açık`, `5V=Kesili`) + `R20=10k` `+5V` boot pull-up; `COM -> NO` fail-safe seri |
| 36 | `PGM/RB3` | `NC` | Kullanılmıyor | `TRISB<3>=0` (`LVP=OFF`) | Şemada `no_connect` |
| 37 | `RB4` | `LED_ACTIVE` | Dijital Çıkış | `TRISB<4>=0` | `R25=1k -> D3` (Yeşil Yük Aktif LED -> `GND`) |
| 38 | `RB5` | `LED_FAULT` | Dijital Çıkış | `TRISB<5>=0` | `R24=1k -> D2` (Kırmızı Arıza / E-Stop LED -> `GND`) |
| 39 | `PGC/RB6` | `BUZZER_CTRL` | Dijital Çıkış | `TRISB<6>=0` | Doğrudan `Q2` (`2N7000`, TO-92: `1=S 2=G 3=D`) Gate + `R27=10k` (Gate-Source arası) -> `BZ1` (`5V` aktif alarm buzzer) |
| 40 | `PGD/RB7` | `NC` | Kullanılmıyor | `TRISB<7>=0` | Şemada `no_connect` |

## 3. Firmware İçin Kaydedici ve Ölçekleme Özeti

### Konfigürasyon ve Port Başlangıç Değerleri

- **`CONFIG` Bitleri:** `FOSC = XT`, `WDTE = OFF`, `PWRTE = ON`, `BOREN = ON`, `LVP = OFF`, `CPD = OFF`, `WRT = OFF`, `CP = OFF`.
- **Port Yönleri (`Bank 1`):**
  - `TRISA = 0b00000111` (`RA0..RA2` analog giriş, diğerleri çıkış)
  - `TRISB = 0b00000011` (`RB0/INT` ve `RB1` buton girişi, `RB2, RB4..RB6` çıkış)
  - `TRISC = 0b10011000` (`RC7/RX`, `RC4/SDA` ve `RC3/SCL` giriş; `RC2/PWM`, `RC6/TX` ve kullanılmayanlar çıkış)
  - `TRISD = 0b00000000`, `TRISE = 0b00000000` (kullanılmayan pinler çıkış LOW)
- **ADC Ayarı (`Bank 1` `ADCON1`):** `ADFM = 1` (sağa yaslı 10-bit), `ADCS2 = 0`, `PCFG<3:0> = 0010` (`AN0..AN4` analog, `RE0..RE2` dijital, `Vref+ = VDD`, `Vref- = VSS`). `ADCON0` saat seçimi `Fosc / 8` (`Tad = 2.0 us >= 1.6 us` DS39582B şartını sağlar).
- **Timer1 100 ms Kesmesi (`Fcy = 1.000 MHz`):** Prescaler `1:8` (`125 kHz`, `8 us/tick`) ile `12500` sayım = `100.0 ms` -> `TMR1` ön yükleme değeri `65536 - 12500 = 53036` (`0xCF2C`).
- **Hardware I2C (`YL-40 PCF8591 Modülü`, `docs/datasheets/PCF8591.pdf`):**
  - PIC16F877A MSSP Master modu (`100 kHz`): `TRISC<3>=1`, `TRISC<4>=1`, `SSPCON = 0x28` (`SSPEN=1`, I2C Master), `SSPSTAT = 0x80` (`SMP=1`, 100 kHz standart hız), `SSPADD = 9` (`0x09` -> tam `100.0 kHz`).
  - `YL-40` modül bağlantısı (`J6: P3` 4-pin güç/I2C, `J7: P2` 5-pin analog): Modül üzerindeki `SDA`/`SCL`/`VCC`/`GND` baskı sırası üretim partisine göre değişebileceğinden kablolama kart üzerindeki yazılara göre yapılır. Modülde `A0=A1=A2=GND` (7-bit adres `0x48`, 8-bit yazma baytı **`0x90`**), `EXT=GND`, `VREF=VCC`, `2x 10 kΩ` SDA/SCL pull-up ve besleme dekuplaj kondansatörleri dahili olarak bulunur; harici `R6`/`R28`/`C10`/`C18` kullanılmaz.
  - Kullanılmayan `AIN0`..`AIN3` girişlerinin havada kalmaması için modül üzerindeki `P4` (termistör), `P5` (LDR) ve `P6` (potansiyometre) jumper'ları takılı bırakılır.
  - Modül `AOUT` çıkışı (`J7` Pin 1, `DAC_AOUT`) gerilim bölücüsü olmadan doğrudan `R3 = 1 kΩ` üzerinden `Q1` (`IRF540N`) Gate pinine gider; `R8 = 10 kΩ` Gate-GND direnci boot sırasında Gate'i `0 V` tutar ve `C11 = 100 nF` gürültüyü süzerek tam `0..255` (`0.00 - 4.65 V`) sürüm aralığı sağlar.
  - DAC yazma sırası: `START -> 0x90 (Addr+W) -> 0x40 (Control: Analog Output Enable=1) -> DATA (0x00..0xFF) -> STOP`.

### Analog Ölçüm ve DAC Dönüşüm Formülleri (`VDD = 5.00 V`, 10-bit ADC / 8-bit DAC)

| Kanal / Hat | Donanım Ölçeği | Formül | Çözünürlük ve Sınır |
| --- | --- | --- | --- |
| `AN0` (`ADC_VIN`) | `R9=4.7k`, `R10=2.2k` (`2.2 / 6.9 = 0.31884`) | `V_in = ADC_0 * 5.00 / 1023 * (6.9 / 2.2)` | `0 - 15.68 V` (`15.3 mV/LSB`) |
| `AN1` (`ADC_ISHUNT`) | `R11=4.7k`, `R17=2.2k` (`R5 = 1.00 Ω` Drain üstünde; `Q1 Source = GND`) | `V_drain = ADC_1 * 5.00 / 1023 * (6.9 / 2.2)`; yük açıkken `I_mA = (V_in - V_drain) / 1.0 * 1000` | `0 - 15.68 V` korumalı (`15.3 mV/LSB` -> `~15 mA/adım`; röle kapalıyken `0 mA`) |
| `AN2` (`ADC_TEMP`) | `LM35DZ` (`10 mV/C`) x `U2B` (`G = 2.0`) = `20 mV/C` | `T_C = ADC_2 * 5.00 / 1023 / 0.020` | `0 - 150 C` (`0.244 C/LSB`, `150 C = 3.0 V < 3.5 V`) |
| `YL-40` (`J7` `AOUT` -> `DAC_AOUT` -> `Q1 Gate`) | Bölücü yok (`R3=1k` seri, `R8=10k` + `C11=100nF` Gate-GND, `Q1 Source=GND`) | `V_GS = V_Gate ≈ (DAC_8 / 255) * 4.65 V` | `0..255` tam 8-bit aralık (`0.00 - 4.65 V`, `~18.2 mV/adım`); Source doğrudan `GND`'de olduğundan `V_GS` kaybı olmaz (`R5 = 1R 5W` Drain tarafında akımı üstten sınırlar) |

## 4. Şema Bileşen Sayımı (Rev 2.0)

Toplam 55 sembol / bileşen (`J6` + `J7` tek `YL-40` modülünün 2 header'ını, `J3` + `J4` tek `5V` röle kartını temsil eder; `docs/proje.md` malzeme listesiyle senkronize, tek `+5V` besleme, BJT ve fan yoktur):
- Entegre / Modül / Aktif: `1x PIC16F877A-IP`, `1x YL-40 PCF8591 Modülü` (`J6`, `J7`), `1x LM358P` (`U2B` x2 sıcaklık yükseltici, kullanılmayan `U2A` GND takipçi), `1x LM35DZ`, `1x IRF540N` (`Q1` doğrudan DAC yük, `Source=GND`), `1x 2N7000` (`Q2` buzzer), `1x CH340_5V_TTL`, `1x 5V Aktif-LOW Röle Kartı` (`J3`, `J4`), `1x 5V Buzzer`
- Pasif: `1x 4.000 MHz`, `2x 22 pF`, `11x 100 nF`, `1x 100 uF 25V`, `1x 1R 5W` (Drain üstünde), `8x 1 kΩ`, `8x 10 kΩ`, `2x 4.7 kΩ`, `2x 2.2 kΩ`
- Arayüz / Konnektör: `2x 2-Pin Klemens` (`J1`, `J2`), `1x 18650 Yuvası`, `2x Buton`, `2x Yeşil LED` (`D3` Aktif, `D4` PWM), `1x Kırmızı LED` (`D2` Arıza)
