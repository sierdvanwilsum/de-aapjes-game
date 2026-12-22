# DE AAPJES 🙈🙊🐒🐵 — Christmas Game Edition 2026

## Werkwijze na de online test

De vaste werkwijze staat in [AGENTS.md](AGENTS.md). De online spelmedia horen in de privébucket `de-aapjes-media`; het oorspronkelijke bronmateriaal blijft lokaal en wordt niet naar GitHub gepusht. `python3 -B scripts/restore_media.py` uploadt ontbrekende lokale bestanden via de online hostcode en werkt de AAPJES-catalogus bij. `python3 -B scripts/restore_media.py --verify-only` test alle catalogusmedia via de echte Vercel-URL. De hostomgeving kan daarnaast zelf foto's en video's direct naar Supabase uploaden, een locatie op de kaart zetten en de speelvolgorde en actieve locaties beheren.

De host kan met **START KERSTDINER** een schone definitieve sessie starten. Testresultaten, spelers en bots worden daarbij gewist; vragen, media en instellingen blijven bewaard. De definitieve sessie heeft maximaal tien echte spelers. Instagram Higher or Lower toont alle spelers dezelfde vergelijking met 25 seconden antwoordtijd. De langste streak wint.

De standaardvolgorde is Perfect 20 → Rebus Race → Auction 1 (Pink Prison) → Instagram Higher or Lower → GeoGuessr → Auction 2 (Mystery Auction · Gouden Joker) → Memory Madness → Closest Wins → Auction 3 (Mystery Auction · Mystery Wheel) → Minority Game → Auction 4 (TikTok Challenge) → Reaction Battle → Auction 5 (René Le Blanc Challenge) → Award Show.

## Snel starten

Vereist **Python 3.9 of nieuwer**.

```bash
cd "/Users/operationeellaptop/Desktop/Ai projecten/De aapjes game "
python3 -m pip install -r requirements.txt
python3 -B server.py
```

Open op de computer:

- **Tv met regieknoppen op dezelfde laptop:** <http://localhost:8765/?screen=control>
- **Host en contentbeheer:** <http://localhost:8765/?screen=host>
- **Tv zonder knoppen:** <http://localhost:8765/?screen=tv>
- **Speler op deze laptop:** <http://localhost:8765/?screen=player>

De terminal toont de hostcode, roomcode en de link voor telefoons. De hostcode staat ook in `runtime/host-pin.txt` (alleen leesbaar voor de lokale gebruiker). Open op iedere telefoon de getoonde `http://<lokaal-ip>:8765/?room=<code>` link, scan de QR-code op de tv of voer de roomcode handmatig in. Alle apparaten moeten op hetzelfde lokale netwerk zitten. Sta inkomende verbindingen op poort 8765 toe als macOS daarom vraagt. `ipconfig getifaddr en0` toont meestal het wifi-adres als de automatisch getoonde link niet klopt.

## Online hosting met Vercel en Supabase

De online variant gebruikt statische webbestanden en Python Functions op Vercel; de blijvende spelstatus, transacties en privé-media staan in het bestaande Supabase-project. Spelstatus wordt met compare-and-swap opgeslagen, en Realtime stuurt alleen kamer-ID en revisienummer (geen geheime biedingen of antwoorden). Alle online API-aanroepen vereisen serverconfiguratie; zet geheimen uitsluitend in Vercel Environment Variables.

Vercel projectinstellingen:

- Root Directory: repository-root.
- Build Command: `echo 'Preparing static web output'` (zorgt dat Vercel de bestaande frontendbestanden als output publiceert).
- Output Directory: `web` (staat in `vercel.json`).
- `public/` is the Vercel static-file mirror of `web/`; keep both in sync when changing frontend files.
- Installeer dependencies uit `requirements.txt`.
- `.vercelignore` sluit de lokale SQLite/SSE-server `server.py` uit; de online API staat uitsluitend in `api/`.
- Stel voor Production én Preview `SUPABASE_URL`, `SUPABASE_PUBLISHABLE_KEY`, `SUPABASE_SERVICE_ROLE_KEY` en een zelfgekozen sterke `HOST_PIN` in. `SUPABASE_SERVICE_ROLE_KEY` is strikt server-side en mag nooit `NEXT_PUBLIC_*` heten of in frontendbestanden/repository staan.
- De Vercel-functies geven een hostcode-login, QR-link en roomcode; spelers hoeven geen account te maken.

De Supabase-migraties staan in `supabase/migrations/`. Ze maken uitsluitend tabellen met prefix `aapjes_`, een privébucket `de-aapjes-media` en de Realtime-broadcast voor spelrevisies. De bestaande Portfolio-tabellen en `portfolio-media`-bucket worden niet aangepast. De gamebestanden worden naar de private bucket gekopieerd; de lokale bronbestanden en `.MOV`-originelen blijven bewaard. Een geldige game-token is vereist om een tijdelijke media-URL op te vragen.

De gratis Supabase-bucketlimiet is 50 MiB per object. Controleer de huidige Vercel- en Supabase-quota in hun dashboards; Free-projecten kunnen bij langdurige inactiviteit door Supabase worden gepauzeerd.

De **Tv met regieknoppen** is bedoeld voor de laptop die je met de televisie verbindt: dezelfde pagina toont de video's en telkens één grote knop voor de volgende stap. Bij GeoGuessr speel je eerst de video met de knop **Speel met geluid** af. Daarna klik je **Start gokfase op telefoons**. Bij de eerste locatie volgt een korte aftelling; bij volgende locaties opent de kaart direct. Na de timer verschijnt de uitslag met kaart, afstanden, dichtstbijzijnde en verst verwijderde speler. **Volgende ronde** toont meteen de volgende locatievideo. Bij Minority Game en Closest Wins verschijnen uitleg en aftelling alleen bij de eerste vraag; met **Volgende vraag** opent daarna meteen de nieuwe keuze of vraag. Uitslagen blijven staan tot jij verder klikt. Extra functies zoals pauzeren, overslaan en inhoud bewerken staan onder **Extra regie en instellingen**. Daar staat ook **Ronde afronden**: tijdens iedere actieve of gepauzeerde speelronde, ook Rebus en Instagram, toont die meteen de uitslag of het veilingduel. Niet beantwoorde Instagram-vragen tellen als fout; vóór de start en na de uitslag is de knop uitgeschakeld. Heb je op deze laptop ook al als speler ingelogd, dan kun je onder **Speel zelf mee op deze laptop** je eigen spelerpagina openen. Klap dat paneel tijdens het spiegelen naar de tv dicht als je je antwoorden geheim wilt houden.

Stop de server met `Ctrl+C`. De voortgang blijft bewaard in `runtime/game.sqlite3`; opnieuw starten herstelt de kamer. Maak voor een back-up een kopie van de hele `runtime/` map.

## Spelen

1. Log als host in op **Tv met regieknoppen** op de laptop die aan de televisie hangt. Op die pagina zie je de live tv-presentatie en bedien je de rondes, pauzes, video's en onthullingen. Open **Host en contentbeheer** in een tweede tab als je tussendoor gegevens wilt aanpassen.
2. Laat spelers via QR/link/roomcode deelnemen. Wie zijn pagina vernieuwt, blijft aangemeld via een lokaal opgeslagen token.
3. Kies **Start eerste ronde**, of selecteer een spel handmatig. Iedere ronde heeft een intro, countdown, speelinterface en uitslag.
4. Gebruik **Pauzeer**, **Hervat**, **Sla ronde over** en **Speel opnieuw** in de regiekamer. Opnieuw spelen draait de score en budgetwijzigingen van die ronde terug voordat de nieuwe poging begint.
5. Gebruik het tabblad **Content** om opdrachten, vragen, antwoorden en afbeeldingen zonder code te bewerken. In **Speelschema** kun je onderdelen verplaatsen, verwijderen en toevoegen.
6. Kies **Start prijsuitreiking**. De host onthult handmatig plaats 3, 2 en 1, daarna de overige spelers, de laatste twee, het volledige klassement en de individuele awards.

**Hele spel opnieuw beginnen:** open **Host en contentbeheer**, klik daar op **↺ RESET HELE SPEL** en bevestig. Deze knop staat niet op het tv-scherm met regieknoppen. De app maakt een nieuwe roomcode, wist spelers en spelresultaten, zet het schema terug naar Perfect 20 en laat iedereen opnieuw deelnemen met 4 slokken. Opdrachten, vragen, locaties, media en de lokale GeoGuessr-koppelingen blijven bewaard.

**Testmodus:** de knop **Vul aan met 9 testspelers** voegt fictieve bots toe. Zij antwoorden automatisch, zodat de host alle rondes alleen kan bekijken. Voor een echte sessie start je daarna een nieuwe speelsessie. Handmatig toegevoegde spelers reserveren een naam en kunnen die via de deelnamelink claimen.

**Een minigame direct testen:** open **Overzicht**, kies onder **Kies zelf het volgende spel** een spel en klik **Start geselecteerd spel**. Klik op **Start countdown**; speel op je telefoon mee of laat de testspelers antwoorden. Bij de uitslag blijft het scherm staan. Instagram gaat na iedere gezamenlijke onthulling automatisch verder. Voor Closest Wins, Minority en GeoGuessr klik je na elke vraag op **Volgende vraag** en pas na de laatste op **Onthul eindklassement**. Opnieuw spelen en een nieuwe sessie wijzigen officiële scores; gebruik de testmodus voordat je de echte avond begint.

**Lokale GeoGuessr-map op de laptop:** open op de online versie **Tv met regieknoppen** en klap **Lokale GeoGuessr-media** open. Klik **Selecteer lokale mediamap** en kies in Finder `foto's voor aajes game` óf de onderliggende map `Videos geoguesser`. De zeven opgeslagen bestandsnamen worden automatisch herkend, ook als je direct de videomap kiest. Het paneel toont **7/7 gekoppeld**; je hoeft de bestanden en locaties niet opnieuw te bewaren. Klik **Controleer alle bestanden** vóór het diner. Na een browserherlaad kies je de map opnieuw. De bestanden blijven op de laptop en spelen op het hostscherm met geluid, pauze en herstart. Gebruik **Volledig scherm** wanneer de laptop op de tv is aangesloten. Een afzonderlijk tv-tabblad kan de lokale bestanden niet lezen.

**GeoGuessr met video en geluid:** de tv toont eerst de video of foto. Spelers zien op hun telefoon alleen dat ze naar de tv moeten kijken; de goktimer loopt nog niet. Klik **Speel met geluid** op de tv-regiepagina. De online versie geeft voorrang aan de compacte tv-video met ingebouwd geluid. Een geselecteerd lokaal bestand heeft voorrang. Voor lokaal afspelen kun je de compacte MP4-map `bronmateriaal/locaties/tv` kiezen. Oudere online bronvideo’s kunnen een apart AAC-audiospoor gebruiken. Gebruik de zichtbare knoppen voor pauze, opnieuw afspelen en volume. De zeven aangeleverde video’s hebben een eigen M4A-audiobestand in `bronmateriaal/locaties/audio/`. Voor nieuwe MP4- en M4V-bestanden in `bronmateriaal/locaties/` of via de host-upload maakt de server op macOS automatisch zo’n audiobestand bij de eerste afspeelbeurt. Daarna klik je **Start gokfase op telefoons**. Na de korte aftelling verschijnt de kaart op de telefoons en begint de ingestelde timer. Onder **Extra regie en instellingen** kun je **Test tv-geluid** gebruiken om de geluidsuitvoer van je laptop en televisie te controleren.

Bij Instagram Higher or Lower verschijnt de feedback bij de gezamenlijke onthulling. Bij Rebus Race krijgt iedere speler direct na zijn eigen antwoord **Goed** of **Fout** te zien. Een fout Rebus-antwoord mag opnieuw worden geprobeerd. Instagram gebruikt voor iedereen dezelfde vaste reeks van elf accounts, met 25 seconden per vergelijking. Bij Minority Game en andere spellen waarvan de uitkomst pas na alle inzendingen vaststaat, verschijnt persoonlijke feedback op het uitslagscherm. Geheugenantwoorden en Rebus-pogingen worden daar per antwoord als **goed** of **fout** gemarkeerd. Andere spelers zien iemands geheime antwoord pas na de onthulling.

**Minority Game:** zes opeenvolgende rondes vormen één spel en leveren pas na de gezamenlijke einduitslag slokken op. De zes paren staan in [bronmateriaal/minority](bronmateriaal/minority/), met herkenbare bestandsnamen. Op tv en telefoon staan de afbeeldingen naast elkaar met een VS-teken; de telefoonkaarten zijn aanklikbaar. Je kunt beide afbeeldingen per ronde vervangen onder **Host → Content → Minority Game**.

**Raderen en laatste veiling:** klik na de minigame-uitslag op **Volgende**. Het Wheel of Doom komt eerst voor de laagst geëindigde spelers. Daarna volgt het Wheel of Fortune voor de winnaar. De host start iedere draai, ook van het Shotjesrad, en klikt na de uitkomst op **Volgende**. Bij een uitkomst die een doelwit nodig heeft, kiest de host die speler. De host regelt de muziek bij de René Le Blanc Challenge zelf en kiest daarna **Gehaald** of **Niet gehaald**. Gehaald opent de prijsuitreiking. Niet gehaald opent eerst het Wheel of Doom.

## Spelregels en scores

Iedere speler begint met 4 **virtuele slokken**. Bij The Auction biedt iedereen een geheel getal van 0 tot het resterende budget. De speler met het laagste bod krijgt de opdracht aangeboden en betaalt niets; alle anderen betalen hun eigen bod. Bij gelijk laagste bod spelen die spelers een reactieduel met de groene knop; de langzaamste geldige tikker krijgt de opdracht aangeboden. In Auction 3 bepaalt de hoogste bieder welke TikTok wordt nagemaakt. Hoogste bieders met hetzelfde bod bepalen dit samen. In de Mystery Auction wint de hoogste bieder en betaalt alleen die speler. De winnaar krijgt een Joker die vóór een volgende open veiling kan worden ingezet. De speler met de opdracht kan op zijn telefoon de vrijwillige keuze vastleggen: opdracht doen, alcoholvrij alternatief of overslaan. De host kan die keuze ook op het regiescherm vastleggen. Dit verandert geen budget of score. Virtuele slokken staan los van daadwerkelijke consumptie; alcoholvrij bier en andere alcoholvrije dranken zijn gelijkwaardig. Na iedere volledige minigame ontvangt de nummer 1 t/m 10 respectievelijk 8, 6, 5, 4, 3, 2, 1, 1, 0 en 0 slokken. Bij een gelijke spelprestatie bepaalt de gemeten antwoordtijd de unieke eindpositie. Subrondes leveren geen slokken op. De prijsuitreiking toont ook verdiende, ingezette, betaalde en resterende slokken, tactisch gewonnen Auctions, aangeboden opdrachten en minigamescore. Een tactisch gewonnen Auction is de goedkoopste succesvolle ontsnapping: het laagste betaalde bod van de spelers die de opdracht niet kregen. Ingezet telt alle bevestigde biedingen; betaald telt alleen de afgetrokken biedingen.

Er is geen apart competitiepuntensysteem meer. Het avondklassement telt de **verdiende slokken uit minigames** op; Auctions trekken alleen betaalde biedingen van het beschikbare slokkenbudget af. Een gelijke eindprestatie wordt beslist met de antwoordtijd in milliseconden; bij spellen met meerdere vragen telt de totale antwoordtijd. Bij Instagram Higher or Lower telt de langste streak. Een gelijke streak wordt beslist door de tijd waarin die reeks is behaald. Perfect 20 heeft een verborgen klok en een limiet van 35 seconden. Instagram Higher or Lower is één spel met meerdere vragen; een fout antwoord sluit niemand uit. Closest Wins bestaat uit vier schatvragen: elke vraag levert alleen interne vraagpunten op. Pas de gezamenlijke einduitslag levert eenmaal slokken op. Minority Game bestaat uit zes beeldkeuzes; bij gelijke groepen en unanimiteit krijgt niemand een intern spelpunt. GeoGuessr gebruikt het ingestelde aantal unieke locaties en de totale afstand; geen pin kost 20.040 km. De host kan de interne vraagpunten van Closest Wins, timers, het GeoGuessr-rondenaantal, startbudgetten, opdrachten en de uitvoerder van de laatste veiling aanpassen.

De server bewaart ook gewonnen/verloren minigames, aangeboden opdrachten, verdiende, ingezette, betaalde en resterende slokken, tactisch gewonnen Auctions, beste reactie- en GeoGuessr-resultaten, beste geheugenprestatie en de gespeelde posities (waaruit de gemiddelde positie volgt). Bij reconnect blijven budget, score en beloningen behouden. Een definitieve minigamebeloning wordt eenmaal serverzijdig vastgelegd; herladen of de uitslag opnieuw openen kent niets extra toe. Een bestaande sessie behoudt eerder behaalde budgetten en resultaten wanneer de nieuwe standaardinstellingen worden ingelezen. **START KERSTDINER** begint de nieuwe vaste volgorde met 4 slokken per speler.

## Content en bulkimport

In de hostomgeving kun je JPG, PNG, WebP en GIF uploaden (maximaal 5 MB per bestand), en voor GeoGuessr ook MP4 of WebM (maximaal 50 MB). Voor GeoGuessr klik je op de kaart om de juiste locatie vast te leggen. Memory Madness toont 28 woorden twee minuten lang. Daarna hebben spelers 80 seconden om antwoorden in te vullen, gescheiden door komma's of nieuwe regels. De uitslag toont goede en foute antwoorden en vergeten woorden. Bij Memory Madness kun je woorden en afbeeldingen met labels toevoegen. De GeoGuessr-catalogus gebruikt de zeven aangeleverde videokoppelingen; persoonlijke bestanden blijven op de laptop.

Je kunt GeoGuessr-video's en -foto's ook rechtstreeks in [bronmateriaal/locaties](bronmateriaal/locaties/) zetten. Kies het bestand daarna in **Host → Content → GeoGuessr** via **Kies uit bronmateriaal/locaties** en bewaar de locatie. De map wordt zonder herstart opnieuw ingelezen. MP4, M4V en WebM worden aangeboden. De vijf aangeleverde MOV-bestanden hebben browsergeschikte M4V-kopieën gekregen; de originelen blijven in de map staan. Bestanden in deze map worden rechtstreeks geserveerd; gebruik voor een vlotte tv-weergave korte, gecomprimeerde video's.

De zeven aangeleverde videobeschrijvingen en adressen staan in [bronmateriaal/locaties/koppelingen.md](bronmateriaal/locaties/koppelingen.md), met de bestandskoppelingen in [koppelingen.json](bronmateriaal/locaties/koppelingen.json). Zes Nederlandse locaties en het Mallorca-perceel zijn speelbaar. Mallorca staat als laatste catalogusitem; de pin is het door de Spaanse kadasterdienst opgegeven middelpunt van polígono 1, parcela 39 in Alaró. De GeoGuessr-serie telt zeven unieke locaties, zonder fictieve Parijs- of andere voorbeeldrondes.

De elf aangeleverde Instagram-screenshots zijn uitgelezen. Accountgegevens en uitgesneden profielfoto's staan al in de voorbeeldcontent. De originele screenshots worden pas na beantwoording getoond, omdat ze de volgeraantallen verraden. Controleer de namen en cijfers in [bronmateriaal/instagram-gegevens.md](bronmateriaal/instagram-gegevens.md); de weergavenaam van `goos.vm` ontbreekt. Zie [bronmateriaal/README.md](bronmateriaal/README.md) voor toevoegen of vervangen van foto's.

**Download content en schema** exporteert één JSON-bestand met `players`, `catalog`, `schedule` en `settings`. **Importeer JSON-bestand** laadt dit in. Het voorbeeld staat in [examples/import-template.json](examples/import-template.json). Een geïmporteerde spelersnaam wordt gereserveerd; de speler claimt zijn profiel bij deelname met precies die naam. Foto's in bulkimport zijn URL's of paden naar al geüploade bestanden. Upload nieuwe bestanden eerst via de hostomgeving.

Contentvelden per spel:

| Spel | Belangrijkste velden |
| --- | --- |
| The Auction | `title`, `text`, `alternative` |
| Perfect 20 / Reaction Battle | `title` |
| Rebus Race | `title`, `image`, `caption_image` (alleen na uitslag), `answers` (lijst met schrijfwijzen) |
| Higher or Lower | Per account `username`, `name`, `photo`, `source_image`, `followers`, `following`, `posts` |
| Memory Madness | `items` (woorden), `cards` (lijst met `label` en `image`) |
| Closest Wins | `question`, `answer`, `unit`, `source` |
| Minority Game | `question`, `options` (precies twee teksten) |
| GeoGuessr | `image` of `video`, `hint`, `location`, `lat`, `lng` |

## Tests

```bash
python3 -B -m unittest discover -s tests -v
osascript -l JavaScript tests/ui_smoke.js  # macOS: rendert 114 schermvarianten
```

De tests controleren onder meer budgetgrenzen, geheime inzendingen, gelijk bod en duel, de verborgen Perfect 20-klok en time-out, Rebus-pogingen en vijfminutenlimiet, geheugen zonder dubbeltellingen en met kleine spelfouten, Higher or Lower-streaks, zes Minority-vragen, unieke GeoGuessr-locaties en strafafstand, Haversine-afstanden, reconnect en de handmatige finale.

## Techniek en grenzen

Deze computer had bij het bouwen geen Node.js of npm. Daarom gebruikt de app Python standaardbibliotheek, SQLite, server-sent events (SSE) en browser-JavaScript in plaats van React/Express/Socket.IO. De server beheert de officiële staat; browsers krijgen correcte antwoorden, geheime biedingen en GeoGuessr-coördinaten pas na de onthulling. Reactie- en Perfect 20-tijden worden lokaal op het toestel gemeten; zoals bij elk partyspel met vrije telefoons zijn gemanipuleerde clients niet volledig te voorkomen.

Alle spelonderdelen werken zonder externe spel-API's. Online hosting gebruikt Vercel Functions plus Supabase PostgreSQL/Realtime/Storage; de lokale ontwikkelserver blijft Python, SQLite en SSE gebruiken. GeoGuessr laadt Leaflet en OpenStreetMap-kaarttegels alleen wanneer de kaart nodig is; zonder internet verschijnt een eenvoudige klikbare wereldgrid als fallback. De Leaflet-kaart vermeldt © OpenStreetMap-bijdragers. QR-codes worden met de Python-dependency `qrcode` gegenereerd.
