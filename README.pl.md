[English](README.md) | Polski

# cctv-planner

![Mały sklep nocą, widziany z góry. Trzy kamery oświetlają podłogę kolorem tego, do czego nadaje się tam obraz, człowiek przechodzi za regałem i nikt go nie widzi. Potem program przestawia kamery, ciemne kąty znikają, a tego samego człowieka widać przez całą drogę](docs/assets/banner.webp)

![Człowiek obchodzi cały sklep, raz z kamerami w trzech rogach, raz z miejscami, które znalazł program. Po prawej jego głowa tak, jak zapisuje ją kamera, z prawdziwą liczbą pikseli](docs/assets/walk.webp)

[![CI](https://github.com/hapole0n/cctv-planner/actions/workflows/ci.yml/badge.svg)](https://github.com/hapole0n/cctv-planner/actions/workflows/ci.yml)
[![Licencja: MIT](https://img.shields.io/badge/licencja-MIT-000080)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11%2B-008080)

Pomieszczenie opisuje się w pliku tekstowym, a program znajduje miejsca na kamery. Dla każdego punktu podłogi podaje, do czego wystarczy tam obraz: żeby zauważyć, że ktoś jest, rozpoznać znajomą osobę albo zidentyfikować obcą. Pokazuje martwe pola, pilnuje, żeby kamery nie zaglądały do przymierzalni, i liczy, na jak długo wystarczy dysk.

Sklep na tej stronie jest wymyślony i ma 18 x 11 m. **Kamery w trzech wolnych rogach nie widzą 24,5 ze 153 m². Po wyszukiwaniu te same trzy kamery nie widzą 13,2 m², a cztery 5,1 m².** Człowiek z filmu idzie przez sklep 39 m. Przy pierwszym ustawieniu przez 3,4 m nikt go nie widzi, przy czterech kamerach widać go przez całą drogę. Pierwsze ustawienie pokazywało też wnętrze przymierzalni, a po wyszukiwaniu żadna kamera go nie obejmuje.

Światło na filmach to pole widzenia kamer. Tam, gdzie podłoga jest ciemna, żadna kamera nie widzi twarzy. Na kasie pracuje kapibara.

![Dwa zdjęcia z laboratorium. Po lewej biała kamera, a monitor, dwie osoby za szybą i wydrukowana instrukcja są zasłonięte niebieskimi maskami. Po prawej kamera, router i zielone przewody](docs/assets/lab.jpg)

Kamera na zdjęciach jest prawdziwa. W listopadzie 2026 nasza grupa podłączyła ją na zajęciach, ustawiła alarmy i nagrywała obraz rejestratorem programowym. Czasy dwunastu alarmów i ustawienia z zajęć są w folderze [data](data/README.md) i korzystają z nich testy. Niebieskie pola to maski prywatności, narysowane tym programem, a drobny druk na kartkach jest zamalowany.

## Ile pikseli potrzebuje twarz

![Ta sama narysowana głowa cztery razy, przy 25, 62,5, 125 i 250 pikselach na metr: od kilku kwadratów do wyraźnej twarzy](docs/assets/faces.png)

| Klasa | Piksele na metr | Zasięg tej kamery | Napis na filmach |
|---|---|---|---|
| detekcja | 25 | 40,0 m | SOMEBODY, ktoś jest |
| obserwacja | 62,5 | 16,0 m | SEEN, widać go |
| rozpoznanie | 125 | 8,0 m | RECOGNISED, rozpoznany |
| identyfikacja | 250 | 4,0 m | IDENTIFIED, zidentyfikowany |

Ta kamera ma 1920 x 1080 pikseli, przetwornik szerokości 5,37 mm i obiektyw 2,8 mm. Z obiektywem 6 mm identyfikuje do 8,6 m, ale jej obraz obejmuje wtedy tylko 48 stopni zamiast 88. Klasy pochodzą z normy EN 62676-4 i są podane z pamięci, więc przed zamówieniem kamer trzeba je porównać z obowiązującym wydaniem.

## Wyszukiwanie

![Trzy kamery przesuwają się jedna po drugiej, dochodzi czwarta, a słupki z martwym polem maleją z 24,5 do 5,1 metra kwadratowego](docs/assets/search.webp)

Program sprawdza kamery na ścianach: co pół metra, w dziewięciu kierunkach i z trzema pochyleniami. Te, z których widać przymierzalnię, odpadają od razu i zostaje 1998. Potem program przestawia po jednej kamerze, zawsze tę, która najwięcej poprawi, aż żadna pojedyncza zmiana już nie pomaga.

Punkt podłogi liczy się w całości, kiedy obraz wystarcza do tego, co jest tam potrzebne: 250 pikseli na metr przy wejściu, 125 przy kasie i 62,5 w pozostałych miejscach. Liczy się w połowie, kiedy twarz widać, ale pikseli jest za mało. Wejście i kasa mają cztery razy większą wagę niż reszta.

![Po lewej martwe pole przy jednej do sześciu kamer. Po prawej godziny filmu w folderze 10 GB dla jednej, dwóch i czterech kamer](docs/assets/numbers.png)

| Kamery | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Martwe pole, m² | 68,3 | 33,5 | 13,2 | 5,1 | 1,1 | 0,1 |
| Podłoga z wystarczającym obrazem | 50,0 % | 77,6 % | 90,8 % | 96,4 % | 99,0 % | 99,9 % |

Dla dwóch kamer sprawdzone zostały wszystkie 1 995 003 pary i wyszukiwanie znajduje najlepszą z nich. Dla trzech i więcej kamer takiego dowodu nie ma, jest tylko najlepszy wynik z 31 różnych startów. Plany są w [docs/plans](docs/plans) jako SVG.

## Dlaczego za regałem jest ciemno

Kamera wisi na wysokości 2,7 m, regał ma 2,1 m, a twarz jest na 1,6 m. Promień, który przechodzi tuż nad dalszą krawędzią regału, obniżył się na drodze od kamery o 0,6 m. Do twarzy brakuje mu jeszcze 0,5 m, więc potrzebuje dodatkowo 0,5 / 0,6 = 0,83 tej samej drogi. Regał, którego dalsza krawędź jest 6 m od kamery, zasłania więc następne 5 m. Większa liczba megapikseli niczego tu nie zmienia. Pomaga wyższe zawieszenie: przy 2,9 m zasłonięte jest 3,75 m.

Program liczy to w trzech wymiarach, co 10 cm podłogi i dla każdego pudła w pomieszczeniu. Dla ścian do sufitu jest druga metoda, dokładne promienie do wszystkich narożników. Test porównuje obie, a obliczone powierzchnie różnią się o mniej niż 0,5 %.

```mermaid
flowchart LR
    P[plans/shop.yaml] --> G[siatka co 10 cm]
    L[obiektyw i przetwornik] --> D[piksele na metr]
    G --> D
    D --> C[klasa, martwe pole]
    C --> S[wyszukiwanie]
    S --> V[plan w SVG, obrazy]
    P --> M[maski prywatności]
    M --> V
```

## Na jak długo wystarczy dysk

![Gigabajty na dobę z jednej kamery: 8,4 i 9,6 przy zapalonym świetle, 41,0 i 44,2 w ciemności](docs/assets/disk.png)

W laboratorium 2 rejestrator miał folder 10 GB (sprawozdanie, strona 8). **Nikt nie zapisał przepływności, więc brakuje pomiaru naszej kamery, z którym można by porównać obliczenia.** Bez niego można powiedzieć tyle:

- Obliczone: przy 4 Mbit/s jedna kamera zapełnia 10 GB w 5,3 godziny, jeśli 5 % ma zostać wolne. Cztery takie kamery potrzebują 5184 GB na 30 dni, a rejestrator odbiera 16 Mbit/s.
- Zmierzone 27 grudnia na narysowanych filmach, 1920 x 1080 i 15 klatek na sekundę, x264 ze stałą jakością: 0,8 Mbit/s dla pustego sklepu przy zapalonych lampach i 0,9 z człowiekiem, a w ciemności 3,8 i 4,1. Przy świetle człowiek dodaje 14 %. Z szumem ciemnego obrazu nagranie zajmuje od 4,6 do 4,9 razy więcej miejsca.

Dysk dobrany do przepływności w dzień wystarczy więc po ciemku tylko na około jedną piątą tego czasu.

## Alarmy z zajęć

![Zdjęcia dwóch list alarmów z kamery, pięć i siedem wierszy, data 1 stycznia 2000](docs/assets/lists.jpg)

![Dwie osie czasu z pięcioma i siedmioma alarmami. Z zapasem 30 sekund przed i po każda z nich staje się jednym filmem](docs/assets/timeline.png)

Zmierzone (laboratorium 1, sprawozdanie, strony 7 i 8): pięć alarmów w ciągu 102 s i siedem w ciągu 109 s. Ustawienie 5 s nie pozwala kamerze od razu powtórzyć alarmu, a najkrótszy odstęp na obu listach wynosi 6 s. Obliczone z tych czasów: przy 30 s przed alarmem i 30 s po nim, jak w rejestratorze z laboratorium 2, kawałki nagrania zachodzą na siebie. Powstaje z nich jeden film o długości 162 s i jeden o długości 169 s zamiast 300 i 420 s w osobnych kawałkach.

![Obraz z kamery w narysowanym sklepie, zielona linia i żółta strefa przy kasie, człowiek przechodzi przez linię, a lista alarmów rośnie](docs/assets/alarms.webp)

Na zajęciach używaliśmy trzech funkcji kamery: ruchu w strefie, linii, którą ktoś przekracza, i strefy, do której ktoś wchodzi. Małe wersje wszystkich trzech są w pliku [analytics.py](src/cctvplan/analytics.py), tutaj obserwują narysowanego człowieka. Mają własne skale, na filmie czułość wynosi 70, a próg 6. Przy ciągłym ruchu ta wersja zgłasza alarm co 5 s. Prawdziwa kamera zgłaszała go średnio co 26 s na jednej liście i co 18 s na drugiej. Nie zanotowaliśmy, kiedy staliśmy bez ruchu, więc przyczyna tej różnicy pozostaje nieznana.

![Okno prawdziwej kamery: czerwona strefa detekcji ruchu, czułość 25, próg 47, wykres z czerwonymi słupkami powyżej progu](docs/assets/zone.jpg)

## Czego kamera nie może widzieć

![Po lewej przymierzalnie są w obrazie kamery 2. Po prawej ten sam obraz, przymierzalnie zasłania jedno niebieskie pole](docs/assets/masks.png)

- Plan ma listę miejsc prywatnych. Wyszukiwanie pomija każdą kamerę, z której widać takie miejsce.
- Jeśli kamera musi zostać tam, gdzie jest, `cctvplan view` zamalowuje pomieszczenie jednym kolorem, od podłogi do 2,1 m. Rozmycie da się częściowo cofnąć obliczeniami, a zamalowanego pola nie.
- Maska zasłania kawałek obrazu i każdego, kto przed nim stoi. Po prawej zniknął też człowiek, chociaż stoi przed przymierzalnią. Lepiej przenieść kamerę, niż nakładać maskę.
- Kamera na zajęciach pokazywała rok 2000, bo nikt nie ustawił jej zegara. Nagranie ze złym czasem niewiele dowodzi.
- W Polsce Kodeks pracy (art. 22²) z nielicznymi wyjątkami nie pozwala na kamery w toaletach, szatniach i stołówkach, a pracodawca może przechowywać nagrania najwyżej 3 miesiące. To też jest podane z pamięci, więc przed montażem trzeba sprawdzić przepisy.

## Co poszło nie tak i co zmieniłem

| Co | Jak wyszło na jaw | Teraz |
|---|---|---|
| Na zajęciach nikt nie zapisał przepływności i rozdzielczości | Obliczeń dysku nie było z czym porównać | Przepływność narysowanych filmów, z wyraźnym podpisem. Do porównania potrzebne jest jedno zdjęcie ustawień wideo kamery |
| Pierwsze wyszukiwanie mogło zostawić kamerę 2 z pierwszego ustawienia | Wynik nadal pokazywał 4,5 m² przymierzalni | Kamera, z której widać miejsce prywatne, nie dostaje punktów, więc musi się przesunąć |
| Przymierzalnie były sprawdzane tylko co 0,3 m | Przy pięciu i sześciu kamerach nadal było widać od 0,1 do 0,2 m² | Co 0,1 m |
| Górna granica wyniku dla dowolnego ustawienia | Od dwóch kamer wzwyż zawsze wychodziło 100 %, poprawnie i bez pożytku | Usunięta, zamiast niej sprawdzane są wszystkie pary |
| Wiersze obrazu miały skalę kolumn | Nie przeszedł test z kwadratowym przetwornikiem | Każdy kierunek ma swoją skalę |
| Pierwsza kamera do filmu ze strefą patrzyła na regał, a strefa była za nim | Program i tak zgłaszał, że ktoś jest w strefie | Inna kamera. Reguły znają położenie narysowanego człowieka, a prawdziwa kamera musi go zobaczyć |

## Uruchomienie

```bash
git clone https://github.com/hapole0n/cctv-planner
cd cctv-planner
python -m venv .venv && source .venv/bin/activate
pip install -e ".[pictures,dev]"
cctvplan check plans/shop.yaml                       # liczby dla pierwszego ustawienia
cctvplan search plans/shop.yaml -n 4                 # lepsze miejsca
cctvplan draw plans/shop.yaml -n 4 -o shop.svg       # plan z klasami
cctvplan view plans/shop.yaml -c 2 -o camera2.png    # obraz z kamery, z maskami
cctvplan lens --focal 6                              # zasięg obiektywu
cctvplan disk --gb 2000 --mbit 4 --cameras 4         # dni nagrań
cctvplan mask photo.jpg clean.jpg --box .1 .2 .3 .5  # zasłania część zdjęcia
pytest
```

Pierwsze uruchomienie trwa dłużej, bo numba kompiluje wtedy obliczenia. W Windows środowisko włącza `.venv\Scripts\activate`. Dla własnego pomieszczenia wystarczy skopiować [plans/shop.yaml](plans/shop.yaml) i zmienić to, co w nim jest. Dane kamery są w jej karcie katalogowej.

```yaml
size: [18, 11]
height: 3.0
boxes:
  - {at: [4.0, 5.0, 11.0, 5.7], height: 2.1, kind: shelf}
private: [[15.6, 0.0, 18.0, 1.3]]
zones:
  - {name: till, at: [2.4, 3.4, 4.0, 6.2], need: recognise, weight: 4}
camera: {focal: 2.8, sensor: [5.37, 3.02], pixels: [1920, 1080], height: 2.7}
```

Tyle wystarczy na pierwszy plan: `cctvplan search room.yaml -n 3`. `python tools/results.py` zapisuje wszystkie liczby z tej strony w [results.json](results.json). Filmy w pełnym rozmiarze są w [wydaniu](https://github.com/hapole0n/cctv-planner/releases/latest).

| Folder | Co |
|---|---|
| `src/cctvplan/` | kamera, plan, widoczność, wyszukiwanie, dysk, alarmy, maski, śledzenie promieni, polecenia |
| `plans/` | sklep |
| `data/` | alarmy i ustawienia z zajęć, przepływność narysowanych filmów |
| `tools/` | filmy, wykresy, zdjęcia, pomiar przepływności |
| `tests/` | testy (61): przypadki policzone na kartce, dwie metody porównane ze sobą, alarmy z zajęć |
| `coursework/` | części naszych dwóch sprawozdań |

## Ograniczenia

- Program nie posłużył jeszcze do zaplanowania prawdziwego sklepu, a obliczone obrazy nie były porównane z prawdziwymi.
- Obiektyw jest uproszczony i nie ma zniekształceń. Szerokie obiektywy wyginają obraz, więc przy jego brzegach prawdziwe liczby są inne.
- Same piksele nie wystarczą. Liczą się też światło, ostrość, ruch, kompresja i to, w którą stronę zwrócona jest głowa. IDENTIFIED na filmie oznacza tylko 250 pikseli na metr.
- Przetwornik i obiektyw mają typowe wartości i nie opisują kamery z zajęć. Jej modelu nie zapisaliśmy.
- Pomieszczenie składa się z pudeł. Brakuje szkła, okrągłych słupów i ludzi, którzy zasłaniają się nawzajem.
- Podczas wyszukiwania przymierzalnie są sprawdzane na wysokości 1,0 i 1,6 m, co 10 cm. Przy ponownym sprawdzeniu co 1 cm miejsca dla jednej do czterech kamer nie pokazują z nich nic, a miejsca dla pięciu i sześciu 0,04 m².

Pomysły na później: strona, na której kamery przesuwa się myszą, prawdziwa przepływność kamery, dowód dla trzech kamer, obiektywy typu rybie oko.

## O projekcie

Laboratoria 1 i 2 z przedmiotu Systemy zarządzania budynkiem, studia magisterskie na Politechnice Lubelskiej, listopad 2026. Sprawozdania są pracą naszej grupy: Kropyva, Lipsha, Paukov, Honchar, Borchuk (laboratorium 1), Fedorchuk. Program jest z grudnia 2026.

Pliki w `coursework/` trafiły do repozytorium w grudniu 2026, a każdy commit ma datę swojego pliku. Wszystko inne ma datę dnia, w którym powstało. Brakuje tych części sprawozdań, w których widać sieć laboratorium.

Kod: [MIT](LICENSE), z wyjątkiem tekstów i zdjęć grupy w `coursework/` oraz na `lab.jpg`, `lists.jpg` i `zone.jpg`. Czcionki w `tools/style/fonts`: SIL Open Font License. BCS jest marką swojego właściciela, projekt nie ma z nim związku. Kontakt: mail@kropyva.com
