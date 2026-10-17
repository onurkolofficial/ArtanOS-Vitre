# Komut Satırı (CLI) Parametre ve Komut Oluşturma Rehberi

Bu kılavuz, `VitreApplication` mimarisini kullanarak **Artan Linux** yerel uygulamalarında **Komut Satırı Arayüzü (CLI)** argümanlarının nasıl tanımlanacağını, işleneceğini ve başsız (headless) terminal komutlarının nasıl oluşturulacağını açıklar.

---

## 1. Genel Bakış ve Dahili Standart Parametreler

`VitreApplication` sınıfını miras alan her uygulama, tek bir satır dahi ek kod yazmadan sistem genelindeki standart komut satırı argümanlarını otomatik olarak kazanır.

```bash
python src/uygulamam/main.py --help
```

### Otomatik Desteklenen Parametreler:
| Parametre | Açıklama | Örnek |
| :--- | :--- | :--- |
| `-h`, `--help` | Uygulama açıklamasını, sürümünü ve kullanılabilir bayrakları listeler | `vitre-app --help` |
| `-v`, `--version` | Uygulama sürüm bilgisini yazdırır ve çıkar | `vitre-app --version` |
| `--theme {dark,light,system}` | Oturum için belirli bir renk temasını zorlar | `vitre-app --theme light` |
| `--locale LOCALE` | Belirtilen dil koduna göre arayüzü başlatır | `vitre-app --locale tr` |
| `--debug` | Ayrıntılı hata ayıklama günlüklerini etkinleştirir | `vitre-app --debug` |
| `files ...` | Uygulamaya gönderilen dosya yollarını yakalar | `vitre-notepad dosya.txt` |

---

## 2. Özel CLI Parametreleri Ekleme

Uygulamanıza özel seçenekler, bayraklar veya alt modlar eklemek için `_create_arg_parser()` metodunu override edin:

```python
import argparse
from src.vitre_ui import VitreApplication

class OzelUygulama(VitreApplication):
    def _create_arg_parser(self) -> argparse.ArgumentParser:
        # 1. Dahili bayrakları miras alın (--help, --version, --theme vb.)
        parser = super()._create_arg_parser()

        # 2. Seçenekli parametre ekleme
        parser.add_argument(
            "--mode",
            choices=["normal", "advanced", "compact"],
            default=None,
            help="Başlangıç görünüm modu"
        )

        # 3. Mantıksal bayrak (boolean flag) ekleme
        parser.add_argument(
            "--read-only",
            action="store_true",
            help="Düzenleyiciyi salt okunur modda aç"
        )

        # 4. Değer alan parametre ekleme
        parser.add_argument(
            "--port",
            type=int,
            default=8080,
            help="Özel dinleme portu"
        )

        return parser
```

### Ayrıştırılan Argümanlara Yaşam Döngüsünde Erişme:
İşlenen argümanlar `self._parsed_args` nesnesi içinde saklanır:

```python
def on_start(self):
    if self._parsed_args:
        if self._parsed_args.read_only:
            self.main_window.set_read_only(True)
        if self._parsed_args.mode:
            self.main_window.set_view_mode(self._parsed_args.mode)
```

---

## 3. Başsız (Headless) / Yalnızca Terminal Modu (GUI Açmadan Çalıştırma)

Bazı durumlarda bir uygulamanın grafik pencere açmadan doğrudan terminalde bir işlemi yapıp çıkması gerekir (örneğin: `vitre-calculator --c "(2x10)/4"` doğrudan sonucu yazdırmalıdır veya `vitre-files --info <dizin>` dizin özetini basmalıdır).

Grafik pencere oluşturulmadan önce komutları yakalamak için `run()` metodunu özelleştirin:

```python
import sys
from typing import Optional, List

class HizliHesaplayiciApp(VitreApplication):
    def _create_arg_parser(self) -> argparse.ArgumentParser:
        parser = super()._create_arg_parser()
        parser.add_argument(
            "-c", "--calc", "--c",
            dest="cli_calc",
            nargs="*",
            help="Terminalde doğrudan hesaplama yap (Örn: --c '(2x10)/4')"
        )
        return parser

    def run(self, argv: Optional[List[str]] = None) -> int:
        args = self.parse_arguments(argv)

        # Başsız CLI modu tetiklendi mi kontrol edin
        if args and args.cli_calc is not None:
            ifade = " ".join(args.cli_calc).strip()
            try:
                # GUI penceresi açılmadan doğrudan terminale hesaplama sonucunu basın
                sonuc = matematik_hesapla(ifade)
                print(sonuc)
                return 0  # Temiz terminal çıkış kodu
            except Exception as e:
                print(f"Hata: {e}", file=sys.stderr)
                return 1

        # Fallback: Normal akrilik masaüstü arayüzünü (GUI) başlatın
        return super().run(argv)
```

---

## 4. Tekil Oturumda (Single-Instance) Gelen CLI Argümanlarını Yakalama

`single_instance=True` etkin olduğunda, uygulama açıkken terminalden aynı uygulamanın tekrar çağrılması durumunda yeni argümanlar yerel IPC (`SingleInstanceGuard`) üzerinden ilk ana pencereye iletilir.

Açık pencere üzerinde gelen argümanları işlemek için `on_new_instance(args, cwd)` kancasını uygulayın:

```python
def on_new_instance(self, args: List[str], cwd: str) -> None:
    # 1. Mevcut pencereyi öne ve ekrana getirin
    super().on_new_instance(args, cwd)

    # 2. Gelen bayrakları kontrol edin
    for i, arg in enumerate(args):
        if arg == "--mode" and i + 1 < len(args):
            yeni_mod = args[i + 1]
            self.main_window.set_mode(yeni_mod)
        elif arg == "--reload":
            self.main_window.yeniden_yukle()
```

---

## 5. Dosya İlişkilendirmesi ve Argümanlar

Kullanıcı dosya yöneticisinden çift tıkladığında ya da terminalden `vitre-app /yol/belge.txt` yazdığında:
- İlk açılışta dosya `on_open_file(file_path)` kancasına düşer.
- İkinci açılışta `on_new_instance()` üzerinden dosya yakalanır ve yine `on_open_file()` çağrılır.

```python
def on_open_file(self, file_path: str) -> None:
    print(f"Açılan dosya: {file_path}")
    self.main_window.tab_widget.yeni_sekmede_ac(file_path)
```
