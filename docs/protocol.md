# PIC16F877A - Python Haberleşme Protokolü

Bu belge, `firmware/` (PIC16F877A Assembly) ile `software/` (Python host uygulaması) arasındaki haberleşme sözleşmesinin tek doğruluk kaynağıdır.

## 1. Mevcut Durum

Proje ilk donanım şematik tasarımı aşamasındadır. Donanım tarafındaki seri arayüz devresi (örneğin USB-UART dönüştürücü veya MAX232 hattı) ve osilatör frekansı kesinleştiğinde haberleşme parametreleri ve paket yapısı bu belgede dondurulacaktır.

## 2. Donanım Katmanı Referansı (PIC16F877A USART)

PIC16F877A dahili senkron/asenkron seri haberleşme modülüne (USART) sahiptir:

| Donanım Öğesi | Kaydedici / Pin | Bank | Açıklama |
| --- | --- | --- | --- |
| Verici Pini | `RC6 / TX` (Pin 25) | `TRISC<6>` (Bank 1) | USART asenkron veri çıkışı |
| Alıcı Pini | `RC7 / RX` (Pin 26) | `TRISC<7>` (Bank 1) | USART asenkron veri girişi |
| Baud Rate Üreteci | `SPBRG` | Bank 1 | `Fosc` ve `BRGH` bitine göre hesaplanır |
| Gönderim Kontrolü | `TXSTA` | Bank 1 | `TXEN`, `SYNC`, `BRGH`, `TRMT` bitleri |
| Alım Kontrolü | `RCSTA` | Bank 0 | `SPEN`, `CREN`, `FERR`, `OERR` bitleri |
| Veri Kaydedicileri | `TXREG` / `RCREG` | Bank 0 | Gönderilecek ve alınan 8-bit veri baytları |

## 3. Sözleşme Güncelleme Kuralı

Protokol tanımlandığında ve her değişiklik yapıldığında aşağıdaki başlıkların tamamı bu belgede açıkça sabitlenmelidir:

1. **Hat Parametreleri:** Baud rate, veri biti, eşlik (parity), dur biti (stop bit) ve seçilen `Fosc` için `SPBRG` değeri ile baud hata yüzdesi.
2. **Çerçeve Formatı:** Başlangıç baytı, komut kimliği, veri uzunluğu, yük (payload), hata kontrol baytı (örneğin XOR veya toplamsal checksum) ve bitiş baytı.
3. **Komut Tablosu:** Host-to-PIC ve PIC-to-Host komut kodları, parametre boyutları ve yanıt süreleri.
4. **Hata Yönetimi:** `OERR` / `FERR` donanım hatalarının PIC tarafında temizlenme prosedürü ve Python tarafındaki zaman aşımı / yeniden deneme davranışı.
5. **Doğrulama:** Her protokol güncellemesinde `software/tests/` altında çerçeve kodlama/çözme birim testleri eklenir.
