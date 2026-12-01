# Česká 50% čára

Animovaná „swipe" mapa: svislá čára přejíždí Česko od západu na východ a zastaví se na poledníku, který dělí obyvatele na dvě stejně velké poloviny – **15,29° v. d.** (5 057 488 na západ / 5 057 495 na východ).

![náhled](czechia_50pct_line.gif)

## Data

[ČSÚ – Registr sčítacích obvodů a budov (RSO)](https://geodata.csu.gov.cz/as/dp-gis/?idDset=7e225345-9ca2-43df-802c-44c3aeef1db7), vrstva *Budovy s číslem domovním*, stav k 1. 7. 2026. Každý bod je budova, atribut `budobyev` je počet obyvatel s trvalým pobytem v budově. Hranice státu a krajů jsou ze stejné služby.

Součet za budovy je 10,11 mil. obyvatel, tedy zhruba o 0,8 mil. méně než oficiální počet obyvatel ČR (část lidí nemá pobyt přiřazený ke konkrétní budově). Medián je počítán z těchto 10,11 mil.

## Spuštění

Potřeba: Python 3.10+, `ffmpeg`, `curl`, `unzip` a font [Inter](https://rsms.me/inter/) (cestu k .otf souborům lze nastavit proměnnou `INTER_DIR`).

```bash
pip install -r requirements.txt
./download.sh        # ~220 MB z geodata.csu.gov.cz
python3 prep.py      # převod S-JTSK -> WGS84, medián, data/pts.parquet
./make_video.sh      # out/czechia_50pct_line.mp4 + .gif
```

`python3 render.py stills --still` vyrenderuje jen dva testovací snímky (průjezd a konec).

## Jak to funguje

- Souřadnice S-JTSK (EPSG:5514) se převedou na zeměpisné; mapa je ve válcové projekci se zkrácením délky cos(49,8°), takže poledníky jsou svislé a čára odpovídá přesně jedné zeměpisné délce.
- Obyvatelé se sečtou do rastru (2× supersampling), záře vzniká složením ostrého logaritmického jádra a několika gaussovských rozmazání.
- Pro každý snímek se poloha čáry převede na zeměpisnou délku a počty vlevo/vpravo se čtou z kumulativního součtu seřazeného podle délky.

Inspirováno animovanými „50% line" mapami z r/MapPorn.
