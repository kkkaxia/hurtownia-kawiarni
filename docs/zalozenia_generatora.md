# Założenia generatora danych

Generator tworzy dane fikcyjnej sieci ośmiu kawiarni w Lublinie, Warszawie, Krakowie i Gdańsku za lata 2024-2025. Pogoda jest rzeczywista i pochodzi z serwisu Open-Meteo. Liczby w tym dokumencie dotyczą pełnej skali i ziarna losowego 2025. Dwa uruchomienia z tym samym ziarnem dają identyczne dane.

Parametry zapisano w pliku `src/kawiarnie/generator/parametry.py`, a słowniki w folderze `data/slowniki`.

## Jak powstają dane

1. Dla każdego lokalu i dnia liczona jest oczekiwana liczba paragonów. Zależy ona od średniej lokalu, trendu, miesiąca, dnia tygodnia, pogody, świąt i zdarzeń.
2. Do tej wartości dodawany jest szum: rozkład Poissona i dodatkowa zmienność dnia 7%. Razem dają one rozkład ujemny dwumianowy.
3. Każdy paragon dostaje godzinę i cel wizyty, na przykład śniadanie, lunch lub praca z laptopem. Produkty są losowane z grup przypisanych do celu.
4. Do 8% paragonów dodawany jest przypadkowy produkt. Powiązań między produktami nie zapisano wprost, wynikają one z celu wizyty.
5. Sprzedaż zużywa surowce według receptur. Najpierw schodzi najstarsza partia (FIFO), a wieczorem przeterminowane partie trafiają do strat.
6. Na końcu do poprawnych danych podkładane są błędy R01-R15.

Ceny zawierają VAT, którego nie wydzielono. Cennik jest wspólny dla wszystkich lokali. W recepturach pominięto surowce o znikomym koszcie: cukier, lód, serwetki i kubki jednorazowe.

## Osiem wzorców biznesowych

### 1. Trend i sezon

Liczba paragonów rośnie o 7% rocznie. W centrum najwięcej klientów przychodzi w lipcu i sierpniu (mnożnik 1,12), a najmniej w styczniu (0,88), bo latem dochodzą turyści. W galeriach najsilniejszy jest grudzień (1,28) z powodu zakupów świątecznych.

### 2. Dzień tygodnia i typ lokalu

| Typ lokalu | Najmocniejszy dzień | Mnożnik | Najsłabszy dzień | Mnożnik |
|---|---|---:|---|---:|
| centrum | sobota | 1,25 | poniedziałek | 0,88 |
| kampus | wtorek i środa | 1,20 | niedziela | 0,45 |
| galeria | sobota | 1,45 | wtorek | 0,86 |
| dworzec | piątek | 1,25 | sobota | 0,90 |

Na kampusie ruch zależy od zajęć, w galerii od zakupów, a na dworcu od wyjazdów na weekend.

### 3. Pora dnia i cel wizyty

W dni robocze kampus ma największy ruch o 9, a dworzec o 7 i ponownie o 16. Rano przeważają szybka kawa (waga 0,34), kawa ze słodkim (0,26) i śniadanie (0,24). W południe najczęstszy jest lunch (0,28). Po południu częstsze są spotkanie we dwoje, deser i praca z laptopem (po 0,16). Z tego powodu koszyki ranne i popołudniowe mają inny skład.

### 4. Pogoda

Opady od 8 mm zmniejszają ruch w centrum o 14%, a w galerii zwiększają go o 9%. Przy mniejszych opadach zmiana jest proporcjonalnie mniejsza. Od 29 stopni ruch w centrum spada o 6%, a w galerii rośnie o 5%.

Temperatura zmienia też wybór produktów. Każdy stopień powyżej 18 zwiększa wagę napojów zimnych o 7,5%. Każdy stopień poniżej 8 zwiększa wagę herbaty i czekolady o 4,5%, a słodkiego pieczywa o 1,2%.

### 5. Kalendarz

Ruch na kampusie zależy od roku akademickiego. W sesji mnożnik wynosi 1,12, w przerwie semestralnej 0,60, w wakacje 0,46, a w ferie świąteczne 0,40. Dla lipcowej części sesji przyjęto 0,50, bo większość studentów już wyjechała.

W galerii niedziela handlowa ma mnożnik 1,15, a zwykła 0,72. Na dworcu dzień przed świętem ma mnożnik 1,22. W Wigilię przyjęto 0,45, a w sylwestra 0,80. W Nowy Rok, Wielkanoc i 25 grudnia wszystkie lokale są zamknięte. Od 2025 roku Wigilia jest dniem ustawowo wolnym i tak oznaczono ją w kalendarzu.

### 6. Promocje

W ciągu dwóch lat zaplanowano 15 promocji z rabatem od 15% do 30%. W dniach promocji przychodzi o 5% więcej klientów. Rabat zwiększa też wagę objętych nim produktów: przy rabacie 20% o 48%.

### 7. Program lojalnościowy

Klient z co najmniej 12 wizytami w ciągu 90 dni ma poziom złoty i 5% rabatu, a od 6 wizyt poziom srebrny i 3% rabatu. Pozostali mają poziom brązowy bez rabatu. Poziom jest przeliczany pierwszego dnia miesiąca. Na jednej pozycji działa jeden rabat, promocyjny albo klubowy, zawsze ten większy.

Szansa, że członek programu dobierze kolejny produkt, jest 1,4 raza większa niż u klienta anonimowego. Dlatego jego średni paragon jest wyższy.

### 8. Zamawianie surowców

Zamówienie opiera się na średnim zużyciu z czterech ostatnich takich samych dni tygodnia. Do średniej dodawane jest 12% zapasu, a wynik jest zaokrąglany w górę do pełnych opakowań. Surowce z terminem ważności od 30 dni mają dodatkowy zapas na 7 dni.

Ten sposób nie uwzględnia promocji, pogody ani świąt, dlatego powstają braki i straty. Gdy zabraknie surowca, połowa klientów wybiera zamiennik, a reszta rezygnuje z pozycji.

## Nietypowe, ale poprawne wartości

Te przypadki wyglądają jak błędy, ale mają wyjaśnienie, więc ETL ich nie usuwa. Są zapisane w pliku `zdarzenia.csv`.

| Przypadek | Data i miejsce | Co widać w danych |
|---|---|---|
| Remont | 3-16.02.2025, Gdańsk Śródmieście | brak sprzedaży, część zapasu trafia do strat |
| Zamówienia firmowe | 7 paragonów w latach 2024-2025 | jedna pozycja na 30-60 sztuk |
| Juwenalia w Lublinie | 10-11.05.2024 i 9-10.05.2025, lokal na Wieniawie | ruch większy o 35%, głównie po 16, więcej napojów zimnych |
| Juwenalia w Krakowie | 13-19.05.2024 i 7-17.05.2025, lokal na Krowodrzy | jak wyżej |
| Upał | 3.07.2025: Warszawa 35,6, Kraków 35,1 i Lublin 32,1 stopnia | więcej napojów zimnych |
| Dni zamknięte | 6 dni, na przykład 20.04.2025 (Wielkanoc) | brak sprzedaży we wszystkich lokalach |

## Podłożone błędy

Podłożono 5 596 błędów i każdy zapisano w pliku `_dziennik_bledow.csv`. ETL nie czyta tego pliku, korzystają z niego tylko testy.

| Kod | Błąd | Liczba | Co robi ETL |
|---|---|---:|---|
| R01 | powtórzona pozycja paragonu | 1 960 | usuwa powtórzenie |
| R02 | cena z przecinkiem lub dopiskiem zł | 980 | zamienia na liczbę |
| R03 | cena bez przecinka, 1490 zamiast 14,90 | 327 | wpisuje cenę z cennika |
| R04 | nieznany kod produktu | 327 | odrzuca pozycję |
| R05 | ilość zero lub ujemna | 261 | odrzuca pozycję |
| R06 | pozycja bez paragonu | 196 | odrzuca pozycję |
| R07 | brak sposobu płatności lub sprzedawcy | 453 | wpisuje „nieznany” |
| R08 | data w zapisie 05.03.2024 08:15 | 604 | zamienia na zapis ISO |
| R09 | data z 2000 roku | 60 | odrzuca paragon z pozycjami |
| R10 | inny zapis nazwy miasta | 100 | wpisuje nazwę ze słownika lokali |
| R11 | klient zapisany dwa razy | 25 | łączy wpisy i przenosi paragony |
| R12 | brak lub niemożliwy rok urodzenia | 83 | wpisuje „brak danych” |
| R13 | gramy zamiast kilogramów w magazynie | 40 | dzieli ilości przez 1000 |
| R14 | stan końcowy niezgodny z bilansem | 120 | przelicza stan |
| R15 | brakujący dzień w magazynie | 60 | odtwarza dzień z sąsiednich dni i sprzedaży |

Wiersze z błędami R04, R05, R06 i R09 dodano do poprawnych danych. Po ich odrzuceniu sprzedaż nadal zgadza się ze zużyciem surowców.

## Kalibracja

Wskaźniki policzono na danych bez błędów. Kalibrację zakończono przed analizami. Zmieniano tylko parametry i słowniki, a gotowych wyników nie poprawiano.

| Wskaźnik | Cel | Wynik |
|---|---:|---:|
| liczba paragonów | 295 000-310 000 | 301 988 |
| pozycje na paragon | 2,0-2,4 | 2,16 |
| średni paragon po rabacie | 28-36 zł | 34,67 zł |
| udział paragonów członków programu | 36-44% | 39,9% |
| przewaga średniego paragonu członka nad anonimowym | 8-18% | 13,1% |
| udział braków (lokal, dzień i surowiec) | 1-3% | 2,8% |
| straty do wartości dostaw surowców szybko psujących się | 5-10% | 9,5% |
| zmienność utargu w podobne dni | 14-22% | 17,5% |

Surowiec szybko psujący się ma termin ważności do 7 dni. Podobne dni to ten sam lokal, miesiąc, dzień tygodnia i okres akademicki, bez świąt, dni przed świętami i zdarzeń.

## Ograniczenia

- Dane są syntetyczne. Analizy odnajdują zależności, które wcześniej wpisano do generatora, więc wyników nie można przenosić na prawdziwe kawiarnie.
- Braki i straty mieszczą się w celach, ale blisko górnych granic.
- Dla kampusów w Lublinie i Krakowie przyjęto jeden kalendarz akademicki, według UMCS.
- Reguła R15 odtwarza stan początkowy, zużycie i stan końcowy. Dostawa i strata są znane tylko jako różnica, a w 3 z 60 usuniętych wierszy wystąpiły obie naraz. Nie da się też odtworzyć godziny braku surowca, przez co z 6 091 braków w danych zostało 6 089.
- Koszt produktu obejmuje tylko surowce, bez płac, czynszu i energii.

## Źródła

- Pogoda: Open-Meteo, https://open-meteo.com, licencja CC BY 4.0.
- Okresy akademickie: pisma okólne UMCS o organizacji roku akademickiego 2023/2024, 2024/2025 i 2025/2026.
- Niedziele handlowe: wykazy na lata 2024 i 2025 w serwisach infor.pl i forsal.pl.
- Święta: pakiet `holidays` dla Pythona.
- Juwenalia: last.fm i ebilet.pl, a dla Lublina w 2024 roku kurierlubelski.pl, spottedlublin.pl i lsi-lublin.pl.
