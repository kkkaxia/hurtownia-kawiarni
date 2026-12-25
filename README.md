<a id="readme-top"></a>

<p align="right"><b>Polski</b> | <a href="README.en.md">English</a></p>

<img src="docs/banner.png" alt="Baner z tytułem projektu i tabelą z raportu Power BI: utarg według dnia tygodnia i godziny" width="100%">

[![CI](https://img.shields.io/github/actions/workflow/status/kkkaxia/hurtownia-kawiarni/ci.yml?style=for-the-badge&label=CI&color=1e2648)](https://github.com/kkkaxia/hurtownia-kawiarni/actions/workflows/ci.yml)
![Data Mining ISI 2.5](https://img.shields.io/badge/Data_Mining-ISI_2.5-1e2648?style=for-the-badge)
![Politechnika Lubelska](https://img.shields.io/badge/Politechnika-Lubelska-1e2648?style=for-the-badge)
[![Licencja MIT](https://img.shields.io/badge/licencja-MIT-b5470f?style=for-the-badge)](LICENSE)

# Hurtownia danych sieci kawiarni

Hurtownia danych dla sieci 8 kawiarni. Pomaga ustalić, jakie zestawy z kawą sprzedawać, gdzie i kiedy, żeby nie zabrakło surowców.

[Dokumentacja PDF](docs/dokumentacja.pdf) | [Prezentacja](docs/prezentacja/DM_ISI_2.5_prezentacja.pdf) | [Raport Power BI](powerbi/Kawiarnie_podglad.pdf) | [Zapytania OLAP](docs/zapytania_olap.md) | [Notebooki](notebooks)

<details>
  <summary><strong>Spis treści</strong></summary>
  <ol>
    <li><a href="#szybki-start">Szybki start</a></li>
    <li>
      <a href="#opis-projektu">Opis projektu</a>
      <ul>
        <li><a href="#zbudowano-z">Zbudowano z</a></li>
      </ul>
    </li>
    <li><a href="#wyniki">Wyniki</a></li>
    <li><a href="#model-danych">Model danych</a></li>
    <li>
      <a href="#uruchomienie">Uruchomienie</a>
      <ul>
        <li><a href="#pojedyncze-kroki">Pojedyncze kroki</a></li>
        <li><a href="#testy">Testy</a></li>
      </ul>
    </li>
    <li><a href="#raport-power-bi">Raport Power BI</a></li>
    <li><a href="#foldery">Foldery</a></li>
    <li><a href="#ograniczenia">Ograniczenia</a></li>
    <li><a href="#zrodla-danych">Źródła danych</a></li>
    <li><a href="#projekt-w-parze">Projekt w parze</a></li>
  </ol>
</details>

### Szybki start

```bash
cp .env.example .env      # w pliku .env wpisać hasło DB_PASSWORD
docker compose up -d      # PostgreSQL
bash uruchom.sh           # macOS i Linux
```

W Windows ostatnie polecenie to `powershell -ExecutionPolicy Bypass -File uruchom.ps1`. Po kilku minutach hurtownia, analizy i wykresy są gotowe. Szczegóły opisuje rozdział [Uruchomienie](#uruchomienie).

## Opis projektu

![Strona raportu Power BI: kiedy i gdzie kawiarnie zarabiają najwięcej](powerbi/podglad/2_kiedy_i_gdzie.png)

Fikcyjna sieć ma kawiarnie w Lublinie, Warszawie, Krakowie i Gdańsku i chce sprzedawać kawę z dodatkiem w niższej cenie. Rabat dostaną jednak także klienci, którzy i tak kupiliby oba produkty, a większa sprzedaż może opróżnić magazyn. Dlatego sprzedaż i stany surowców trafiły do jednej hurtowni i są badane razem.

1. Generator tworzy dwa lata sprzedaży (2024-2025) i celowo dodaje do plików błędy. Pogoda jest rzeczywista.
2. ETL sprawdza dane 15 regułami, poprawia to, co da się odtworzyć, a resztę odrzuca z zapisanym powodem.
3. Hurtownia w PostgreSQL łączy sprzedaż z magazynem i pamięta dawne ceny oraz poziomy klientów (SCD typu 2).
4. Na hurtowni działa 12 zapytań OLAP, reguły asocjacyjne (Apriori i FP-Growth) i prognoza dziennego utargu.
5. Symulator magazynu sprawdza, czy zamawianie według prognozy zmniejszyłoby straty i braki.
6. Wyniki wracają do hurtowni i widać je w raporcie Power BI.

### Zbudowano z

[![Python](https://img.shields.io/badge/Python_3.11+-3776AB?style=for-the-badge&logo=python&logoColor=white)](https://www.python.org/)
[![PostgreSQL](https://img.shields.io/badge/PostgreSQL_18+-4169E1?style=for-the-badge&logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![Docker](https://img.shields.io/badge/Docker_Compose-2496ED?style=for-the-badge&logo=docker&logoColor=white)](https://docs.docker.com/compose/)
[![pandas](https://img.shields.io/badge/pandas-150458?style=for-the-badge&logo=pandas&logoColor=white)](https://pandas.pydata.org/)
[![scikit-learn](https://img.shields.io/badge/scikit--learn-F7931E?style=for-the-badge&logo=scikitlearn&logoColor=white)](https://scikit-learn.org/)
[![mlxtend](https://img.shields.io/badge/mlxtend-5B6776?style=for-the-badge)](https://rasbt.github.io/mlxtend/)
[![Jupyter](https://img.shields.io/badge/Jupyter-F37626?style=for-the-badge&logo=jupyter&logoColor=white)](https://jupyter.org/)
[![Power BI](https://img.shields.io/badge/Power_BI-E8A317?style=for-the-badge)](https://www.microsoft.com/power-platform/products/power-bi)
[![pytest](https://img.shields.io/badge/pytest-0A9EDC?style=for-the-badge&logo=pytest&logoColor=white)](https://docs.pytest.org/)

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

## Wyniki

**Najpopularniejsza para wcale nie jest najlepszym zestawem.** Żeby rabat na Cappuccino z sernikiem się zwrócił, musiałoby z niego skorzystać 38,1% klientów, którzy dziś biorą samą kawę. Przy czarnej kawie z owsianką, granolą lub kanapką z hummusem wystarczy od 2,9% do 3,4%. Najlepiej zacząć na dworcu między 7 a 9 rano. Zysk jest mały: gdyby skorzystało 10% klientów z samą kawą, wszystkie rekomendacje razem dałyby 135 zł miesięcznie.

![Próg opłacalności zestawów](docs/wykresy/set_breakeven.png)

**Prognoza utargu myli się średnio o 338 zł dziennie na lokal.** Średnia z czterech poprzednich takich samych dni tygodnia myli się o 402 zł. Prognozę liczy las losowy, wybrany na walidacji, gdzie mylił się o 305 zł, a regresja liniowa o 344 zł. Oba modele sprawdzono potem na ostatnich trzech miesiącach 2025 roku, których wcześniej nie widziały. Tam różnica jest mała: 338 i 357 zł. Jej 95-procentowy przedział (bootstrap na blokach tygodniowych) sięga od -5 do 44 zł, więc sam test nie rozstrzyga, który model jest lepszy.

**W czasie promocji częściej brakuje surowców, ale strat jest mniej.** Udział dni z brakiem surowca objętego promocją rośnie z 2,4% do 5,5%. Zamawianie według prognozy obniża straty o 9,6%, a przy tym samym zapasie zwiększa braki o 5,7% (ta druga liczba jest niedokładna, zob. [Ograniczenia](#ograniczenia)), dlatego razem z prognozą trzeba podnieść zapas.

<img src="docs/symulacja.gif" alt="Animacja symulacji zamówień od 1 października do 31 grudnia 2025. Zamawianie według prognozy daje na koniec straty niższe o 9,6% i braki wyższe o 5,7%. Do początku grudnia braków było mniej niż przy obecnym sposobie, od 5 grudnia jest ich więcej" width="100%">

Animacja sumuje wartość straconych i brakujących surowców dzień po dniu. W całym kwartale straty spadają z 12 217 do 11 042 zł, a braki rosną z 8 789 do 9 288 zł, ale przez pierwsze dwa miesiące było inaczej. Do 30 listopada zamawianie według prognozy zmniejszyło straty tylko o 141 zł, za to braków też było mniej, o 119 zł. W grudniu model [zaniża utarg w najlepsze dni](docs/wykresy/forecast_vs_actual.png) i od 5 grudnia braków jest już łącznie więcej. Większość oszczędności na stratach, 810 zł, powstała od 24 do 31 grudnia. Te daty i kwoty pochodzą z jednego uruchomienia, a przy innym ziarnie losowym mogą być inne.

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

## Model danych

![Model wymiarowy: 2 tabele faktów i 11 wymiarów](docs/model_wymiarowy.png)

| Tabela faktów | Jeden wiersz to | Liczba wierszy |
|---|---|---:|
| `fact_sales` | pozycja paragonu | 653 483 |
| `fact_stock_daily` | surowiec w jednym lokalu w jednym dniu | 216 376 |

Oba fakty mają wspólne wymiary daty i lokalizacji. Produkty z surowcami łączy tabela receptur `bridge_recipe`. Po każdym ładowaniu działa 16 kontroli spójności i jeśli którakolwiek znajdzie niezgodność, cała transakcja jest wycofywana.

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

## Uruchomienie

Potrzebny jest Python 3.11 lub nowszy i PostgreSQL 18 lub nowszy, lokalny albo w Dockerze.

1. Skopiować `.env.example` jako `.env` i wpisać hasło do bazy w polu `DB_PASSWORD`.
2. Uruchomić bazę. Z Dockerem wystarczy `docker compose up -d`, które bierze hasło z pliku `.env`.
3. Uruchomić cały projekt:

```bash
# Windows
powershell -ExecutionPolicy Bypass -File uruchom.ps1

# macOS i Linux
bash uruchom.sh
```

Skrypt tworzy środowisko `.venv`, zakłada bazę `kawiarnie`, jeśli jej nie ma, i wykonuje wszystkie kroki. Schematy `staging` i `dw` w tej bazie tworzy za każdym razem od nowa.

Szybkie sprawdzenie na 5% paragonów: `uruchom.ps1 --skala 0.05` albo `uruchom.sh --skala 0.05`. Taki przebieg nadpisuje pliki w `data/raw` i `docs`, dlatego lepiej wykonać go na kopii folderu.

### Pojedyncze kroki

Najpierw trzeba włączyć środowisko utworzone przez skrypt:

```bash
source .venv/bin/activate      # macOS i Linux
.venv\Scripts\activate         # Windows
```

| Polecenie | Co robi |
|---|---|
| `python -m kawiarnie pogoda` | sprawdza plik z pogodą, a gdy go nie ma, pobiera dane z Open-Meteo |
| `python -m kawiarnie generuj` | tworzy pliki CSV w `data/raw` |
| `python -m kawiarnie etl` | sprawdza i poprawia dane, ładuje strefę staging |
| `python -m kawiarnie hurtownia` | tworzy schemat `dw`, ładuje wymiary i fakty, sprawdza spójność |
| `python -m kawiarnie analizy` | liczy reguły asocjacyjne, prognozę i rekomendacje |
| `python -m kawiarnie olap` | wykonuje zapytania z `sql/olap` i zapisuje wyniki |
| `python -m kawiarnie raporty` | tworzy wykresy, tabele i liczby do dokumentacji |
| `python -m kawiarnie.animacja` | rysuje `docs/symulacja.gif` z zapisanych wyników symulacji, baza nie jest potrzebna |

### Testy

```bash
source .venv/bin/activate      # macOS i Linux
.venv\Scripts\activate         # Windows
pip install -e ".[dev]"
pytest
```

Testy sprawdzają generator, reguły jakości, hurtownię, obliczenia dla zestawów (lift, próg opłacalności, wybór godzin) oraz partie magazynowe i wielkość zamówienia. Prognoza utargu i symulator zamówień testów nie mają, sprawdzane są tylko liczby pokazane na animacji. Te testy, które potrzebują bazy, korzystają z danych załadowanych przez skrypt.

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>

## Raport Power BI

Raport ma pięć stron. Podgląd wszystkich jest w pliku [Kawiarnie_podglad.pdf](powerbi/Kawiarnie_podglad.pdf), a obrazy w folderze [powerbi/podglad](powerbi/podglad).

- `powerbi/Kawiarnie.pbix` otwiera się w Power BI Desktop w Windows. Dane są w pliku, więc baza nie jest potrzebna.
- `powerbi/Kawiarnie.pbip` to ten sam raport zapisany w plikach tekstowych, bez danych. Pobiera je z bazy `kawiarnie` na `localhost:5432`: najpierw trzeba uruchomić projekt, potem podać dane logowania i kliknąć Odśwież.

## Foldery

| Folder | Zawartość |
|---|---|
| `data/slowniki` | lokale, produkty, receptury, surowce, promocje i historia cen |
| `data/raw` | pliki źródłowe; tworzy je generator, dlatego nie ma ich w repozytorium |
| `src/kawiarnie` | kod w Pythonie: `generator`, `etl`, `mining` i raporty |
| `sql` | schemat staging, schemat hurtowni, ładowanie, kontrola spójności, `olap` |
| `notebooks` | cztery notebooki: EDA, reguły, regresja, rekomendacje |
| `powerbi` | raport Power BI i podgląd stron |
| `docs` | dokumentacja, wykresy, animacja, diagram, wyniki zapytań, prezentacja |
| `tests` | testy generatora, ETL, hurtowni, obliczeń dla zestawów i magazynu |

## Ograniczenia

- Sprzedaż i magazyn są syntetyczne, więc analizy odnajdują zależności zapisane wcześniej w generatorze i nie opisują prawdziwych kawiarni. Założenia generatora są w pliku [docs/zalozenia_generatora.md](docs/zalozenia_generatora.md).
- Model prognozy oceniono na jednym kwartale. Dostaje on rzeczywistą pogodę z danego dnia, a w praktyce znana byłaby tylko jej prognoza.
- Zmiana braków przy zamawianiu według prognozy jest niedokładna, bo zależy od ziarna losowego lasu. Dla 11 ziaren (2025 oraz od 1 do 10) wyniosła od +3,4% do +6,8%, zmiana strat od -8,5% do -10,8%, a średni błąd prognozy od 335 do 340 zł. Za każdym razem strat było mniej, a braków więcej.
- Wynik zależy też od komputera. Z tym samym ziarnem 2025 i tymi samymi wersjami bibliotek na innym komputerze zmiana strat wyszła -9,3% zamiast -9,6%, a zmiana braków +4,1% zamiast +5,7%.
- Prognoza i symulator zamówień nie mają testów automatycznych.
- Marża nie uwzględnia płac, czynszu ani VAT.

<a id="zrodla-danych"></a>

## Źródła danych

- Pogoda: [Open-Meteo](https://open-meteo.com), dane historyczne z lat 2024-2025, licencja CC BY 4.0.
- Sprzedaż, klienci i magazyn: generator z tego repozytorium ze stałym ziarnem losowym.

## Projekt w parze

Projekt zaliczeniowy z przedmiotu Data Mining, przygotowany w parze na Politechnice Lubelskiej w roku akademickim 2026/2027.

W projekcie korzystano z asystenta AI. Z jego pomocą powstały generator danych syntetycznych i skrypty bazy danych. Za treść projektu i jego wyniki odpowiada zespół.

Zmiany między wersjami opisuje [CHANGELOG.md](CHANGELOG.md). Kod jest dostępny na licencji [MIT](LICENSE).

<p align="right">(<a href="#readme-top">powrót na górę</a>)</p>
