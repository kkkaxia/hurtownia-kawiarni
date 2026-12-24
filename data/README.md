# Dane źródłowe

Folder `raw/` zawiera pliki, od których zaczyna się ETL. Są to pliki CSV w kodowaniu UTF-8 z separatorem `;`, kropką dziesiętną i nazwami kolumn w pierwszym wierszu. Puste pole oznacza brak wartości.

Pliki tworzą dwa polecenia:

```
python -m kawiarnie pogoda
python -m kawiarnie generuj
```

Dane sieci kawiarni są syntetyczne: lokale, klienci, pracownicy i paragony zostali wymyśleni, a adresy e-mail mają domenę `example.com`. Rzeczywista jest pogoda z serwisu Open-Meteo, udostępniona na licencji CC BY 4.0. Święta, niedziele handlowe i okresy akademickie w pliku `kalendarz.csv` także odpowiadają prawdziwym datom.

W plikach celowo zostawiono błędy, które wykrywa ETL. Założenia i lista błędów są opisane w `docs/zalozenia_generatora.md`.

## Liczba wierszy

Liczby dotyczą pełnej skali i ziarna losowego 2025. Nie wliczono wiersza z nazwami kolumn.

| Plik | Wiersze | Zawartość | Pochodzenie |
|---|---:|---|---|
| `paragony.csv` | 302 048 | nagłówki paragonów | syntetyczne |
| `pozycje_paragonow.csv` | 656 287 | pozycje paragonów | syntetyczne |
| `magazyn_dzienny.csv` | 216 316 | stan surowca w lokalu na każdy dzień | syntetyczne |
| `klienci.csv` | 2 525 | klienci programu lojalnościowego | syntetyczne |
| `poziomy_klientow.csv` | 8 941 | historia poziomów lojalnościowych | syntetyczne |
| `lokale.csv` | 8 | kawiarnie | syntetyczne |
| `pracownicy.csv` | 48 | pracownicy | syntetyczne |
| `produkty.csv` | 50 | produkty | syntetyczne |
| `cennik.csv` | 86 | ceny produktów z datą zmiany | syntetyczne |
| `surowce.csv` | 37 | surowce | syntetyczne |
| `koszty_surowcow.csv` | 42 | ceny zakupu surowców z datą zmiany | syntetyczne |
| `receptury.csv` | 92 | skład produktów | syntetyczne |
| `promocje.csv` | 17 | promocje i rabaty klubowe | syntetyczne |
| `platnosci.csv` | 4 | sposoby płatności | syntetyczne |
| `kanaly.csv` | 4 | kanały sprzedaży | syntetyczne |
| `zdarzenia.csv` | 26 | zdarzenia, które tłumaczą nietypowe wartości | założenia, a upały z Open-Meteo |
| `kalendarz.csv` | 731 | dni od 1.01.2024 do 31.12.2025 | rzeczywiste daty |
| `pogoda.csv` | 2 924 | pogoda dzienna w czterech miastach | rzeczywiste, Open-Meteo |

## Kolumny

### `paragony.csv`

| Kolumna | Opis |
|---|---|
| `receipt_id` | numer paragonu |
| `store_id` | lokal, od `L01` do `L08` |
| `sold_at` | data i godzina sprzedaży |
| `employee_id` | sprzedawca |
| `customer_id` | klient programu, puste pole przy zakupie anonimowym |
| `payment_id`, `channel_id` | sposób płatności i kanał sprzedaży |
| `card_token` | pseudonim karty płatniczej, puste pole przy gotówce i BLIK |

Kolumna `card_token` pozwala policzyć, jak często wracają klienci spoza programu. Zamiast numeru karty zapisano skrót, więc jest to pseudonimizacja.

### `pozycje_paragonow.csv`

| Kolumna | Opis |
|---|---|
| `receipt_id`, `line_no` | paragon i numer pozycji |
| `product_id` | produkt, od `P001` do `P050` |
| `quantity` | liczba sztuk |
| `unit_price` | cena jednej sztuki w zł, z VAT |
| `discount_amount` | rabat w zł dla całej pozycji |
| `promotion_id` | promocja lub rabat klubowy, puste pole bez rabatu |

### `magazyn_dzienny.csv`

| Kolumna | Opis |
|---|---|
| `date`, `store_id`, `ingredient_id` | dzień, lokal i surowiec |
| `opening_qty` | stan na początku dnia |
| `delivery_qty` | dostawa |
| `usage_qty` | zużycie wynikające ze sprzedaży i receptur |
| `waste_qty` | strata, czyli ilość przeterminowana |
| `closing_qty` | stan na końcu dnia |
| `stockout_time` | godzina, o której zabrakło surowca, puste pole, gdy go nie zabrakło |

Ilości podano w jednostce surowca z pliku `surowce.csv`.

### `klienci.csv` i `poziomy_klientow.csv`

| Kolumna | Opis |
|---|---|
| `customer_id` | numer klienta |
| `first_name`, `last_name`, `email` | wymyślone dane osobowe, które nie trafiają do schematu `dw` |
| `birth_year` | rok urodzenia |
| `city` | miasto |
| `registered_at` | data zapisania się do programu |
| `valid_from` | dzień, od którego obowiązuje poziom |
| `loyalty_level` | poziom: brązowy, srebrny lub złoty |

### `lokale.csv` i `pracownicy.csv`

| Kolumna | Opis |
|---|---|
| `store_id`, `store_name` | numer i nazwa lokalu |
| `city`, `region`, `district` | miasto, województwo i dzielnica |
| `store_type` | typ lokalu: centrum, kampus, galeria lub dworzec |
| `open_from`, `open_to` | godziny otwarcia |
| `employee_id`, `first_name`, `last_name` | numer oraz wymyślone imię i nazwisko pracownika |
| `position` | stanowisko: barista lub kierownik zmiany |
| `hired_at` | data zatrudnienia |

### `produkty.csv` i `cennik.csv`

| Kolumna | Opis |
|---|---|
| `product_id`, `product_name`, `category_name` | numer, nazwa i kategoria produktu |
| `temperature` | napój ciepły lub zimny, puste pole dla pozostałych produktów |
| `season_from`, `season_to` | początek i koniec sezonu w zapisie MM-DD, puste pola dla produktów całorocznych |
| `valid_from` | dzień, od którego obowiązuje cena |
| `unit_price` | cena w zł, z VAT |

### `surowce.csv`, `koszty_surowcow.csv` i `receptury.csv`

| Kolumna | Opis |
|---|---|
| `ingredient_id`, `ingredient_name`, `ingredient_group` | numer, nazwa i grupa surowca |
| `unit` | jednostka: kg, l lub szt |
| `shelf_life_days` | termin ważności w dniach, licząc dzień dostawy |
| `delivery_days` | dni dostaw |
| `pack_size` | wielkość opakowania, do której zaokrągla się zamówienie |
| `valid_from`, `unit_cost` | dzień zmiany ceny zakupu i cena w zł za jednostkę |
| `product_id`, `quantity` | produkt i ilość surowca na jedną sztukę |

### `promocje.csv`, `platnosci.csv` i `kanaly.csv`

| Kolumna | Opis |
|---|---|
| `promotion_id`, `promotion_name`, `promotion_type` | numer, nazwa i rodzaj promocji |
| `valid_from`, `valid_to` | pierwszy i ostatni dzień promocji |
| `discount` | rabat jako ułamek, `0.2` oznacza 20% |
| `scope_products` | objęte produkty: `wszystkie`, kategoria lub lista numerów |
| `scope_stores` | objęte lokale: `wszystkie` lub typ lokalu |
| `payment_id`, `payment_name` | sposób płatności: karta, telefon, BLIK, gotówka |
| `channel_id`, `channel_name` | kanał: na miejscu, na wynos, aplikacja mobilna, dostawa |

### `zdarzenia.csv`

| Kolumna | Opis |
|---|---|
| `event_id`, `event_type`, `event_name` | numer, rodzaj i nazwa zdarzenia |
| `store_id` | lokal albo zapis `wszystkie` lub `wszystkie w mieście` |
| `date_from`, `date_to` | pierwszy i ostatni dzień |
| `product_id`, `quantity` | produkt i liczba sztuk, tylko przy zamówieniach firmowych |
| `description` | wyjaśnienie |

### `kalendarz.csv`

| Kolumna | Opis |
|---|---|
| `full_date`, `month_name`, `day_name` | data, nazwa miesiąca i dnia tygodnia |
| `is_holiday`, `holiday_name` | znacznik i nazwa święta |
| `is_trading_sunday` | niedziela handlowa |
| `is_day_before_holiday` | dzień przed świętem |
| `is_closed` | dzień, w którym wszystkie lokale są zamknięte |
| `academic_period` | okres roku akademickiego |

Znaczniki mają wartość 0 lub 1.

### `pogoda.csv`

| Kolumna | Opis |
|---|---|
| `city`, `date` | miasto i dzień |
| `weather_code` | kod pogody WMO |
| `temperature_2m_mean`, `temperature_2m_max`, `temperature_2m_min` | temperatura średnia, najwyższa i najniższa w °C |
| `precipitation_sum`, `rain_sum` | suma opadów i suma deszczu w mm |
| `snowfall_sum` | opad śniegu w cm |
| `precipitation_hours` | liczba godzin z opadami |
| `sunshine_duration` | czas nasłonecznienia w sekundach |
| `wind_speed_10m_max` | największa prędkość wiatru w km/h |

Źródło: Open-Meteo, https://open-meteo.com, licencja CC BY 4.0. W folderze `slowniki/` jest zapisana kopia tych danych, z której program korzysta domyślnie. Do pogody nie dodano żadnych błędów.

## Pliki z nazwą od znaku `_`

ETL ich nie czyta. Korzystają z nich testy.

| Plik | Zawartość |
|---|---|
| `_dziennik_bledow.csv` | 5 596 podłożonych błędów: kod reguły, tabela, klucz wiersza, kolumna, wartość prawdziwa i wartość wpisana |
| `_kalibracja.json` | skala, ziarno losowe i osiem wskaźników policzonych na danych bez błędów |

## Folder `slowniki/`

Są tu dane wejściowe generatora: lokale ze średnią liczbą paragonów na dzień, produkty, surowce, receptury, promocje, zmiany cen i kosztów, zdarzenia oraz kopia pogody. Te pliki mają separator `,`.
