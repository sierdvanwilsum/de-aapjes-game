# DE AAPJES werkafspraken

- Gebruik GitHub voor code, het bestaande Supabase-project **Portfolio Website 2.0** voor blijvende spelstatus en media, en Vercel voor de online versie.
- Wijzig in Supabase uitsluitend `aapjes_`-tabellen, AAPJES-functies en de bucket `de-aapjes-media`. Raak portfolio-tabellen, portfoliofuncties en `portfolio-media` niet aan.
- Bewaar persoonlijk bronmateriaal onder `bronmateriaal/` lokaal. Publiceer deze bestanden niet in Git of als statische Vercel-assets. Upload speelmedia naar `de-aapjes-media` en leg de resulterende URL in de spelcatalogus vast. Verwijder originelen nooit.
- Werk per wijziging in deze volgorde: lokale code en indien nodig Supabase aanpassen; relevante lokale tests uitvoeren; code naar GitHub pushen; de nieuwe Vercel-deployment controleren; de daadwerkelijke online pagina en relevante API/media op telefoon- en tv-formaat controleren. Noem onderdelen alleen werkend als de online controle is geslaagd.
- Houd `public/` en `web/` synchroon voor frontendwijzigingen; Vercel publiceert `web/`.
- Behoud bestaande content, instellingen en resultaten tenzij de opdracht expliciet een nieuwe speelsessie start. Een nieuwe sessie mag geen spelcontent of Storage-bestanden verwijderen.
- Gebruik nooit service-role-sleutels in frontendcode of Git. Uploads gaan met een hostgeautoriseerde signed upload direct van browser naar Supabase Storage.
