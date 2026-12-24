# Raport jakości danych

Plik tworzy polecenie `python -m kawiarnie raporty` na podstawie tabeli `staging.etl_quality_report`.

Reguły wykryły 5 596 błędów. ETL poprawił 2 792, a 2 804 usunął z danych. Odrzucone wiersze trafiły do tabeli `staging.rejected_records` razem z powodem. Liczba wierszy w tej tabeli to 2 864, bo z błędnym paragonem usuwa się też jego pozycje. Po czyszczeniu te same reguły sprawdzono ponownie: liczba błędów wynosi 0.

![Błędy w danych przed czyszczeniem i po nim](wykresy/quality_before_after.png)

## Reguły

| reguła | co sprawdza | plik | działanie | błędy przed | poprawione | odrzucone | błędy po |
| --- | --- | --- | --- | ---: | ---: | ---: | ---: |
| R01 | Powtórzona pozycja paragonu | pozycje_paragonow | usunięcie powtórzenia | 1960 | 0 | 1960 | 0 |
| R02 | Cena z przecinkiem lub dopiskiem zł | pozycje_paragonow | zamiana na liczbę | 980 | 980 | 0 | 0 |
| R03 | Cena bez przecinka, np. 1490 | pozycje_paragonow | korekta według cennika | 327 | 327 | 0 | 0 |
| R04 | Nieznany kod produktu | pozycje_paragonow | odrzucenie | 327 | 0 | 327 | 0 |
| R05 | Ilość zero lub ujemna | pozycje_paragonow | odrzucenie | 261 | 0 | 261 | 0 |
| R06 | Pozycja bez paragonu | pozycje_paragonow | odrzucenie | 196 | 0 | 196 | 0 |
| R07 | Brak płatności lub sprzedawcy | paragony | wartość „nieznany” | 453 | 453 | 0 | 0 |
| R08 | Data w zapisie 05.03.2024 | paragony | zamiana na ISO | 604 | 604 | 0 | 0 |
| R09 | Data z 2000 roku | paragony | odrzucenie z pozycjami | 60 | 0 | 60 | 0 |
| R10 | Różne zapisy nazwy miasta | klienci | normalizacja | 100 | 100 | 0 | 0 |
| R11 | Klient zapisany dwa razy | klienci | połączenie i przeniesienie paragonów | 25 | 25 | 0 | 0 |
| R12 | Brak lub niemożliwy rok urodzenia | klienci | wartość „brak danych” | 83 | 83 | 0 | 0 |
| R13 | Gramy zamiast kilogramów | magazyn_dzienny | podzielenie przez 1000 | 40 | 40 | 0 | 0 |
| R14 | Stan końcowy niezgodny z bilansem | magazyn_dzienny | przeliczenie | 120 | 120 | 0 | 0 |
| R15 | Brakujący dzień w magazynie | magazyn_dzienny | odtworzenie | 60 | 60 | 0 | 0 |

## Zgodność liczby wierszy

| tabela | wiersze w staging | wiersze w hurtowni |
| --- | ---: | ---: |
| paragony | 301988 | 301988 |
| pozycje paragonów | 653483 | 653483 |
| magazyn dzienny | 216376 | 216376 |

## Nietypowe wartości, które nie są błędami

Zamówienia firmowe na kilkadziesiąt sztuk, dni Juwenaliów, upały i remont lokalu w Gdańsku mają zapis w tabeli `staging.stg_events`. Takie wiersze zostają w hurtowni, bo opisują prawdziwą sprzedaż. Z koszyków do reguł asocjacyjnych usuwa się tylko zamówienia firmowe, ponieważ nie są wyborem pojedynczego klienta.
