# Programlanabilir Elektronik DC Yük & Batarya/Adaptör Test Cihazı

## Canlı Demo ve Test Senaryosu

Sistemin uçtan uca doğrulanması ve tüm çevre birimlerinin canlı kanıtlanması için izlenen 5 adımlı test akışı:

1. **Kurulum:** Cihaz girişine bir laboratuvar güç kaynağı (veya 5V powerbank) bağlanır; çekilen gerçek akımı harici olarak doğrulamak için devreye seri bir multimetre (ampermetre modunda) eklenir.
2. **Yüksüz Durum Kontrolü:** Yük rölesi kapalıyken Python arayüzü üzerinden kaynağın boşta gerilimi (örn. `5.10 V`), akım değeri (`0 mA`) ve ortam/soğutucu sıcaklığı (örn. `24 °C`) canlı olarak gözlemlenir.
3. **Doğrudan DAC Yük Doğrulaması:** Arayüzden `DAC` çıkış değeri (`0..255` -> `0.00 - 4.65 V`, örn. `150`, `190`, `255`), kesme gerilimi (`cut-off`, örn. `4.50 V`) ayarlanıp `Load ON` ile test başlatılır. Aktif-LOW röle (`RB2 = 0V`) çeker, `Q1 (IRF540N)` Source doğrudan `GND`'de olduğundan tam `V_GS` ile açılır; Drain üstündeki `1 Ω 5W` direnç üzerinden akan akım `I = (V_DUT - V_DRAIN) / 1 Ω` ve seri multimetre üzerinden canlı doğrulanır.
4. **Sıcaklığa Bağlı PWM Çıkışı (Fan Göstergesi LED):** Yük altında MOSFET soğutucusu ısınmaya başladığında, `LM35DZ + U2B` üzerinden okunan sıcaklık artışına bağlı olarak PIC'in `RC2/CCP1` PWM duty cycle değerini artırıp yeşil PWM LED'inin parlaklığını kademeli olarak artırdığı (veya PC arayüzünden manuel PWM ayarlandığı) grafik ve fiziksel LED parlaklığı üzerinden gösterilir.
5. **Otomatik Koruma ve Acil Durdurma:** Giriş voltajı `4.40 V` seviyesine düşürüldüğünde (veya fiziksel **Acil Stop** butonuna basıldığında) PIC'in bilgisayarı beklemeden röleyi kapattığı, yük akımını sıfırladığı, alarmı tetiklediği ve Python arayüzünde toplam çekilen kapasite (`mAh`) raporuyla testi sonlandırdığı doğrulanır.

---

## Zorunlu Şartlar ve Kullanılan Parçalar

| Zorunlu Şart | Kullandığımız Parça | Görevi |
| :--- | :--- | :--- |
| 1. Hardware UART | USB-UART TTL (CH340, 5V lojik) | PC ile PIC arasında çift yönlü komut ve telemetri haberleşmesi |
| 2. İkincil Seri Kanal | YL-40 PCF8591 Modülü (Hardware I2C) | `IRF540N` Gate pini için 8-bit doğrudan analog voltaj (`AOUT: 0..4.65 V`) üretimi |
| 3. ADC (Analog Giriş) | Gerilim Bölücü + LM35 + 1 Ω Şönt | Kaynak voltajı, soğutucu sıcaklığı ve geçen gerçek akımın okunması |
| 4. PWM (Analog Çıkış) | 5mm Yeşil LED (RC2/CCP1 + 1 kΩ doğrudan) | Sıcaklığa göre otomatik veya PC'den manuel PWM parlaklık/soğutma göstergesi |
| 5. Timer & Interrupt | Dahili Timer1 (0x0004 kesmesi) | Ana döngüyü kilitlemeden her 100 ms'de bir veri örnekleme ve paket gönderme |
| 6. GPIO (2 Giriş / 2 Çıkış) | 2 Buton + 5V Röle + Buzzer/LED | Girişler: Acil Stop ve Lokal Başlat/Durdur; Çıkışlar: Yük kesme rölesi ve alarm |

---

## Malzeme Listesi

| No | Bileşen | Ürün | Taraf | Adet | Birim | Toplam | Link |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| 1 | Mikrodenetleyici | PIC16F877A-I/P DIP40 8-Bit 20MHz Mikrodenetleyici | EE | 1 | 350,87 TL | 350,87 TL | https://www.direnc.net/pic16f877a-ip-dip40-8bit-20mhz-mikrodenetleyici |
| 2 | Saat Kristali | 4.000 MHz Kristal HC-49S | EE | 1 | 4,66 TL | 4,66 TL | https://www.direnc.net/4000mhz-kristal-hc-49s |
| 3 | Kristal Kondansatörü (min 10) | 22pF 63V Mercimek Kondansatör | EE | 10 | 0,48 TL | 4,80 TL | https://www.direnc.net/22-pf-63v-kondansator |
| 4 | Dekuplaj / Filtre Kondansatörü (şema: 11 adet) | 100NF 100V Seramik Kondansatör | EE | 20 | 1,00 TL | 20,00 TL | https://www.direnc.net/100nf-63v-seramik |
| 5 | Besleme Filtresi (şema: 1 adet + 1 yedek) | 100uF 25V Elektrolitik Kondansatör | EE | 2 | 1,56 TL | 3,12 TL | https://www.direnc.net/100uf-25v-kondansator-6x12 |
| 6 | Breadboard | Tekli Breadboard 830 Nokta | EE | 1 | 60,86 TL | 60,86 TL | https://www.direnc.net/tekli-breadboard |
| 7 | Jumper (Erkek-Erkek) | 40 Adet Erkek-Erkek Jumper 20cm | EE | 1 | 52,16 TL | 52,16 TL | https://www.direnc.net/40-adet-erkek-erkek-jumper-20cm |
| 8 | Jumper (Dişi-Erkek) | 40 Adet Dişi-Erkek Jumper 20cm | EE | 1 | 52,16 TL | 52,16 TL | https://www.direnc.net/40-adet-disi-erkek-jumper-20cm-1 |
| 9 | USB-UART TTL Modülü | CH340G/CH340C USB-UART TTL Dönüştürücü Modülü (5V lojik) | CE | 1 | - | - | - |
| 10 | 8-bit I2C DAC/ADC Modülü (İkincil Seri) | YL-40 PCF8591 ADC/DAC Modülü (dahili 10k I2C pull-up, 0x48, dekuplaj) | EE | 1 | - | - | https://techshopbd.com/product/pcf8591-adc-dac-converter-module |
| 11 | Sıcaklık Ölçüm Op-Amp | LM358P OpAmp Entegresi DIP-8 (`U2B` x2 LM35 yükseltici; `U2A` kullanılmıyor/GND takipçi) | EE | 1 | 4,10 TL | 4,10 TL | https://www.direnc.net/lm358-single-supply-dual-operational-amplifiers |
| 12 | Yük MOSFET (Mevcut Stok) | IRF540N N-Kanal Power MOSFET TO-220 (`Q1`, doğrudan `YL-40 AOUT` Gate sürümü) | EE | 1 | - | - | - |
| 13 | MOSFET Soğutucu | TO220 Alüminyum Soğutucu - Beyaz | EE | 1 | 7,45 TL | 7,45 TL | https://www.direnc.net/to220-sogutucu |
| 14 | Yük / Akım Ölçüm Direnci (1 aktif Drain üstünde + 1 yedek) | 1R 5W Taş Direnç | EE | 2 | 3,73 TL | 7,46 TL | https://www.direnc.net/1r-5w-tas-direnc |
| 15 | Sıcaklık Sensörü (AN2) | LM35DZ Hassas Sıcaklık Sensörü TO-92 | EE | 1 | 45,95 TL | 45,95 TL | https://www.direnc.net/lm35dz-hassas-sicaklik-sensoru-entegresi-to-92 |
| 16 | Güvenlik Kesici Röle | 5V 1 Kanal Röle Kartı (Aktif-LOW: `0V=Açık`, `5V=Kesili`) | EE | 1 | 48,44 TL | 48,44 TL | https://www.direnc.net/5v-1-kanal-role-karti |
| 17 | Pil Test Yuvası | 18650 Lityum İyon Pil Yuvası - 1 Kanal | EE | 1 | 12,61 TL | 12,61 TL | https://www.direnc.net/18650-lityum-iyon-pil-yuvasi-1-kanal |
| 18 | Adaptör/Kaynak Klemensi | 2 Pin 0 No 5.08mm Yeşil Klemens | EE | 2 | 2,87 TL | 5,74 TL | https://www.direnc.net/0-numara-2li-klemens-1 |
| 19 | Dijital Giriş Butonları (START, E-STOP + yedek) | 6x6 4.3mm Tach Buton (4 Bacak) | EE | 3 | 0,99 TL | 2,97 TL | https://www.direnc.net/6x6-42mm-tach-buton-4-bacak |
| 20 | Durum LED (Arıza/E-Stop) | 5mm LED Kırmızı | EE | 2 | 0,78 TL | 1,56 TL | https://www.direnc.net/5mm-led-kirmizi |
| 21 | Durum LED (Aktif + PWM) | 5mm LED Yeşil | EE | 2 | 0,78 TL | 1,56 TL | https://www.direnc.net/5mm-led-yesil |
| 22 | Direnç 1K (min 50) | 1K 1/4W Direnç | EE | 50 | 0,23 TL | 11,50 TL | https://www.direnc.net/1k-14w-direnc |
| 23 | Direnç 10K (min 50) | 10K 1/4W Direnç | EE | 50 | 0,23 TL | 11,50 TL | https://www.direnc.net/10k-14w-direnc |
| 24 | Buzzer Sürücü MOSFET (Mevcut Stok) | 2N7000 N-Kanal Küçük Sinyal MOSFET TO-92 (Q2, 1=S 2=G 3=D) | EE | 1 | - | - | - |
| 25 | Alarm Buzzer | 5V Aktif Buzzer (BZ1) | EE | 1 | - | - | - |
| 26 | Direnç 4.7K | 4.7K 1/4W Direnç (AN0 V_in bölücü R9 + AN1 V_drain bölücü R11) | EE | 2 | - | - | - |
| 27 | Direnç 2.2K | 2.2K 1/4W Direnç (AN0 R10 + AN1 R17; ikinci 2.2K yoksa AN1'de 10K/4.7K kullanılabilir) | EE | 2 | - | - | - |