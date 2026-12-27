English | [Polski](README.pl.md)

# cctv-planner

![The small shop at night from above. Three cameras light the floor in the colour of what they can do there, a person walks behind a shelf and is not seen. Then the program has moved the cameras, the dark corners are gone and the same person is seen on his whole way](docs/assets/banner.webp)

![The person walks through the whole shop, once with cameras in three corners and once with the places found by the program. On the right the head as the camera records it, with the real number of pixels](docs/assets/walk.webp)

[![CI](https://github.com/hapole0n/cctv-planner/actions/workflows/ci.yml/badge.svg)](https://github.com/hapole0n/cctv-planner/actions/workflows/ci.yml)
[![License: MIT](https://img.shields.io/badge/license-MIT-000080)](LICENSE)
![Python](https://img.shields.io/badge/Python-3.11%2B-008080)

Write down a room in a text file, and this program finds places for the cameras. For every spot on the floor it says what the picture is good for: seeing that somebody is there, recognising a person you know or identifying a stranger. It shows the blind corners, keeps the cameras out of the fitting rooms and says how long the disk lasts.

The shop on this page is invented, 18 x 11 m. **A camera in each of the three free corners leaves 24.5 of 153 m² unseen. After the search the same three cameras leave 13.2 m², and four leave 5.1 m².** On his way of 39 m through the shop the person in the film is hidden for 3.4 m at first and never with the four cameras. The first guess also looked into the fitting rooms, the places from the search do not.

In the films the light is what the cameras see. Where the floor is dark, no camera sees a face. The capybara works at the till.

![Two photos of the laboratory. Left: a white camera, the monitor, two people behind a window and the printed instruction are covered with blue masks. Right: the camera, a router and green cables](docs/assets/lab.jpg)

The camera in the photos is real. In November 2026 our group connected it, set up its alarms and recorded with a software recorder. The times of twelve alarms and the settings from class are in [data](data/README.md), the tests use them. The blue areas are privacy masks, drawn by this program, and the small print on the sheets is painted over.

## How many pixels a face needs

![The same drawn head four times, with 25, 62.5, 125 and 250 pixels per metre: from a few squares to a clear face](docs/assets/faces.png)

| Class | Pixels per metre | Up to, with this camera | In the films |
|---|---|---|---|
| detect | 25 | 40.0 m | somebody |
| observe | 62.5 | 16.0 m | seen |
| recognise | 125 | 8.0 m | recognised |
| identify | 250 | 4.0 m | identified |

"This camera" has 1920 x 1080 pixels, a sensor 5.37 mm wide and a lens of 2.8 mm. With a lens of 6 mm it identifies up to 8.6 m, but its picture is only 48 degrees wide instead of 88. The classes are those of EN 62676-4, quoted from memory: compare them with the edition in force before you order cameras.

## The search

![The three cameras move one after another, a fourth is added, the bar chart of the blind area falls from 24.5 to 5.1 square metres](docs/assets/search.webp)

The program tries cameras on the walls: every half metre, in nine directions and with three tilts. Those that see into a fitting room are left out at once, 1998 remain. Then it moves one camera at a time, always the one that helps most, until no single move helps.

A spot counts fully when the picture is good enough for it: 250 pixels per metre at the entrance, 125 at the till, 62.5 everywhere else. It counts half when a face is seen, but with too few pixels. Entrance and till have four times the weight of the rest.

![Left: blind floor for one to six cameras. Right: hours of film in a folder of 10 GB for one, two and four cameras](docs/assets/numbers.png)

| Cameras | 1 | 2 | 3 | 4 | 5 | 6 |
|---|---|---|---|---|---|---|
| Blind, m² | 68.3 | 33.5 | 13.2 | 5.1 | 1.1 | 0.1 |
| Floor with a good enough picture | 50.0 % | 77.6 % | 90.8 % | 96.4 % | 99.0 % | 99.9 % |

For two cameras all 1,995,003 pairs were tried, and the search finds the best of them. For three and more there is no such proof, only the best result of 31 different starts. The plans are in [docs/plans](docs/plans) as SVG.

## Why it is dark behind a shelf

The camera hangs at 2.7 m, the shelf is 2.1 m high and a face is at 1.6 m. A line of sight that just passes the far edge of the shelf has come down by 0.6 m on its way from the camera. Down to the face it is another 0.5 m, and for that the line needs 0.5 / 0.6 = 0.83 of the same way again. A shelf whose far edge is 6 m from the camera hides the next 5 m. More megapixels do not change this. A camera at 2.9 m does: then it is 3.75 m.

The program calculates this in three dimensions for every 10 cm of the floor and every box in the room. For walls up to the ceiling there is a second method, exact rays to all corners. A test compares both, their areas differ by less than 0.5 %.

```mermaid
flowchart LR
    P[plans/shop.yaml] --> G[grid of 10 cm]
    L[lens and sensor] --> D[pixels per metre]
    G --> D
    D --> C[class, blind area]
    C --> S[search]
    S --> V[plan as SVG, pictures]
    P --> M[privacy masks]
    M --> V
```

## How long the disk lasts

![Gigabytes per day of one camera: 8.4 and 9.6 with the light on, 41.0 and 44.2 in the dark](docs/assets/disk.png)

In laboratory 2 the recorder had a folder of 10 GB (report, page 8). **Nobody wrote down the bit rate, so there is no measurement of our camera to compare with.** What can be said without it:

- Calculated: at 4 Mbit/s one camera fills the 10 GB in 5.3 hours, if 5 % stay free. Four such cameras need 5184 GB for 30 days, and the recorder receives 16 Mbit/s.
- Measured on 27 December on drawn films, 1920 x 1080 and 15 frames per second, x264 with constant quality: 0.8 Mbit/s for the empty shop with the lamps on and 0.9 with a person, 3.8 and 4.1 in the dark. With light the person adds 14 %. The noise of the dark picture needs 4.6 to 4.9 times the disk.

A disk planned with the rate of the day lasts only about a fifth of that time in the dark.

## The alarms from class

![Photos of the two alarm lists of the camera, five and seven lines, the date is 1 January 2000](docs/assets/lists.jpg)

![Two time lines with five and seven alarms. With 30 seconds before and after, every line becomes one film](docs/assets/timeline.png)

Measured (laboratory 1, report, pages 7 and 8): five alarms in 102 s and seven in 109 s. A setting of 5 s keeps the camera from repeating an alarm at once, and the shortest distance in both lists is 6 s. Calculated from these times: with 30 s before and after each alarm, as in the recorder of laboratory 2, the pieces overlap. They become one film of 162 s and one of 169 s, instead of 300 and 420 s in separate pieces.

![The camera picture of the drawn shop with a green line and a yellow zone at the till, a person crosses the line, the list of alarms grows](docs/assets/alarms.webp)

In class we used three functions of the camera: movement in a zone, a line that somebody crosses and a zone that somebody enters. Small versions of all three are in [analytics.py](src/cctvplan/analytics.py), here they watch the drawn person. The scales are its own, in the film the sensitivity is 70 and the threshold 6. With movement all the time the version here reports every 5 s. The real camera reported every 26 s on average in one list and every 18 s in the other. We did not note when we stood still, so the difference stays open.

![A window of the real camera: the red zone of the movement detection, sensitivity 25, threshold 47, a bar chart with red bars above the threshold](docs/assets/zone.jpg)

## What a camera must not see

![Left: the fitting rooms are in the picture of camera 2. Right: the same picture, the fitting rooms are covered with one blue area](docs/assets/masks.png)

- The plan has a list of private places. The search leaves out every camera that sees into one of them.
- When a camera has to stay where it is, `cctvplan view` paints one colour over the room, from the floor to 2.1 m. A blurred area can partly be calculated back, a filled one cannot.
- A mask covers a part of the picture and everybody in front of it. On the right the person has disappeared too, although he stands outside the fitting room. Another place for the camera is better than a mask.
- The camera in class showed the year 2000, because nobody had set its clock. A recording with a wrong time proves little.
- In Poland the Labour Code (art. 22²) keeps cameras out of toilets, changing rooms and canteens, with few exceptions, and allows employers to store recordings for at most 3 months. This is from memory: check the law before you mount anything.

## What went wrong and what I changed

| What | How it came out | Now |
|---|---|---|
| Nobody wrote down the bit rate and the resolution in class | The disk could not be compared with the laboratory | Rates of drawn films, named as such. A comparison needs one photo of the video settings of the camera |
| The first search was allowed to keep camera 2 of the first guess | The result still showed 4.5 m² of the fitting rooms | A camera that sees into a private place counts for nothing, so it has to move |
| The check of the fitting rooms looked only every 0.3 m | With five and six cameras 0.1 to 0.2 m² were still visible | Every 0.1 m |
| An upper limit for the score of any layout | It was 100 % for every layout of two and more cameras, correct and useless | Removed, all pairs are tried instead |
| Rows of the picture used the scale of the columns | A test with a square sensor failed | Both have their own scale |
| The first camera for the film with the zone looked at a shelf, the zone was behind it | The program still reported "somebody in the zone" | Another camera. The rules know where the drawn person stands, a real camera has to see him |

## Run it

```bash
git clone https://github.com/hapole0n/cctv-planner
cd cctv-planner
python -m venv .venv && source .venv/bin/activate
pip install -e ".[pictures,dev]"
cctvplan check plans/shop.yaml                       # numbers of the first guess
cctvplan search plans/shop.yaml -n 4                 # better places
cctvplan draw plans/shop.yaml -n 4 -o shop.svg       # plan with the classes
cctvplan view plans/shop.yaml -c 2 -o camera2.png    # picture of a camera, with masks
cctvplan lens --focal 6                              # how far a lens reaches
cctvplan disk --gb 2000 --mbit 4 --cameras 4         # days of recording
cctvplan mask photo.jpg clean.jpg --box .1 .2 .3 .5  # cover a part of a photo
pytest
```

The first run of a command takes longer, because numba compiles the calculation then. On Windows activate with `.venv\Scripts\activate`. For your own room copy [plans/shop.yaml](plans/shop.yaml) and change what is in it. The numbers of the camera are in its data sheet.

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

This is enough for a first plan: `cctvplan search room.yaml -n 3`. `python tools/results.py` writes all numbers of this page to [results.json](results.json). Films in full size are in the [release](https://github.com/hapole0n/cctv-planner/releases/latest).

| Folder | What |
|---|---|
| `src/cctvplan/` | camera, plan, vision, search, disk, alarms, masks, ray tracer, command line |
| `plans/` | the shop |
| `data/` | alarms and settings from class, bit rates of the drawn films |
| `tools/` | films, charts, photos, bit rates |
| `tests/` | 61 tests: cases calculated on paper, two methods against each other, the alarms from class |
| `coursework/` | parts of our two reports |

## Limitations

- No real shop was planned with this, and no real picture was compared with the calculated ones.
- The lens is a simple one without distortion. Wide lenses bend the picture, near its edges the real numbers differ.
- Pixels are not enough. Light, focus, movement, compression and the direction of the head decide as well. IDENTIFIED in the film means only: 250 pixels per metre.
- Sensor and lens are typical values and do not describe the camera in class. We did not write down its model.
- Rooms consist of boxes. Glass, round pillars and people who hide each other are missing.
- During the search the fitting rooms are checked at heights of 1.0 and 1.6 m, every 10 cm. Checked again every 1 cm, the places for one to four cameras show nothing of them, those for five and six 0.04 m².

Ideas for later: a page where you drag the cameras with the mouse, the real bit rate of a camera, a proof for three cameras, fisheye lenses.

## About

Laboratories 1 and 2 of Systemy zarządzania budynkiem (building management systems), master's degree at Lublin University of Technology, November 2026. The reports are by our group: Kropyva, Lipsha, Paukov, Honchar, Borchuk (laboratory 1), Fedorchuk. The planner is from December 2026.

The files in `coursework/` were put into git in December 2026, each commit carries the date of its file. Everything else carries the day on which it was written. The parts of the reports that show the network of the laboratory are left out.

Code: [MIT](LICENSE), without the texts and photos of the group in `coursework/` and on `lab.jpg`, `lists.jpg` and `zone.jpg`. Fonts in `tools/style/fonts`: SIL Open Font License. BCS is a brand of its owner, this project has no connection with it. Contact: mail@kropyva.com
