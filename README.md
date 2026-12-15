# microcomputer-project

PIC16F877A-IP (DIP-40) mikrokontrolcüsü tabanlı ortak donanım, Assembly firmware ve Python host yazılımı monoreposu.

Bu proje üç bağımlı geliştirme katmanını tek bir Git deposunda birleştirir:
- **Donanım (`hardware/`):** KiCad 10.0 ile şematik ve PCB tasarımı.
- **Firmware (`firmware/`):** MPLAB X IDE ile PIC16F877A Assembly kodu.
- **Yazılım (`software/`):** PC tarafı Python seri haberleşme, veri işleme ve kontrol uygulaması.

---

## 1. Son Kullanıcı ve Kurulum Rehberi

### Gereksinimler

| Katman | Araç | Sürüm / Not |
| --- | --- | --- |
| Donanım | KiCad | `10.0` (doğrulanan CLI sürümü: `10.0.8`) |
| Firmware | MPLAB X IDE | Ekip genelinde tek assembler ailesi (`MPASM` veya `XC8 pic-as`) |
| Yazılım | Python | `3.10+` ve sanal ortam (`venv`) |
| Sürüm Kontrolü | Git | `2.30+` |

### Depoyu Klonlama

```bash
git clone https://github.com/Nylord5578ygt/microcomputer-project.git
cd microcomputer-project
```

### Donanım Projesini Açma ve Görsel Doğrulama

1. KiCad 10.0 uygulamasını başlatın.
2. `File -> Open Project` menüsünden `hardware/kicad/micro.kicad_pro` dosyasını açın.
3. Şematik Düzenleyici (`micro.kicad_sch`) içinde `U1` (`PIC16F877A-IP`, DIP-40) sembolünün ve güç sembollerinin eksiksiz yüklendiğini doğrulayın.
4. Komut satırından araç kurulumunu doğrulamak için Linux dağıtımlarında (Arch, Ubuntu/Debian, Fedora):

```bash
kicad-cli --version
python3 --version
git status
```

### Kaldırma ve Temizlik

Depo sistem genelinde bir servis veya çekirdek modülü kurmaz. Çalışma kopyasını kaldırmak için yerel depo klasörünü silmek yeterlidir:

```bash
rm -rf microcomputer-project
```

### Temel Sorun Giderme

- **KiCad sürüm uyarısı:** Şematik ve PCB dosyaları KiCad `10.0` biçimindedir. KiCad 8/9 sürümleri dosyayı açamaz; KiCad 10.0+ kurulumu gerekir.
- **Kilitli proje dosyası (`~micro.kicad_pro.lck`):** KiCad beklenmedik şekilde kapandıysa kilit dosyası kalabilir. KiCad kapalıyken yalnızca yerel kilit dosyasını silin; bu dosya `.gitignore` tarafından hariç tutulur.

---

## 2. Geliştirici Rehberi

### Depo Mimarisi

```text
microcomputer-project/
├── hardware/
│   ├── kicad/                 # KiCad 10.0 proje, şematik ve PCB dosyaları
│   │   ├── micro.kicad_pro
│   │   ├── micro.kicad_sch
│   │   ├── micro.kicad_pcb
│   │   └── libs/              # Projeye özel .kicad_sym ve .pretty/ kütüphaneleri
│   └── exports/               # Kararlı şema PDF'i veya BOM çıktıları
├── firmware/                  # MPLAB X IDE projesi (pic16f877a.X/ eklenecek)
├── software/
│   ├── src/                   # Python haberleşme protokolü ve arayüz modülleri
│   └── tests/                 # Protokol ve birim testleri
├── docs/
│   ├── pinout.md              # PIC16F877A pin - KiCad net eşleşmesi (tek kaynak)
│   ├── protocol.md            # PIC <-> Python haberleşme sözleşmesi (tek kaynak)
│   └── diagrams/              # Blok diyagramlar ve mimari çizimler
├── AGENTS.md                  # 6 kişilik ekip için ortak yapay zeka ajan kuralları
├── .gitignore
├── LICENSE
└── README.md
```

### Donanım - Firmware - Yazılım Akışı

1. **Donanım (`hardware/kicad/`):** Pin bağlantıları, güç/reset ve saat devresi şemada tasarlanır, ERC çalıştırılır ve değişiklikler `docs/pinout.md` tablosuna işlenir.
2. **Firmware (`firmware/`):** `docs/pinout.md` ve `docs/protocol.md` referans alınarak PIC16F877A Assembly modülleri geliştirilir. Derlenmiş `.hex` çıktıları Git geçmişine eklenmez, sürüm etiketlerinde GitHub Releases altında yayınlanır.
3. **Yazılım (`software/`):** Seri port yolu kod içine sabitlenmeden (`CLI` parametresi veya ortam değişkeni ile) `docs/protocol.md` sözleşmesine uygun istemci ve testler yazılır.

### 6 Kişilik Ekip İçin Git İş Akışı

- `main` dalına doğrudan commit veya push yapılmaz; tüm değişiklikler özellik dalı üzerinden Pull Request (PR) ile birleştirilir.
- Dal adları etkilenen katmana göre önek alır:
  - Donanım: `hw/power-supply`, `hw/clock-reset`, `hw/uart-interface`
  - Firmware: `fw/init-project`, `fw/uart-driver`, `fw/adc-read`
  - Python yazılımı: `sw/serial-client`, `sw/cli-monitor`
  - Dokümantasyon: `docs/pinout-update`, `docs/protocol-spec`
- Commit mesajları kısa, emir kipinde, İngilizce ve katman önekli yazılır (`hw:`, `fw:`, `sw:`, `docs:`, `chore:`).
- **KiCad paralel çalışma kuralı:** `.kicad_sch` ve `.kicad_pcb` dosyalarında aynı anda yalnızca tek geliştirici düzenleme yapar. Çalışmaya başlamadan önce güncel `main` dalı çekilir ve küçük PR açılır.

### İlk Uzak Depoya Gönderme (Repo Sahibi İçin)

GitHub üzerinde `Nylord5578ygt/microcomputer-project` adında boş bir repo (README/gitignore/lisans eklemeden) oluşturduktan sonra yerel depoyu bağlayıp gönderin:

```bash
git remote add origin https://github.com/Nylord5578ygt/microcomputer-project.git
git push -u origin main
```

Devre tasarımına başlamak için `main` üzerinden özellik dalı açın:

```bash
git checkout -b hw/power-clock-reset
```

### Genişletme Kuralları

- **KiCad özel kütüphaneleri:** Yeni sembol veya footprint eklendiğinde `hardware/kicad/libs/` altına yerleştirin ve `sym-lib-table` / `fp-lib-table` içinde yolları `${KIPRJMOD}/libs/...` şeklinde göreceli tanımlayın.
- **MPLAB X projesi:** Proje `firmware/pic16f877a.X/` altına kurulduğunda yalnızca kaynak dosyalar (`.asm`, `.inc`), `Makefile`, `nbproject/project.xml` ve `nbproject/configurations.xml` takip edilir.
- **Python ortamı:** Bağımlılıklar `software/pyproject.toml` veya `software/requirements.txt` içinde sabit sürümlerle tanımlanır; sanal ortam `.venv/` içinde tutulur.

---

## 3. Yapay Zeka Ajanları İçin Hızlı Referans

Bu depoda çalışan tüm kodlama ajanları oturum başında kök dizindeki `AGENTS.md` dosyasını okumalı ve aşağıdaki spesifikasyona göre hareket etmelidir.

### Teknik Spesifikasyon Tablosu

| Parametre | Değer |
| --- | --- |
| Hedef MCU | Microchip `PIC16F877A-IP` (DIP-40, 8-bit Mid-Range PIC) |
| Bellek | 8K x 14-bit Flash, 368 B SRAM, 256 B EEPROM |
| KiCad Sürümü | `10.0` (format: `kicad_sch 20260306`, `kicad_pcb 20260206`) |
| Şematik Dosyası | `hardware/kicad/micro.kicad_sch` |
| PCB Dosyası | `hardware/kicad/micro.kicad_pcb` |
| Proje Dosyası | `hardware/kicad/micro.kicad_pro` |
| Tek Doğruluk Kaynakları | `docs/pinout.md`, `docs/protocol.md` |
| Varsayılan Dal | `main` |
| Lisans | MIT (`LICENSE`) |

### Deterministik Doğrulama Komutları

| Amaç | Komut | Beklenen Çıktı / Durum |
| --- | --- | --- |
| Çalışma dizini temizliği | `git status --short` | Boş çıktı (temiz çalışma ağacı) |
| Takip edilen dosya kontrolü | `git ls-files` | `.kicad_prl`, `*-backups/`, `*.lck`, `.hex`, `.venv` içermez |
| KiCad CLI doğrulaması | `kicad-cli --version` | `10.0.x` sürüm çıktısı ve çıkış kodu `0` |
| Şematik ERC raporu | `kicad-cli sch erc --output /tmp/erc.rpt hardware/kicad/micro.kicad_sch` | `/tmp/erc.rpt` oluşturulur ve tüm elektrik kuralları listelenir |

### Tanısal Sorun Giderme Matrisi

| Belirti | Olası Neden | Çözüm |
| --- | --- | --- |
| `git status` içinde `micro.kicad_prl` veya `micro-backups/` görünüyor | Dosya `.gitignore` öncesinde yanlışlıkla indekse eklenmiş | `git rm --cached` ile takipten çıkarın, yerel dosyayı koruyun |
| Ekip arkadaşında özel KiCad sembolü bulunamıyor | Kütüphane tablosunda makineye özel mutlak yol kullanılmış | `sym-lib-table` / `fp-lib-table` yolunu `${KIPRJMOD}/libs/...` yapın |
| PIC16F877A `PORTA`/`PORTE` dijital giriş okumuyor | Reset sonrası pinler varsayılan olarak analog modda | Bank 1 içinde `ADCON1` kaydedicisini dijital moda yapılandırın |
| `RB3` pini beklenmedik şekilde reset veya giriş hatası veriyor | Düşük voltaj programlama (`LVP`) konfigürasyon biti açık | `CONFIG` içinde `LVP` bitini kapatın |
| Python seri port bağlantısı başka bilgisayarda hata veriyor | Port adı (`/dev/ttyUSB0`, `COM3`) koda sabit yazılmış | Port yolunu CLI argümanı veya ortam değişkeninden okuyun |
