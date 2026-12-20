# AGENTS.md

Bu dosya, 6 kişilik geliştirme ekibi tarafından ortak yürütülen PIC16F877A tabanlı mikrobilgisayar projesi için tüm yapay zeka kodlama ajanlarının (Antigravity, Cursor, Codex, Claude Code vb.) uyacağı ortak bağlamı, mimari kararları ve çalışma kurallarını tanımlar.

## 1. Proje Özeti ve Mevcut Durum

- **Hedef Mikrokontrolcü:** Microchip `PIC16F877A-IP` (DIP-40, 8K x 14-bit Flash, 368 B SRAM, 256 B EEPROM).
- **Ekip Yapısı:** 6 geliştirici ortak tek bir GitHub monoreposu üzerinde çalışır.
- **Geliştirme Katmanları:**
  - **Donanım (`hardware/`):** KiCad 10.0 ile şematik ve PCB tasarımı.
  - **Firmware (`firmware/`):** MPLAB X IDE ile PIC16F877A Assembly geliştirme.
  - **Yazılım (`software/`):** PC/host tarafı Python uygulaması (seri haberleşme, veri işleme, test ve arayüz).
- **Mevcut Durum:** Monorepo iskeleti (`hardware/`, `firmware/`, `software/`, `docs/`), breadboard prototipi şeması (`hardware/kicad/micro.kicad_sch`, Rev 2.0; 0 ERC hatası), Assembly firmware (`firmware/pic16f877a.X/src/main.asm`) ve Python GUI/protokol testleri (`software/`) tam senkronize haldedir. Güncel donanım mimarisi: tek `+5V` besleme, `4.000 MHz` `XT` kristal, `YL-40 PCF8591` I2C DAC (`0x48`, `0..255` -> `0..4.65 V`) ile doğrudan `IRF540N` Gate sürümü (`R3=1k`, `R8=10k`, `C11=100nF`, `Source=GND`) + Drain üstünde `1R 5W` yük/ölçüm direnci (`AN1` `4.7k/2.2k` Drain gerilim bölücü ile `I=(V_DUT-V_DRAIN)/1R`, op-amp MOSFET sürmede kullanılmaz), Aktif-LOW `5V` güvenlik rölesi (`RB2`: `0V=ON`, `5V=OFF`, `R20=10k` boot pull-up), `LM35DZ` + `LM358P U2B` x2 sıcaklık ölçümü (`U2A` GND takipçi), `CH340` `5V` USB-UART (`9600 8N1`), doğrudan `RC2/CCP1` PWM LED ve doğrudan Gate'li `2N7000` (`R27=10k` G-S) buzzer sürücüsü. Tüm pin, protokol ve BOM detayları `docs/pinout.md`, `docs/protocol.md` ve `docs/proje.md` dosyalarındadır.

## 2. Monorepo Klasör Yapısı

Tüm yeni dosyalar ve modüller aşağıdaki standart yapıya göre yerleştirilir:

```text
microcomputer-project/
├── hardware/
│   ├── kicad/                 # KiCad proje dosyaları (.kicad_pro, .kicad_sch, .kicad_pcb)
│   │   ├── sym-lib-table      # Özel sembol kütüphanesi tablosu (kullanılırsa)
│   │   ├── fp-lib-table       # Özel footprint kütüphanesi tablosu (kullanılırsa)
│   │   └── libs/              # Projeye özel .kicad_sym ve .pretty/ kütüphaneleri
│   └── exports/               # Yalnızca kararlı şema PDF'i veya BOM (isteğe bağlı)
├── firmware/
│   └── pic16f877a.X/          # MPLAB X IDE proje klasörü
│       ├── Makefile
│       ├── nbproject/
│       │   ├── configurations.xml
│       │   └── project.xml
│       └── src/               # Assembly kaynak (.asm) ve başlık (.inc) dosyaları
├── software/
│   ├── pyproject.toml         # veya requirements.txt (sürüm sabitlenmiş bağımlılıklar)
│   ├── src/                   # Python kaynak kodları (protokol, seri port, arayüz)
│   └── tests/                 # Protokol ve birim testleri
├── docs/
│   ├── pinout.md              # PIC16F877A port/pin - KiCad net eşleşmesi
│   ├── protocol.md            # PIC <-> Python haberleşme protokolü
│   └── diagrams/              # Blok diyagramlar ve mimari çizimler
├── AGENTS.md
├── .gitignore
├── LICENSE
└── README.md
```

Repo köküne geçici script, derleme çıktısı, yedek klasörü veya kişisel araç dosyası bırakılmaz.

## 3. 6 Kişilik Ekip İçin Git ve İş Akışı Kuralları

### Branch Stratejisi
- `main` dalı her zaman temiz ve derlenebilir durumda tutulur; doğrudan commit veya push yapılmaz.
- Her görev için katman önekli yeni bir özellik dalı açılır ve Pull Request (PR) ile `main` dalına birleştirilir:
  - Donanım: `hw/power-supply`, `hw/uart-interface`
  - Firmware: `fw/uart-tx`, `fw/adc-driver`
  - Python yazılımı: `sw/serial-client`, `sw/gui-panel`
  - Dokümantasyon: `docs/pinout-table`, `docs/protocol-spec`

### Commit Mesajları ve Kimlik Hijyeni
- Commit mesajları kısa, emir kipinde, İngilizce ve katman önekli yazılır:
  - `hw: add 20MHz crystal and MCLR pull-up circuit`
  - `fw: implement 9600 baud UART transmit routine`
  - `sw: add serial telemetry frame parser`
  - `docs: update PORTC pin assignments`
- Her geliştirici kendi yerel Git kimliği ile commit atar. Başka ekip üyelerinin kişisel bilgileri veya gerçek e-posta adresleri repoya yazılmaz.
- Commit mesajlarına ve PR açıklamalarına yapay zeka asistanı referansı veya `Co-authored-by` satırı eklenmez.

### KiCad Paralel Çalışma Kuralı (Çakışma Önleme)
- `.kicad_sch` ve `.kicad_pcb` dosyalarında aynı anda birden fazla kişinin düzenleme yapması çözülmesi zor merge conflict üretir.
- Aynı anda yalnızca bir geliştirici şematik veya PCB düzenler; çalışmaya başlamadan önce güncel `main` dalı çekilir ve değişiklik küçük bir PR ile hızlıca birleştirilir.

### Derlenmiş Çıktılar ve Sürümler
- Kararlı sürümlerde (`v0.1.0`, `v1.0.0`) etiket açılır; derlenmiş `.hex` dosyası, şema PDF'i, BOM listesi ve PCB Gerber arşivi Git geçmişini şişirmek yerine GitHub Releases altında yayınlanır.

## 4. Katman Bazlı Teknik Kurallar

### 4.1 Donanım (KiCad 10.0)
- **Takip edilecek dosyalar:** `.kicad_pro`, `.kicad_sch`, `.kicad_pcb`, `sym-lib-table`, `fp-lib-table` ve `libs/` içindeki özel kütüphaneler.
- **Asla commit edilmeyecek dosyalar:** `*-backups/`, `*.lck`, `~*.lck`, `*.kicad_prl`, `fp-info-cache`, `*.bak`, `*.bck`, `*-cache.lib`, `*.dsn`, `*.ses`, `*_autosave-*`.
- Özel sembol veya footprint eklendiğinde kütüphane yolları her zaman `${KIPRJMOD}` ile göreceli tanımlanır; makineye özel mutlak yol kullanılmaz.
- Şematik değişikliği sonrası ERC, PCB değişikliği sonrası DRC çalıştırılması önerilir.

### 4.2 Firmware (MPLAB X IDE ve PIC16F877A Assembly)
- **Takip edilecek dosyalar:** `.asm`, `.inc`, proje kökündeki `Makefile`, `nbproject/project.xml`, `nbproject/configurations.xml`.
- **Asla commit edilmeyecek dosyalar:** `**/nbproject/private/`, `**/nbproject/Makefile-*.mk`, `**/nbproject/Makefile-genesis.properties`, `**/nbproject/Package-*.bash`, `**/build/`, `**/dist/`, `**/debug/`, `**/disassembly/`, `**/funclist`, `*.o`, `*.d`, `*.p1`, `*.err`, `*.lst`, `*.map`, `*.cof`, `*.elf`, `*.hex`, `*.sym`, `*.sdb`, `*.hxl`, `*.mum`, `*.cmf`.
- **Assembler uyumu:** MPLAB X v5.35 ve öncesi `MPASM`, v5.40 ve sonrası `XC8 (pic-as)` kullanır. Ajan yeni Assembly kodu yazmadan önce `firmware/` içindeki mevcut proje dosyalarını kontrol etmeli ve aynı assembler sözdizimini kullanmalıdır; henüz proje oluşturulmadıysa kullanıcıya hangi assembler sürümünün kullanılacağını sormalıdır.
- **PIC16F877A Assembly güvenlik kuralları:**
  - SFR ve RAM erişimlerinde bank geçişleri (`BANKSEL` veya `STATUS` RP0/RP1) açıkça yönetilir (`TRISA`–`TRISE`, `ADCON1`, `SPBRG`, `TXSTA` Bank 1; `PORTA`–`PORTE`, `RCSTA`, `TXREG`, `RCREG` Bank 0).
  - `PORTA` ve `PORTE` reset sonrası analog giriş modundadır; dijital I/O kullanımı öncesinde `ADCON1` doğru yapılandırılır.
  - Kesme servis rutininde (ISR, adres `0x0004`) `W`, `STATUS` ve gerekirse `PCLATH` kaydedicileri güvenli şekilde saklanıp geri yüklenir.
  - `CONFIG` bitleri (osilatör modu, `WDT`, `PWRTE`, `BODEN`, `LVP`) kaynak kodda açıkça tanımlanır (`RB3` genel amaçlı pin olarak kullanılacaksa `LVP` kapalı tutulur).
  - Zamanlama, gecikme döngüsü ve UART baud rate hesapları kullanılan kristal frekansına (`Fosc`, komut çevrimi `Fosc / 4`) göre yorum satırında belgelenir.

### 4.3 Yazılım (Python)
- **Asla commit edilmeyecek dosyalar:** `.venv/`, `venv/`, `__pycache__/`, `*.py[cod]`, `*.egg-info/`, `.pytest_cache/`, `.mypy_cache/`, `.vscode/`, `.idea/`.
- Bağımlılıklar `pyproject.toml` veya `requirements.txt` içinde sabit sürümlerle yönetilir.
- Ekip üyeleri farklı işletim sistemleri (Linux, Windows, macOS) kullanabileceği için seri port yolu (`/dev/ttyUSB0`, `/dev/ttyACM0`, `COM3`) koda sabit yazılmaz; CLI parametresi, ortam değişkeni veya yapılandırma dosyası ile verilir.
- Haberleşme protokolü/seri port katmanı ile kullanıcı arayüzü (CLI/GUI) ayrı modüllerde tutulur; paket ayrıştırma ve doğrulama fonksiyonları için `software/tests/` altında testler yazılır.

## 5. Tek Referans Noktası (Donanım - Firmware - Python Senkronizasyonu)

Üç katman arasında uyumsuzluk çıkmaması için aşağıdaki iki dosya tek doğruluk kaynağı kabul edilir:

1. **`docs/pinout.md`:** PIC16F877A üzerindeki `PORTA`–`PORTE` pinlerinin işlevleri, yönleri (giriş/çıkış/analog/çevre birimi), bağlı KiCad net adları, kristal frekansı ve `CONFIG` bitleri burada tutulur. Şematikte bir pin değiştiğinde bu dosya ve `firmware/` tanımları birlikte güncellenir.
2. **`docs/protocol.md`:** PIC ile Python arasındaki haberleşme parametreleri (baud rate, veri/eşlik/dur biti, paket başlık ve bitiş baytları, komut kodları, hata kontrol yöntemi) burada tanımlanır. Assembly ve Python tarafı bu sözleşmeye birebir uyar.

Ajan, pin ataması, osilatör frekansı veya haberleşme paket yapısı konusunda tahminde bulunmaz; önce `docs/pinout.md`, `docs/protocol.md` ve `hardware/kicad/micro.kicad_sch` dosyalarını okur, bilgi henüz belirlenmemişse geliştiriciye sorar.

## 6. Ajan Çalışma ve İletişim Kuralları

### Göreve Başlama Kontrol Listesi
Her oturumda işe başlamadan önce ajan şu sırayı izler:
1. Mevcut klasör yapısını ve Git durumunu (`git status`, `git branch`) kontrol eder; `main` dalı üzerindeyse yeni özellik dalı açılmasını önerir.
2. İlgili dokümanları (`README.md`, `docs/pinout.md`, `docs/protocol.md`) ve çalışılacak katmandaki dosyaları okur.
3. Netleşmemiş teknik seçimleri (osilatör frekansı, assembler aracı, seri port protokolü, çevre birimi bağlantıları) varsaymak yerine geliştiriciye sorar.

### Değişiklik ve Kalite Standartları
- **Dil:** Geliştiriciyle iletişimde açık ve teknik Türkçe kullanılır; kod, dosya/klasör isimleri, tanımlayıcılar ve commit mesajları İngilizce yazılır.
- **Kapsam disiplini:** Yalnızca istenen katmanda değişiklik yapılır; diğer ekip arkadaşlarının çalıştığı dosyalarda ilgisiz yeniden biçimlendirme veya toplu değişiklik yapılmaz.
- **Dokümantasyon hijyeni:**
  - `README.md`, `docs/` ve diğer Markdown dosyalarında kesinlikle emoji kullanılmaz.
  - Tracked dosyalarda yarım bırakılmış şablon veya eksik yer tutucu bırakılmaz.
  - `README.md` dosyası üç hedef kitleye hitap edecek şekilde güncel tutulur: kurulum ve kullanım adımları (son kullanıcı), mimari ve sıfırdan derleme yönergeleri (geliştiriciler) ve donanım/pin/protokol özet tabloları (hızlı referans ve ajanlar).
- **Doğrulama:** Yapılan değişiklikten sonra mümkün olan doğrulamalar çalıştırılır (Python testleri, KiCad dosya bütünlüğü, git diff kontrolü). Ortamda MPLAB X veya fiziksel donanım olmadığı için derleme/test yapılamıyorsa bu durum açıkça raporlanır.
- **Temizlik:** Görev sonunda `.gitignore` kurallarına aykırı kilit, yedek veya derleme dosyası oluşturulmadığı kontrol edilir.
