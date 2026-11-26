# MW DigiKracht – website

Snelle statische website voor **mwdigikracht.nl**. Geen WordPress, geen database, geen cookies en geen JavaScript op de pagina's.
De site wordt gebouwd uit gewone tekstbestanden (markdown) door één Python-script, `build.py`, zonder extra pakketten.

## Wat zit erin

| Map / bestand | Wat het is |
|---|---|
| `content/` | Alle teksten: homepage, oplossingen, doelgroeppagina's, kennisbankartikelen en losse pagina's |
| `static/` | Stijl (`style.css`), logo en iconen, lettertype (Inter, lokaal) |
| `build.py` | De generator en de SEO-controle |
| `public/` | De kant-en-klare site (wordt gemaakt, niet zelf aanpassen) |
| `preview/` | Eén bestand waarin de hele site te bekijken is (wordt gemaakt) |
| `.github/workflows/deploy.yml` | Zet de site automatisch online via GitHub Pages |

## Lokaal bouwen en bekijken

Je hebt alleen Python 3.9 of nieuwer nodig.

```
python build.py            # bouwt de site in public/ en draait de SEO-controle
python build.py --strict   # zoals hierboven, maar faalt bij open punten of fouten (zo draait hij ook online)
python build.py --preview  # maakt ook preview/index.html
python -m http.server 8000 --directory public   # bekijk de site op http://localhost:8000
```

Open `public/index.html` niet direct met dubbelklik: de links zijn "vanaf de hoofdmap" geschreven, dus je hebt de kleine webserver hierboven nodig.

## Een kennisbankartikel toevoegen

1. Maak een bestand in `content/articles/`, bijvoorbeeld `content/articles/mijn-onderwerp.md`.
2. Zet bovenaan de gegevens tussen `---` en schrijf daaronder de tekst.
3. Loop de [kwaliteitscriteria voor kennisartikelen](#kwaliteitscriteria-voor-kennisartikelen) langs. Die gelden voor elk nieuw en elk bijgewerkt artikel.
   Kies bij het artikel ook `themes:` (een of meer thema's, zie [Thema's en doelgroepen](#themas-en-doelgroepen)) en, waar het past, `groups:` en `audience:`.
4. Draai `python build.py`. Kijk naar de meldingen onderaan: elke waarschuwing is een SEO-tip of een kwaliteitspunt.
5. Commit en push naar `main`. De site wordt dan automatisch bijgewerkt.

```
---
kind: article
path: /kennisbank/mijn-onderwerp/
title: Korte titel met het onderwerp (liefst maximaal 60 tekens)
h1: De kop boven het artikel
description: Een samenvatting van 70 tot 160 tekens die iemand in Google zou willen aanklikken.
summary: Het antwoord op de vraag in twee tot vier zinnen. Dit komt bovenaan in het gele kader.
audience: [begeleiders, naasten]
related: [/maatwerk-digitale-ondersteuning/, /kennisbank/zelfstandigheid-vergroten/]
date: 2026-12-01
updated: 2026-12-01
---
## Eerste tussenkop

Tekst. Gebruik korte alinea's en gewone taal.

## Veelgestelde vragen

### Een vraag die mensen echt stellen?

Een kort, helder antwoord.
```

Handige regels voor artikelen die goed gevonden worden:

- **Eén onderwerp per artikel**, met een titel die lijkt op de vraag die iemand intypt.
- **Begin met het antwoord** (het veld `summary`). Dat kader gebruiken zoekmachines en AI-systemen het liefst.
- **Gebruik tussenkoppen** (`##`) in de vorm van een vraag of duidelijke aanduiding. Gebruik nooit een `#`: de h1 komt uit het veld `h1`.
- **Sluit af met `## Veelgestelde vragen`** (met `###` per vraag). Dat wordt automatisch gemarkeerd voor zoekmachines.
- **Link naar minstens één oplossingspagina** en kies bij `related` twee tot drie pagina's.
- **Wijzig `updated`** als je een artikel inhoudelijk bijwerkt, zodat de sitemap het goed meldt.
- Gebruik `audience`: `begeleiders`, `naasten` en/of `jezelf`. Een artikel verschijnt dan ook op de juiste doelgroeppagina als je het daar bij `articles` toevoegt.

Ondersteunde opmaak: `##` en `###` koppen, lijsten met `-` en `1.`, tabellen met `|`, citaten met `>`, **vet**, *cursief*, `code` en [links](/contact/).

### Extra's voor wetenschappelijke of beeldrijke artikelen

Voorbeeld: `content/articles/beeldschermapneu-autisme-prikkelverwerking.md`. Alles hieronder is optioneel.

- **Eigen zoektitel:** `seo_title: Titel | MW DigiKracht` zet precies die tekst in de browsertitel en in Google. `title` blijft de korte naam voor kaarten, de feed en `llms.txt`. De SEO-controle waarschuwt boven 62 tekens (Google knipt af rond 600 pixels).
- **Afbeelding bovenaan:** `image: /img/naam.webp` en `image_alt: beschrijving`. Zet het bestand in `static/img/`. Staat er naast een bestand met `-640` achter de naam (`naam-640.webp`), dan krijgen telefoons automatisch de kleinere versie. Breedte en hoogte worden zelf ingevuld.
- **Afbeelding voor delen op social media:** `og_image: /img/og-naam.jpg`, 1200 bij 630 pixels. Zonder dit veld wordt `og-default.png` gebruikt.
- **Afbeelding in de tekst:** een eigen regel `![beschrijving voor mensen die het plaatje niet zien](/img/naam.webp "Bijschrift onder het plaatje")`. Een alt-tekst is verplicht.
- **Bronverwijzingen:** typ `[1]` achter een zin. Dat wordt een klein nummer dat naar de bronnenlijst springt. Zet onderaan, na de veelgestelde vragen, een kop `## Bronnen en wetenschappelijke literatuur` met een genummerde lijst (`1. ...`, elke bron op één regel). Webadressen worden vanzelf links. Staat er een `[3]` zonder bron 3, dan geeft de controle een fout.
- **Controledatum:** `reviewed: 2026-12-01` laat bovenaan het artikel "Inhoudelijk gecontroleerd op ..." zien en komt in de gestructureerde data (`lastReviewed`). Vul dit **alleen** in als de inhoud en de bronnen echt zijn gecontroleerd, zie hieronder. Zonder dit veld staat er niets.
- **Eigen disclaimer:** `disclaimer: tekst` vervangt de standaardtekst onder het artikel.
- **Zoekwoorden:** `keywords: [woord een, woord twee]` komt in de gestructureerde data. Google gebruikt de oude meta-tag voor zoekwoorden niet meer, dus zorg vooral dat de woorden in kop, kort antwoord en tekst staan.
- `reviewed_by`: naam van wie de inhoud en bronnen heeft gecontroleerd (wordt getoond naast de controledatum). Laat je het weg, dan wordt alleen de datum getoond en in de gestructureerde data de site-eigenaar genoemd.
- Afbeeldingen mogen ook `.svg` zijn (zet `width` en `height` op het `<svg>`-element). Gebruik een eenvoudige datavisual met exact gecontroleerde cijfers en een bijschrift met de vindplaats, liever dan een illustratie die metingen suggereert.

## Thema's en doelgroepen

De kennisbank heeft zes thema's. Elk thema is een eigen pagina onder `/kennisbank/thema/<naam>/` met een korte inleiding en alle artikelen die erbij horen. Een artikel kan bij meerdere thema's horen en blijft toch maar op één adres staan. Er wordt niets gedupliceerd.

| Thema (`themes:`) | Bestand |
|---|---|
| `autisme-prikkelverwerking` | `content/themes/autisme-prikkelverwerking.md` |
| `verstandelijke-beperking` | `content/themes/verstandelijke-beperking.md` |
| `dagstructuur-eigen-regie` | `content/themes/dagstructuur-eigen-regie.md` |
| `spanningsregulatie-welzijn` | `content/themes/spanningsregulatie-welzijn.md` |
| `technologie-in-de-zorg` | `content/themes/technologie-in-de-zorg.md` |
| `wetenschap-praktijk` | `content/themes/wetenschap-praktijk.md` |

In het artikel zet je bovenin de front matter bijvoorbeeld:

```
themes: [autisme-prikkelverwerking, spanningsregulatie-welzijn]
groups: [autisme, vb]
audience: [begeleiders, naasten]
```

- `themes`: een of meer thema's uit de tabel. De naam is het laatste deel van het adres van de themapagina.
- `groups`: voor welke groep het artikel is bedoeld: `autisme`, `vb` (verstandelijke beperking in het algemeen), `lvb`, `mvb`, `evb`, `emb`. Laat leeg als het artikel niet voor een specifieke groep is. Gebruik een specifiekere waarde alleen als het artikel dat ook echt onderbouwt.
- `audience`: wie het artikel leest: `jezelf`, `naasten`, `begeleiders`, `organisaties`.

De bouw geeft een fout bij een onbekend thema, een onbekende waarde bij `groups` of `audience`, een thema zonder artikelen en een artikel met thema `wetenschap-praktijk` zonder bronnenlijst. Een artikel zonder thema geeft een waarschuwing.

Een nieuw thema toevoegen? Maak een bestand in `content/themes/` met `kind: theme`, een `path` onder `/kennisbank/thema/`, `nav_title`, `card`, `icon` en `order`, en zet het thema bij minstens één artikel. Zoeken en filters zijn bewust niet gebouwd: de thematiles en een statische lijst volstaan tot er veel artikelen zijn.

## Kwaliteitscriteria voor kennisartikelen

Deze criteria gelden **altijd**: bij het schrijven van een nieuw artikel en bij het bijwerken van een bestaand artikel. Ze gelden ook als een artikel met hulp van een AI-assistent wordt voorbereid. De site gaat over zorg en wordt gelezen door begeleiders en naasten, dus liever een artikel minder dan een artikel dat niet klopt.

### Bronnen en cijfers

- Raadpleeg de originele wetenschappelijke publicaties, niet alleen samenvattingen, nieuwsberichten of de samenvatting van een AI.
- Controleer ook tabellen, afbeeldingen en figuren. Cijfers staan soms alleen in een figuur en niet in de lopende tekst. (Bij het artikel over beeldschermapneu stond het percentage adempauzes alleen in figuur 1 van het onderzoek.)
- Verifieer cijfers, auteurs, publicatiedata en DOI-links aan de hand van de publicatie zelf.
- Verwijs bij voorkeur naar vrij toegankelijke wetenschappelijke publicaties, zodat lezers de bron zelf kunnen nalezen.
- Verzin nooit bronnen of onderzoeksresultaten. Kun je iets niet vinden of controleren, laat het dan weg of schrijf erbij dat het niet is gecontroleerd.
- Noteer de vindplaats van belangrijke cijfers (bijvoorbeeld "figuur 1, p. 1592") in de tekst of het bijschrift, en bewaar zelf een korte aantekening van de controle: wie, wanneer, welke versie van de bron en wat is nagelopen. Zet dat in `bronbestanden/controle/` (staat niet op de website).
- Het percentage of getal hoort bij wat er is geteld. Schrijf dus niet "65% van de deelnemers" als het om 65% van de adempauzes gaat.

### Zorgvuldig formuleren

- Maak onderscheid tussen wetenschappelijk bewijs, mogelijke verklaringen en de visie van MW DigiKracht. Woorden als "uit onderzoek blijkt", "een mogelijke verklaring is" en "onze visie is" laten de lezer zien waar iets op rust.
- Benoem de beperkingen van het onderzoek: kleine groep, korte duur, jonge en gezonde deelnemers, één enkele studie.
- Generaliseer onderzoeksresultaten niet zomaar naar mensen met autisme of een verstandelijke beperking. Schrijf erbij als onderzoek bij deze groep ontbreekt.
- Doe geen onbewezen gezondheidsclaims, in teksten én in afbeeldingen. Een illustratie laat geen effecten zien die niet zijn gemeten (denk aan vermoeidheid of hoofdpijn) en krijgt een bijschrift als ze schematisch is.
- Benoem onzekerheden expliciet.
- Benoem schematische beelden en AI-illustraties als zodanig in het bijschrift, en laat geen metingen, vermoeidheid, pijn of andere effecten zien die niet zijn onderzocht (geen lege batterijen, hoofden met flitsen of verzonnen grafieken).
- Laat de definitieve inhoud altijd door een mens goedkeuren. Laat bij medische onderwerpen zo nodig een deskundige meelezen.

### Vindbaarheid en toegankelijkheid

- Geef elk artikel passende SEO-instellingen: een eigen titel en omschrijving, een kort antwoord, minstens twee gerelateerde pagina's bij `related` en een of meer interne links in de tekst.
- Geef elke afbeelding een bruikbare alt-tekst (`image_alt` of de tekst tussen `![` en `]`) en, voor delen op social media, een `og_image`. Breedte en hoogte worden vanzelf ingevuld.

De bouw (`python build.py`) controleert wat te controleren is: ontbrekende interne links, `related`, alt-teksten, `og_image`, bronverwijzingen zonder bron en ongeldige datums. De inhoudelijke punten hierboven kan alleen een mens nalopen.

### Controledatum

Gebruik `reviewed: JJJJ-MM-DD` om te laten zien wanneer een artikel inhoudelijk is gecontroleerd.

- Vul de datum **alleen** in als alle punten hierboven voor dit artikel zijn nagelopen en dat ook echt is gedaan. Is dat nog niet gebeurd, laat het veld dan weg. Een artikel zonder controledatum is geen fout.
- De datum zegt dat een mens de bronnen en cijfers heeft nagelopen. Zet hem dus niet in "voor de zekerheid".
- Pas je het artikel inhoudelijk aan, controleer dan opnieuw, zet `updated` op de nieuwe datum en zet daarna `reviewed` op de datum van de nieuwe controle. De bouw waarschuwt als `updated` later is dan `reviewed`. Haal `reviewed` weg als je de nieuwe controle nog niet hebt gedaan.
- De bouw geeft een fout als `reviewed` in de toekomst ligt of voor de publicatiedatum.
- Leg met `reviewed_by` vast wie heeft gecontroleerd. Zonder naam blijft alleen de datum zichtbaar.

### Korte checklist voor het publiceren

- [ ] Alle bronnen in de originele publicatie opgezocht en de DOI-links geprobeerd
- [ ] Cijfers vergeleken met tabellen en figuren in de publicatie
- [ ] Bewijs, mogelijke verklaring en eigen visie zijn uit elkaar te houden
- [ ] Beperkingen en onzekerheden staan in de tekst
- [ ] Geen generalisatie naar mensen met autisme of een verstandelijke beperking zonder onderzoek
- [ ] Teksten en afbeeldingen suggereren geen effecten die niet zijn aangetoond
- [ ] Interne links, `related`, alt-teksten en `og_image` ingevuld, `python build.py` geeft geen fouten
- [ ] `reviewed` alleen ingevuld als het bovenstaande echt is gedaan

## Open punten ([[...]])

Alles wat nog ingevuld moet worden staat in de tekst als `[[tekst]]` en is geel gemarkeerd. De bouw laat ze zien onder "OPEN PUNT".
Met `--strict` gaat de site pas online als alles is ingevuld. Zoek ze met: `grep -rn "\[\[" content build.py`.

## Voorlopige versie en live

In `build.py` staat bovenin `phase`. Er zijn twee fasen:

- `phase='voorlopig'` (nu): de artikelen en uitleg staan online, maar het aanbod is "binnenkort". Er staat een gele balk bovenaan, de hoofdknop heet "Wat komt eraan" en leidt naar `/binnenkort/`, offertes en prijzen worden niet genoemd, en de footer en Over mij zeggen dat de KvK-inschrijving volgt (verwacht januari 2027). Zakelijke gegevens die er nog niet zijn (KvK-nummer, adres, telefoon) hoeven dan niet ingevuld te zijn.
- `phase='live'`: de normale site met "Plan een gesprek", offerte-uitleg en alle zakelijke gegevens. De pagina `/binnenkort/` wordt dan niet meer gebouwd. `--strict` faalt dan zolang KvK-nummer, naam bij de KvK, bezoekadres, telefoonnummer en werkgebied niet zijn ingevuld.

Tekst die per fase verschilt, zet je in een markdownbestand tussen `{{#voorlopig}}` en `{{/voorlopig}}` of tussen `{{#live}}` en `{{/live}}` (elk op een eigen regel). Dat werkt ook voor regels in de front matter. Een pagina die alleen in de voorlopige fase bestaat, krijgt `only: voorlopig`.

**In januari, als je KvK-nummer er is:**

1. Vul de open punten in (`grep -rn "\[\[" content build.py`), onder andere `kvk` in `build.py`.
2. Zet `phase='live'`.
3. Loop de oplossingspagina's na op `status`, en haal het label weg waar het aanbod er echt is.
4. Bouw met `python build.py --strict` en zet online.

## Social media-kanalen

Zet je kanalen in `build.py` bij `social`, bijvoorbeeld `{'LinkedIn': 'https://www.linkedin.com/company/…', 'Facebook': 'https://www.facebook.com/…'}`. Ze verschijnen dan in de footer en op `/binnenkort/` en komen in de gestructureerde data (`sameAs`). Alleen volledige `https://`-links zijn toegestaan. Zonder kanalen staat er een zin dat ze binnenkort volgen.

## Online zetten met GitHub Pages

1. Maak een nieuwe (lege) repository op GitHub, bijvoorbeeld `mwdigikracht-site`, en push deze map naar de branch `main`.
2. Ga naar **Settings → Pages** en kies bij Source: **GitHub Actions**.
3. Zodra het domein `mwdigikracht.nl` is gekocht: vul het bij **Settings → Pages → Custom domain** in en zet **Enforce HTTPS** aan (kan een paar uur duren).
4. Stel bij je domeinregistrar de volgende DNS-records in:

| Type | Naam | Waarde |
|---|---|---|
| A | `@` | 185.199.108.153 |
| A | `@` | 185.199.109.153 |
| A | `@` | 185.199.110.153 |
| A | `@` | 185.199.111.153 |
| AAAA | `@` | 2606:50c0:8000::153 |
| AAAA | `@` | 2606:50c0:8001::153 |
| AAAA | `@` | 2606:50c0:8002::153 |
| AAAA | `@` | 2606:50c0:8003::153 |
| CNAME | `www` | `<jouw-github-naam>.github.io` |

Controleer de actuele waarden altijd in de GitHub-documentatie ("Managing a custom domain for your GitHub Pages site"), omdat ze kunnen veranderen.

**Volgorde en veiligheid.** Zet het domein eerst in GitHub (stap 3) en pas daarna de DNS-records (stap 4). Wijzen de records al naar GitHub terwijl het domein daar nog nergens aan hangt, dan kan een ander het domein in zijn eigen repository claimen. Verifieer het domein daarom ook bij **Settings → Pages → Add a domain** (je plaatst dan een TXT-record in de DNS).

**Bij Mijndomein (DNS instellen).**

- Verwijder de vier regels die naar de standaardpagina van Mijndomein wijzen: de twee A-regels (`mwdigikracht.nl` en `*.mwdigikracht.nl`, 213.249.67.10) en de twee AAAA-regels (dezelfde namen, 2a01:448:2001::10).
- Voeg de 4 A-regels, de 4 AAAA-regels en de CNAME-regel uit de tabel toe. Als naam gebruikt het paneel de volledige naam, dus `mwdigikracht.nl` voor de hoofdnaam en `www.mwdigikracht.nl` voor de CNAME. De waarde van de CNAME eindigt in dit paneel met een punt, bijvoorbeeld `wesselsgaming.github.io.`
- **Laat staan:** de drie `soverin…_domainkey` CNAME-regels, `_dmarc`, de twee MX-regels en de TXT-regel met `v=spf1`. Dat is de e-mail van `info@mwdigikracht.nl`.
- Klik op **Opslaan**. Het kan tot 24 uur duren voor de wijziging overal zichtbaar is.

De site draait alleen goed op een eigen domein (of op `<naam>.github.io` als deze map de hoofdsite van dat account is), omdat alle links vanaf de hoofdmap beginnen.

## Na het live gaan

1. **Google Search Console**: voeg `mwdigikracht.nl` toe als domein (verificatie via een DNS-record) en dien `https://mwdigikracht.nl/sitemap.xml` in. Vraag daarna indexering aan voor de homepage.
2. **Bing Webmaster Tools**: importeer de site uit Search Console. Bing voedt ook veel AI-zoekers.
3. **E-mail**: maak `info@mwdigikracht.nl` aan, anders gaan de knoppen "Plan een gesprek" nergens heen.
4. **KvK, privacyverklaring en "Over mij"**: vul de open punten in en laat de privacyverklaring nalezen.
5. Vraag mensen uit je netwerk, zorgorganisaties en vakpagina's om naar je site te linken. Zulke links wegen voor vindbaarheid zwaar.

## Wat de SEO-controle bij elke bouw nakijkt

Unieke titel (maximaal 62 tekens) en omschrijving (70 tot 160 tekens) per pagina, één h1 en een logische kopvolgorde, canonical-links, Open Graph-gegevens, werkende interne links en ankers, afbeeldingen met alt-tekst, afmetingen en een bestaand bestand (ook de delen-afbeelding), bronverwijzingen die naar een bron wijzen, geldige gestructureerde data (JSON-LD), een sitemap met alle pagina's, pagina's zonder inkomende links, geldige datums en een controledatum die niet in de toekomst of voor de publicatie ligt, artikelen zonder interne links of gerelateerde pagina's, onbekende thema's, doelgroepen en groepen, thema's zonder artikelen, dubbele id's, verkeerd geneste HTML en niet-ingevulde open punten.

Daarnaast maakt de bouw `sitemap.xml`, `robots.txt` (alle zoekmachines en AI-bots toegestaan), `llms.txt`, `feed.xml` en een 404-pagina.

## Techniek in het kort

- Eén stijlblok in elke pagina (geen apart bestand dat het tonen vertraagt), geen JavaScript, lettertype lokaal (geen Google Fonts) en vooraf geladen.
- Schone adressen (`/dagplanning-autisme/`), `lang="nl"`, kruimelpad, "kort antwoord"-kader, vraag-en-antwoordblokken, auteursblok met disclaimer bij artikelen.
- Toegankelijk: "ga naar de inhoud"-link, zichtbare focus, voldoende contrast, grote klikvlakken en rustige bewegingen.
- Lettertype Inter staat onder de SIL Open Font License (`static/fonts/LICENSE-Inter.txt`).

## Beheerscherm

Een scherm waarmee je zonder code artikelen kunt toevoegen is nog niet gemaakt. De keuze daarvoor staat open (zie het gesprek). Tot die tijd werkt het via een markdownbestand zoals hierboven, wat ook direct in de GitHub-website kan (knop **Add file → Create new file**).

## Bronbestanden (niet op de website)

De map `bronbestanden/` wordt niet gepubliceerd. Hier staan originele bestanden die niet meer op de site staan, zoals de eerste illustratie `rustige-natuurbeelden-versus-korte-filmpjes.webp` uit het artikel over beeldschermapneu (vervangen door een neutrale datavisual, omdat de pictogrammen effecten suggereerden die niet zijn gemeten). Zet daar ook aantekeningen van bronnencontroles (`bronbestanden/controle/`).

## Status van een oplossing en de eigen naam

- Een oplossing die nog niet kant-en-klaar is, krijg je in de front matter met `status: in ontwikkeling` en een korte `status_note:`. Dan staat er een label op de kaart en een gele notitie bovenaan de pagina. Haal beide weg als het aanbod er echt is.
- De naam van de eigenaar staat alleen op de pagina Over mij. Artikelen, de auteurbox, de feed en de gestructureerde data noemen MW DigiKracht als afzender. Zet de naam daar niet terug zonder dat je het wilt. De naam zoals die bij de KvK staat moet wel op de website te vinden zijn: die plek is de sectie "Zakelijke gegevens" op Over mij.
