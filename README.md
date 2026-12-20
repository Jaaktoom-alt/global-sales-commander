# Global Sales Commander

Eestikeelne müügijuhtpaneel. Piirkonna, ajavahemiku, tootekategooria ja kliendisegmendi filtrid mõjutavad kolme KPI-d ning kolme Plotly graafikut. Rahalised väärtused on rahaühikutes, sest CSV ei määra valuutat. Allahindlust müügisummast uuesti maha ei arvutata; negatiivseid kasumeid ei eemaldata.

## Käivitamine

Paki ZIP lahti, ava projekti kaust terminalis (soovitatavalt Python 3.12 või uuem ühilduv versioon) ja käivita:

```bash
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

Ava terminalis näidatud kohalik aadress. Sõltuvuste versioonid on fikseeritud 20.12.2026 Community Cloudis rakenduses näidatud tegelike versioonide järgi. Rakendus näitab kasutatud versioone vaate lõpus. Internetiühendus on vajalik.

## Tegelik andmeallikas ja avaldamine

- Kood: https://github.com/Jaaktoom-alt/global-sales-commander (main-haru).
- Andmefail: https://raw.githubusercontent.com/Jaaktoom-alt/global-sales-commander/data/muugiandmed_capstone.csv
- Avaldatud rakendus: https://global-sales-commander-ehszcrsdp5adtpdzl8buaw.streamlit.app/

Community Cloud kasutab main-haru app.py faili. CSV-d muuda ainult data-harus; nii ei pea rakenduse koodi muutma ega serverit taaskäivitama. ZIP-is olev CSV on ülesande algandmete koopia (620 kirjet). See ei ole võrguvea korral automaatselt kasutatav varuallikas.

## Andmete uuendamine

1. Tee CSV-st varukoopia. Ava GitHubis data-haru muugiandmed_capstone.csv.
2. Lisa või muuda õppeandmeid nõutud veerustruktuuris ning salvesta samasse harusse. Ära lisa isikuandmeid ega saladusi.
3. Hoia rakendus avatuna. Automaatne kontroll toimub iga 15 sekundi järel. Rakendus võrdleb faili SHA-256 räsi ja muutuse korral uuendab kogu vaadet (ka KPI-d, filtrid ja graafikud).
4. Käsitsi kontrolliks vajuta eraldi „Värskenda kohe“.
5. Kontrolli kirjeridu, viimase eduka päringu aega, KPI-sid ning graafikuid. Katsete lõpus taasta 620 algkirjet. Külgribal saab vajaduse korral muuta Raw-URL-i.

## Piirangud

GitHub Raw vahesalvestus ja võrk võivad viivitada; 15 sekundit on kontrollintervall, mitte garanteeritud andmete saabumisaeg. Automaatkontroll töötab aktiivse brauseriseansi ajal, mitte pärast lehe sulgemist. Community Cloud võib vajada äratamist. Võrgu- või vorminguvea korral näidatakse viimaseid korrektseid andmeid aegunutena; algse korrektse andmestiku puudumisel ei näidata valenäitajaid. SHA-256 sõltub ka faili reavahetustest ja kodeeringust; GitHubis ja ZIP-is olevad algkirjed on samad, kuigi faili baidid võivad erineda.

## Kontrollarvud

- Kõik filtrid: 620 kirjet; müügisumma 1 117 543,96; kasum 160 041,77; marginaal 14,32%.
- Euroopa: 236 kirjet; müügisumma 433 104,56; kasum 60 659,58.
- Euroopa ja Tehnika: 87 kirjet; müügisumma 212 918,47; kasum 21 458,09.
- 11.01.2023: 4 kirjet; müügisumma 20 147,48; kasum 2 156,74.

Vaata eraldi enesekontrolli protokolli ja ajamärkidega katseprotokolli, kus on tegelikud testid ning tulemused.
