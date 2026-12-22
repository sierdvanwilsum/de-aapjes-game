/* Multi-question game presentation layered onto the existing Christmas UI. */
const localGeoFiles = new Map();
let localGeoFolder = '';
let localGeoVersion = 0;
const geoFileType = name => /\.(mp4|m4v|mov|webm|ogv)$/i.test(name) ? 'video' : /\.(jpe?g|png|webp|gif|heic|avif)$/i.test(name) ? 'image' : '';
function findLocalGeo(name) {
  if(!name)return null;
  if(localGeoFiles.has(name))return {key:name,entry:localGeoFiles.get(name)};
  const basename=name.replace(/\\/g,'/').split('/').pop().toLocaleLowerCase();
  const matches=[...localGeoFiles].filter(([path])=>path.replace(/\\/g,'/').split('/').pop().toLocaleLowerCase()===basename);
  return matches.length===1?{key:matches[0][0],entry:matches[0][1]}:null;
}
function renderLocalGeoPanel() {
  const items=state?.admin?.catalog?.geo||[];
  const files=[...localGeoFiles.keys()];
  const mapped=items.filter(item=>item.enabled!==false&&item.local_file),found=mapped.filter(item=>findLocalGeo(item.local_file)).length;
  return `<details id="local-geo-panel" class="control-extra" data-catalog-key="${encodeURIComponent(JSON.stringify(items.map(x=>[x.local_file,x.location,x.lat,x.lng]))+files.join('|'))}"><summary>📁 Lokale GeoGuessr-media · ${localGeoFolder?`${found}/${mapped.length} gekoppeld · ${esc(localGeoFolder)}`:'selecteer je map'}</summary><p class="muted">Kies via Finder de map ‘foto's voor aajes game’ of direct ‘Videos geoguesser’. Bestaande koppelingen worden automatisch herkend; opnieuw bewaren is niet nodig. Alleen bestandsnamen en locaties staan online. Video's blijven op je laptop.</p><button class="btn secondary small" data-action="select-local-geo">Selecteer lokale mediamap</button> <button class="btn secondary small" data-action="check-local-geo">Controleer alle bestanden</button> <button class="btn secondary small" data-action="fullscreen-control">Volledig scherm</button><div class="local-geo-items">${items.map((item,i)=>{const match=findLocalGeo(item.local_file),saved=item.local_file||'',unlisted=saved&&!files.includes(saved);return `<div class="local-geo-item"><strong>${i+1}. ${esc(item.title||item.location||'Locatie')}</strong><small>${!saved?'Online media':match?`✅ Lokaal gevonden: ${esc(match.key)}`:`⚠️ Bestand niet gevonden: ${esc(saved)}`}</small><select data-local-geo-file="${i}"><option value="" ${!saved?'selected':''}>Gebruik bestaande online media</option>${unlisted?`<option value="${esc(saved)}" selected>${esc(saved)} · opgeslagen koppeling</option>`:''}${files.map(file=>`<option value="${esc(file)}" ${saved===file?'selected':''}>${esc(file)}</option>`).join('')}</select><input data-local-geo-location="${i}" aria-label="Locatienaam" placeholder="Locatienaam" value="${esc(item.location||'')}"><div class="local-geo-coords"><input data-local-geo-lat="${i}" type="number" step="any" aria-label="Breedtegraad" placeholder="Breedtegraad" value="${esc(item.lat??'')}"><input data-local-geo-lng="${i}" type="number" step="any" aria-label="Lengtegraad" placeholder="Lengtegraad" value="${esc(item.lng??'')}"></div><button class="btn secondary small" data-action="save-local-geo" data-index="${i}">Bewaar koppeling en pin</button><div class="button-row"><button class="btn secondary small" data-action="move-local-geo" data-index="${i}" data-direction="-1" ${i===0?'disabled':''}>↑ Eerder</button><button class="btn secondary small" data-action="move-local-geo" data-index="${i}" data-direction="1" ${i===items.length-1?'disabled':''}>↓ Later</button></div></div>`}).join('')}</div></details>`;
}
async function selectLocalGeoFolder() {
  const loaded=[];
  if(window.showDirectoryPicker) {
    const handle=await window.showDirectoryPicker({mode:'read'});
    localGeoFolder=handle.name;
    async function walk(dir,prefix='') {for await(const [name,entry] of dir.entries()) {if(entry.kind==='directory')await walk(entry,prefix+name+'/');else if(geoFileType(name))loaded.push([prefix+name,await entry.getFile()]);}}
    await walk(handle);
  } else {
    const input=document.createElement('input');input.type='file';input.webkitdirectory=true;input.multiple=true;
    const chosen=await new Promise(resolve=>{input.onchange=()=>resolve([...input.files]);input.oncancel=()=>resolve([]);input.click();});
    if(!chosen.length)return;
    localGeoFolder=chosen[0].webkitRelativePath.split('/')[0]||'Lokale map';
    for(const file of chosen) {const path=file.webkitRelativePath.split('/').slice(1).join('/')||file.name;if(geoFileType(path))loaded.push([path,file]);}
  }
  for(const entry of localGeoFiles.values())URL.revokeObjectURL(entry.url);
  localGeoFiles.clear();
  for(const [name,file] of loaded)localGeoFiles.set(name,{file,url:URL.createObjectURL(file)});
  localGeoVersion++;
  const mapped=state?.admin?.catalog?.geo?.filter(item=>item.enabled!==false&&item.local_file)||[];
  const found=mapped.filter(item=>findLocalGeo(item.local_file)).length;
  notify(`${loaded.length} bestanden gevonden · ${found}/${mapped.length} video's gekoppeld`);render();
}
async function checkLocalGeoFiles(items) {
  const errors=[];
  for(const [index,item] of items.entries()) {
    if(item.enabled===false||!item.local_file)continue;
    const entry=findLocalGeo(item.local_file)?.entry,type=geoFileType(item.local_file);
    if(!entry||!type){errors.push(`${index+1}. ${item.local_file}: bestand ontbreekt`);continue;}
    if(!Number.isFinite(Number(item.lat))||!Number.isFinite(Number(item.lng))||!item.location){errors.push(`${index+1}. ${item.local_file}: locatie of pin ontbreekt`);continue;}
    const media=document.createElement(type==='video'?'video':'img');
    const playable=await new Promise(resolve=>{let done=false;const finish=ok=>{if(!done){done=true;resolve(ok);}};media.onloadedmetadata=()=>finish(true);media.onload=()=>finish(true);media.onerror=()=>finish(false);media.src=entry.url;setTimeout(()=>finish(false),5000);});
    media.removeAttribute('src');
    if(!playable)errors.push(`${index+1}. ${item.local_file}: kan niet worden afgespeeld`);
  }
  return errors;
}
async function validateLocalGeoBeforeHost(action,payload) {
  if(screen!=='control'||!state?.host)return true;
  const c=state.current,geoStart=(action==='next'&&(!c||c.phase==='results')&&state.admin?.schedule?.[state.cursor]==='geo')||(action==='start'&&payload?.kind==='geo');
  const geoContinue=c?.kind==='geo'&&((action==='advance'&&['intro','preview','subresults'].includes(c.phase))||(action==='next'&&c.phase==='subresults'));
  if(!geoStart&&!geoContinue)return true;
  const catalog=state.admin?.catalog?.geo||[];
  if(!catalog.some(item=>item.enabled!==false&&item.local_file))return true;
  const items=catalog.filter(item=>item.enabled!==false&&!item.needs_pin&&!item.needs_match).slice(0,state.admin?.settings?.series_rounds?.geo||8);
  const errors=await checkLocalGeoFiles(items);
  if(errors.length){notify('Lokale GeoGuessr-media ontbreekt of werkt niet. Open het mappaneel.');alert(errors.join('\n'));return false;}
  return true;
}
document.addEventListener('click',async event=>{
  const button=event.target.closest('[data-action="select-local-geo"],[data-action="check-local-geo"],[data-action="save-local-geo"],[data-action="move-local-geo"],[data-action="fullscreen-control"]');
  if(!button)return;
  event.preventDefault();event.stopImmediatePropagation();
  try {
    if(button.dataset.action==='select-local-geo')await selectLocalGeoFolder();
    else if(button.dataset.action==='check-local-geo'){const errors=await checkLocalGeoFiles(state.admin.catalog.geo);alert(errors.length?errors.join('\n'):'Alle gekoppelde lokale bestanden zijn aanwezig en afspeelbaar.');}
    else if(button.dataset.action==='fullscreen-control'){if(document.fullscreenElement)await document.exitFullscreen();else await document.querySelector('.control-layout').requestFullscreen();}
    else if(button.dataset.action==='move-local-geo'){if(await host('move_catalog',{kind:'geo',index:Number(button.dataset.index),direction:Number(button.dataset.direction)}))notify('Speelvolgorde opgeslagen');}
    else {
      const i=Number(button.dataset.index),item=structuredClone(state.admin.catalog.geo[i]);
      const file=document.querySelector(`[data-local-geo-file="${i}"]`).value;
      if(file)item.local_file=file;else delete item.local_file;
      item.location=document.querySelector(`[data-local-geo-location="${i}"]`).value.trim();
      const lat=document.querySelector(`[data-local-geo-lat="${i}"]`).value.trim(),lng=document.querySelector(`[data-local-geo-lng="${i}"]`).value.trim();
      item.lat=Number(lat);item.lng=Number(lng);
      if(!item.location||!lat||!lng||!Number.isFinite(item.lat)||!Number.isFinite(item.lng)||Math.abs(item.lat)>90||Math.abs(item.lng)>180)throw Error('Vul de locatienaam en geldige coördinaten in.');
      if(!item.image&&!item.video&&!item.local_file)throw Error('Kies een lokaal bestand of behoud online media.');
      if(await host('catalog',{kind:'geo',index:i,item})){notify('Bestand en locatie opgeslagen');const panel=document.querySelector('#local-geo-panel');if(panel)panel.open=true;}
    }
  }catch(error){if(error.name!=='AbortError')notify(error.message);}
},true);
fieldDefs.higherlower = [
  ['username','Instagram-gebruikersnaam'],['name','Weergavenaam (leeg als onbekend)'],
  ['followers','Volgers','number'],['following','Volgend','number'],['posts','Berichten','number'],
  ['photo','Uitgesneden profielfoto','image'],['source_image','Origineel screenshot (alleen host)','source']
];
fieldDefs.geo = [
  ['title','Titel'],['hint','Hint'],['image','Locatiefoto','image'],['video','Locatievideo','video'],
  ['location','Locatienaam'],['lat','Breedtegraad','number'],['lng','Lengtegraad','number']
];
for(const kind of Object.keys(fieldDefs)) fieldDefs[kind].push(
  ['reward_first','Beloning winnaar','textarea'],
  ['reward_second','Beloning tweede plaats','textarea'],
  ['reward_third','Beloning derde plaats','textarea'],
  ['penalty_last','Straf of challenge verliezer','textarea'],
  ['other_consequences','Andere consequenties','textarea']
);
rules.perfect20 = 'Stop de verborgen klok zo dicht mogelijk bij 20 seconden. Er verschijnt geen lopende tijd. Na 35 seconden volgt een time-out.';
rules.rebus = 'Je hebt maximaal vijf minuten. Probeer zo vaak je wilt; de eerste juiste oplossing wint. Hoofdletters, spaties en # tellen niet mee. De spelling van alle woorden moet kloppen.';
rules.higherlower = 'Vergelijk het nieuwe account met het bekende account. Een goed antwoord telt mee voor de eindpositie. Een fout antwoord verbreekt je streak, maar je gaat door naar de volgende vraag. De meeste goede antwoorden winnen; bij een gelijk aantal beslist de hoogste streak.';
rules.minority = 'Zes keuzes vormen samen één spel. Per vraag krijgt alleen de minderheid één punt. Na iedere vraag zie je de groepen; na zes vragen volgt één eindklassement.';
function minorityPair(content,interactive=false) {
  const cards=[0,1].map(index=>{const label=esc(content.options[index]),picture=content.images?.[index];const inner=`${picture?`<img src="${esc(picture)}" alt="${label}">`:'<div class="minority-image-fallback">🎭</div>'}<strong>${label}</strong>`;return interactive?`<button class="minority-option" data-choice="${index}" aria-label="Kies ${label}">${inner}</button>`:`<div class="minority-option">${inner}</div>`;});
  return `<div class="minority-pair">${cards[0]}<div class="minority-vs">VS</div>${cards[1]}</div>`;
}
const gameGoals = {
  auction:'Bied zo slim mogelijk om de opdracht te ontlopen.',perfect20:'Stop de verborgen klok zo dicht mogelijk bij 20 seconden.',
  rebus:'Los de geheime rebus als eerste op.',higherlower:'Raad bij ieder nieuw Instagram-account of het meer of minder volgers heeft.',
  reaction:'Reageer zo snel mogelijk wanneer het scherm groen wordt.',memory:'Onthoud zo veel mogelijk woorden en vul ze daarna in.',
  closest:'Schat het juiste getal zo nauwkeurig mogelijk.',minority:'Kies de optie die volgens jou de kleinste groep kiest.',
  geo:'Bekijk samen de locatie en plaats daarna je pin op de kaart.'
};
const sipRewards=[7,6,5,4,3,3,2,1,0,0];
function sipRewardGuide() {
  return `<div class="sip-reward-guide">${(state?.sip_rewards||sipRewards).map((amount,index)=>`<span><b>${index+1}e</b> +${amount} 🍺</span>`).join('')}</div>`;
}
rules.higherlower='Iedereen krijgt dezelfde vergelijking en heeft 25 seconden om hoger of lager te kiezen. De langste streak wint.';
rules.closest='Vier schatvragen vormen samen één spel. Per vraag zie je de afwijking en krijg je vraagpunten voor je positie. De host start de volgende vraag. Pas het gezamenlijke eindklassement levert slokken op.';
window.renderIntro = function(c) {
  const short={perfect20:'Stop de timer zo dicht mogelijk bij 20 seconden, zonder de timer te zien.',rebus:'Los binnen vijf minuten de rebus op. De snelste met het juiste antwoord wint.',higherlower:'Raad binnen 25 seconden wie meer volgers heeft. Bouw de langste streak op.',geo:'Bekijk het beeldmateriaal op de tv en raad waar het is opgenomen.',memory:'Onthoud de woorden in twee minuten. Daarna heb je 80 seconden om ze in te voeren.',closest:'Schat het juiste antwoord. Degene die over alle vragen het beste presteert, wint.',minority:'Kies het antwoord waarvan jij denkt dat de minste Aapjes het kiezen.',reaction:'Druk zo snel mogelijk wanneer het scherm groen wordt.'};
  const title=c.kind==='auction'?`Auction ${c.auction_number||c.number} · ${esc(c.content.title||'De opdracht')}`:esc(state.kinds[c.kind]);
  const head=`<header class="intro-head"><span class="eyebrow">SPEL ${c.number}</span><h1>${title}</h1></header>`;
  if(c.phase==='auction_rules') return `${head}<section class="intro-simple auction-intro"><h2>Zo werkt bieden</h2><p>Bied geheim met je virtuele slokken. Bij een open veiling krijgt de laagste bieder de opdracht en betaalt de rest het eigen bod.</p><small>Bij gelijk laagste bod beslist het groene reactieduel.</small></section>`;
  if(c.kind==='auction'&&c.content.mystery)return mysteryStage(c);
  if(c.kind==='auction')return `${head}<section class="intro-simple auction-intro"><p>${esc(c.content.text)}</p><small>Bied geheim met slokken bier. De laagste bieder krijgt de opdracht.</small>${screen==='player'&&playerOf(state.me)?.joker?jokerButton():''}${c.exempt?.includes(state.me)?'<p>🃏 Je bent vrijgesteld voor deze veiling.</p>':''}</section>`;
  return `${head}<section class="intro-simple"><p>${esc(short[c.kind])}</p></section>`;
};

rules.geo = 'Bekijk eerst samen het beeld op de tv. Pas als de host de gokfase start, verschijnt de kaart op je telefoon en begint de timer. Alle geselecteerde locaties vormen samen één spel; de totale afstand telt.';

const previousRoundHead = window.roundHead;
window.roundHead = function(c) {
  const step = c.series_total > 1 ? `<span class="series-step">${c.kind==='geo'?'LOCATIE':'VRAAG'} ${c.step_index+1} VAN ${c.series_total}</span>` : '';
  return previousRoundHead(c).replace(/<\/div>$/, `${step}</div>`);
};

const previousCountdown = window.renderCountdown;
window.renderCountdown = function(c) {
  if(c.kind==='auction'&&c.content.mystery)return mysteryStage(c);
  if(c.kind==='minority') return `${roundHead(c)}<section class="card wine center"><div class="eyebrow">Maak je klaar</div><div class="countdown" data-countdown>${remaining(c)}</div>${minorityPair(c.content)}</section>`;
  if(c.kind==='rebus') return `${roundHead(c)}<section class="card wine center"><div class="eyebrow">De rebus verschijnt na GO</div><div class="countdown" data-countdown>${remaining(c)}</div></section>`;
  if(c.kind !== 'perfect20') return previousCountdown(c);
  return `${roundHead(c)}<section class="card wine center blind-timer-intro"><div class="eyebrow">Iedereen telt samen af</div><div class="countdown" data-countdown>${remaining(c)}</div><p>3... 2... 1... GO! Bij GO begint de verborgen klok.</p></section>`;
};

const previousWaiting = window.waiting;
window.waiting = function(c) {
  if(c.kind==='higherlower'&&c.individual_done) return `<div class="card center"><div class="game-emoji">📸</div><h2 class="section-title">Jouw reeks is klaar</h2><p>Wacht tot iedereen klaar is. Daarna verschijnt het gezamenlijke eindklassement.</p></div>`;
  if(c.kind==='memory') return `<div class="card center"><div class="game-emoji">🧠</div><h2 class="section-title">Antwoorden bevestigd!</h2><p>Wacht op de uitslag.</p>${memoryMeta(c)}</div>`;
  if(c.kind==='reaction') {
    const falseStart=c.submissions?.[state.me]?.false;
    return `<div class="card center reaction-wait ${falseStart?'false-start':'valid-start'}"><h2 class="section-title">${falseStart?'Valse start!':'Reactie vastgelegd!'}</h2><p>${falseStart?'Je drukte vóór het scherm groen werd.':'Het scherm blijft groen terwijl de ronde wordt afgerond.'}</p></div>`;
  }
  if(c.kind !== 'perfect20') {
    const feedback=lastAnswerFeedback?.key===c.id+':'+(c.step_index||0)?lastAnswerFeedback:c.my_feedback?{good:c.my_feedback.correct}:null;
    return (feedback&&['higherlower','rebus'].includes(c.kind)?feedbackBanner(feedback.good,feedback.good?'Goed geraden!':'Fout geraden',feedback.good?'Je antwoord staat vast.':'Je volgende vraag blijft gewoon beschikbaar.'): '')+previousWaiting(c);
  }
  return `<div class="card center blind-wait"><div class="game-emoji">🙈</div><h2 class="section-title">Jouw tijd staat vast</h2><p>De klok blijft geheim tot iedereen klaar is of de ronde afloopt.</p></div>`;
};

function feedbackBanner(good,title,detail='') {
  return `<div class="feedback-card ${good===true?'feedback-good':good===false?'feedback-wrong':'feedback-neutral'}" role="status"><strong>${good===true?'✅ ':good===false?'❌ ':'📌 '}${esc(title)}</strong>${detail?`<span>${esc(detail)}</span>`:''}</div>`;
}
function personalOutcome(c,me) {
  const r=c.results, d=r?.detail?.[me.id];
  if(r?.mystery||r?.exempt?.includes(me.id))return '';
  if(!r||r.skipped) return '';
  if(c.kind==='auction') {
    const paid=r.loser===me.id?0:r.bids[me.id]??0;
    return feedbackBanner(null,r.loser===me.id?'Jij hebt het laagst geboden en moet de opdracht uitvoeren':`−${paid} slokken betaald`,
      `Jouw bod: ${r.bids[me.id]??0} slokken · budget: ${me.budget+paid} → ${me.budget} slokken.`);
  }
  if(!d) return '';
  if(c.phase==='subresults') {
    if(c.kind==='higherlower') return d.guess==null?feedbackBanner(null,'Geen antwoord gegeven','Je doet mee aan de volgende vraag.'):feedbackBanner(d.correct,d.correct?'Goed geraden!':'Fout geraden',d.correct?'Je antwoord telt mee.':'Je doet mee aan de volgende vraag.');
    if(c.kind==='minority') return r.minority==null?feedbackBanner(null,'Geen minderheid','Deze vraag heeft geen winnaar.'):feedbackBanner(Boolean(d.earned),d.earned?'Goed voorspeld!':'Fout voorspeld',d.earned?'Je zat bij de minderheid.':'Je zat bij de meerderheid.');
    if(c.kind==='geo') return feedbackBanner(null,'Jouw afstand: '+distance(d.km),d.timeout?'Geen pin geplaatst binnen de tijd.':'Bekijk je pin en alle afstanden op de kaart.');
    if(c.kind==='closest') return feedbackBanner(null,`Afwijking: ${d.deviation==null?'geen antwoord':Number(d.deviation).toLocaleString('nl-NL')+' '+c.content.unit}`,'Je antwoord telt mee voor de einduitslag.');
  }
  if(c.kind==='rebus') return feedbackBanner(Boolean(d.answer),d.answer?'Goed opgelost!':'Niet opgelost',d.answer?`${d.attempts.length} poging${d.attempts.length===1?'':'en'}.`:'Bekijk je pogingen hieronder.');
  if(c.kind==='memory') return feedbackBanner(null,`${d.count} van ${d.total||19} woorden goed`,'Hieronder zie je per antwoord wat goed en fout was.');
  if(c.kind==='reaction') return feedbackBanner(d.false?false:d.ms!=null,d.false?'Fout: valse start':d.ms==null?'Geen reactie':'Geldige reactie',d.ms==null?'':`${d.ms} milliseconden.`);
  if(c.kind==='closest') return feedbackBanner(d.deviation===0?true:null,d.deviation===0?'Precies goed!':'Jouw schatting',d.deviation==null?'Geen antwoord gegeven.':`Afwijking: ${Number(d.deviation).toLocaleString('nl-NL')}.`);
  if(c.kind==='perfect20') return feedbackBanner(null,d.timeout?'Time-out':'Jouw stoptijd',d.timeout?'Je stopte niet binnen 35 seconden.':`${seconds(d.answer)} · afwijking ${seconds(d.deviation)}.`);
  if(c.kind==='higherlower') return typeof d.correct==='boolean'?feedbackBanner(d.correct,d.correct?'Goed geraden!':'Fout geraden'):feedbackBanner(null,`${d.correct} goed · ${d.wrong} fout`,'Dit is de uitslag van de hele Instagramronde.');
  if(c.kind==='minority') return d.points==null?feedbackBanner(null,'Dilemma afgerond'):feedbackBanner(null,`${d.points} punt${d.points===1?'':'en'}`,'Dit is de uitslag van alle dilemma’s.');
  if(c.kind==='geo') return feedbackBanner(null,'Totale afstand: '+distance(d.total_km??d.km),'Dit is de uitslag van alle locaties.');
  return '';
}

function accountName(account) { return account.name || account.username || 'Onbekend account'; }
function accountCard(account, visible) {
  return `<div class="versus-card instagram-card"><div class="eyebrow">${visible?'Bekend aantal':'Dit aantal raad je'}</div>${avatar({name:accountName(account),photo:account.photo||''})}<h3>${esc(accountName(account))}</h3><span class="muted">@${esc(account.username||'onbekend')}</span><div class="versus-number">${visible?Number(account.followers).toLocaleString('nl-NL'):'???'}</div><small>volgers</small></div>`;
}
window.renderVersus = function(content, reveal) {
  return `<div class="versus">${accountCard(content.first,true)}<div class="versus-mid">VS</div>${accountCard(content.second,reveal)}</div>`;
};
function geoMedia(content, mode='play') {
  const local=screen==='control' && content.local_file ? findLocalGeo(content.local_file)?.entry : null;
  if(screen==='control' && content.local_file) {
    if(!local) return '<div class="note">Lokaal bestand ontbreekt. Selecteer dezelfde mediamap opnieuw.</div>';
    if(geoFileType(content.local_file)==='video') return `<video class="game-photo game-video geo-preview-video" data-geo-video data-local-geo="${esc(content.local_file)}" src="${esc(local.url)}" preload="metadata" playsinline controls aria-label="Lokale locatievideo"></video>`;
    return `<img class="game-photo" data-local-geo="${esc(content.local_file)}" src="${esc(local.url)}" alt="Lokale locatiefoto">`;
  }
  const videoName=(content.video||'').match(/^\/bronmateriaal\/locaties\/([^/?]+)\.(?:mp4|m4v)(?:\?.*)?$/i);
  const audioUrl=content.audio||(videoName?`/bronmateriaal/locaties/audio/${videoName[1]}.m4a`:null);
  if(content.video) return mode==='preview'
    ? `<video class="game-photo game-video geo-preview-video" data-geo-video src="${esc(content.video)}" ${content.image?`poster="${esc(content.image)}"`:''} preload="metadata" muted playsinline aria-label="Locatievideo voor iedereen op de tv"></video>${audioUrl?`<audio data-geo-audio src="${esc(audioUrl)}" preload="metadata"></audio>`:''}`
    : `<video class="game-photo game-video" src="${esc(content.video)}" muted playsinline aria-label="Locatievideo"></video>`;
  if(content.image) return `<img class="game-photo" src="${esc(content.image)}" alt="Mysterieus locatiebeeld">`;
  return `<div class="photo-placeholder">📍🌍</div>`;
}
function renderGeoPreview(c, tv) {
  if(!tv) return `${roundHead(c)}<section class="card wine center geo-phone-preview"><div class="game-emoji">📺</div><h2 class="section-title">Kijk naar het tv-scherm</h2><p>Bekijk de locatie eerst samen. De kaart opent pas wanneer de host de gokfase start.</p><p class="muted">De timer loopt nog niet.</p></section>`;
  const localVideo=screen==='control' && geoFileType(c.content.local_file)==='video' && Boolean(findLocalGeo(c.content.local_file));
  return `${roundHead(c)}<section class="card wine center geo-tv-preview"><div class="eyebrow">Eerst samen kijken · locatie ${c.step_index+1} van ${c.series_total}</div><h2 class="section-title">Waar zijn de Aapjes?</h2>${geoMedia(c.content,'preview')}${c.content.video||localVideo?'<div class="geo-media-controls"><button class="btn geo-sound-button" data-action="play-geo-video">▶ Speel met geluid</button><button class="btn secondary" data-action="pause-geo-video">⏸ Pauze</button><button class="btn secondary" data-action="restart-geo-video">↻ Opnieuw</button><label class="geo-volume">🔊 Volume <input id="geo-volume" type="range" min="0" max="100" value="100" aria-label="Videogeluid"></label><span id="geo-playback-status" role="status">Geluid staat klaar</span></div>':''}<p class="muted">Bekijk samen de video. Daarna start de host de gokfase op de telefoons; de timer loopt nu nog niet.</p></section>`;
}
function liveMeta(c, showCount=true) {
  return `<div class="meta-row"><span class="timer" data-timer>${remaining(c)}s</span>${showCount?`<span class="pill" data-live-count>${c.submitted_count}/${c.total_count} klaar</span>`:''}</div>`;
}
function memoryTiming(c, at=Date.now()/1000+serverOffset) {
  const viewing=at<c.started_at+(c.memory_view||20);
  return {viewing, seconds:Math.max(0,Math.ceil((viewing?c.started_at+(c.memory_view||20):c.ends_at)-at))};
}
function memoryMeta(c) {
  const phase=memoryTiming(c);
  return `<div class="meta-row memory-meta"><span class="pill" data-memory-label>${phase.viewing?'Woorden verdwijnen over':'Tijd om in te vullen'}</span><span class="timer" data-memory-timer>${phase.seconds}s</span><span class="pill" data-live-count>${c.submitted_count}/${c.total_count} klaar</span></div>`;
}

const previousRenderActive = window.renderActive;
window.renderActive = function(c, me) {
  if(c.phase==='tie_duel') return previousRenderActive(c, me);
  if(c.kind==='higherlower'&&c.my_feedback?.reveal) return `${roundHead(c)}<section class="card wine center">${feedbackBanner(c.my_feedback.correct,c.my_feedback.correct?'Goed geraden!':'Fout geraden',`Huidige streak: ${c.my_feedback.streak} · hoogste streak: ${c.my_feedback.best_streak}`)}${renderVersus(c.content,true)}<p>Volgende account verschijnt vanzelf...</p></section>`;
  if(c.exempt?.includes(me.id))return `${roundHead(c)}<p class="center">🃏 Je Joker geeft je vrijstelling.</p>`;
  const answered=Object.prototype.hasOwnProperty.call(c.submissions,me.id);
  if(c.kind==='auction'){
    const joker=me.joker&&!c.content.mystery?jokerButton():'';
    return answered?`${roundHead(c)}${waiting(c)}${joker}`:previousRenderActive(c,me)+joker;
  }
  if(c.kind==='reaction'){
    return `${roundHead(c)}<section class="reaction-stage center">${answered?'<div class="reaction-registered">REACTIE ONTVANGEN</div>':'<button class="big-tap" data-action="react">WACHT OP GROEN</button>'}<p>${answered?'Je reactie is geregistreerd.':'Tik zodra het scherm groen wordt.'}</p></section>`;
  }
  if(answered) return `${roundHead(c)}${waiting(c)}`;
  if(c.kind==='perfect20') return `${roundHead(c)}<section class="card center blind-timer"><div class="eyebrow">Vertrouw op je gevoel</div><div class="blind-orbit" aria-hidden="true">⏱️</div><div class="eyebrow" data-go-message>${Date.now()/1000+serverOffset<c.started_at?'Klaar voor GO...':'GO!'}</div><button class="stop-button" data-action="stop20" ${Date.now()/1000+serverOffset<c.started_at?'disabled':''}>STOP</button><p class="muted">De tijd wordt pas na afloop onthuld.</p></section>`;
  if(c.kind==='memory') {
    if(memoryRound!==c.id){
      memoryRound=c.id;
      memoryWords=c.my_draft?.value||[];
    }
    const {viewing}=memoryTiming(c);
    return `${roundHead(c)}${memoryMeta(c)}<section class="card"><div id="memory-items" class="memory-grid ${viewing?'':'hidden'}">${viewing?memoryCards(c.content):''}</div><div id="memory-answer" class="${viewing?'hidden':''}"><p id="memory-added" aria-live="polite">${esc(memoryWords.join(' · '))}</p><textarea id="memory-text" placeholder="Vul hier je antwoorden in..." aria-label="Jouw herinnerde woorden">${esc(answer)}</textarea><button class="btn full" data-action="add-memory">Toevoegen</button></div></section>`;
  }
  if(c.kind==='minority') return `${roundHead(c)}${liveMeta(c)}<section class="card wine center"><p class="prompt small-prompt">${esc(c.content.question)}</p>${minorityPair(c.content,true)}<p class="muted">Tik op jouw keuze. Niemand ziet je antwoord vóór de onthulling.</p></section>`;
  if(c.kind==='higherlower') {const first=esc(accountName(c.content.first)),second=esc(accountName(c.content.second));return `${roundHead(c)}${liveMeta(c)}<section class="card wine"><p class="center prompt small-prompt">Heeft <strong>${second}</strong> meer of minder volgers dan <strong>${first}</strong>?</p>${renderVersus(c.content,false)}<div class="choice-grid"><button class="choice" data-choice="higher">📈 ${second} heeft MEER dan ${first}</button><button class="choice" data-choice="lower">📉 ${second} heeft MINDER dan ${first}</button></div><p class="center muted">Ook na een fout antwoord speel je de volgende vraag mee.</p></section>`;}
  if(c.kind==='geo') return `${roundHead(c)}${liveMeta(c)}<section class="card"><p class="center prompt small-prompt">Waar was dit?</p><div id="geo-map" class="geo-map" data-map="play"></div><p id="pin-label" class="muted center">${pin?'Pin opgeslagen zodra je verbinding hebt.':'Tik op de kaart om je pin te plaatsen.'}</p><button class="btn full" data-action="submit-geo">Bevestig locatie</button></section>`;
  const base=previousRenderActive(c,me);
  if(c.kind==='rebus'&&lastAnswerFeedback?.key===c.id+':'+(c.step_index||0)&&lastAnswerFeedback.good===false) return feedbackBanner(false,'Fout antwoord','Probeer het opnieuw.')+base;
  return base;
};

const previousTVActive = window.renderTVActive;
window.renderTVActive = function(c) {
  if(c.kind==='minority') return `${roundHead(c)}${liveMeta(c)}<section class="card wine center"><p class="prompt small-prompt">${esc(c.content.question)}</p>${minorityPair(c.content)}<p class="muted">Kies op je telefoon welke optie de kleinste groep krijgt.</p></section>`;
  if(c.kind==='higherlower')return `${roundHead(c)}<section class="card wine center instagram-stage">${liveMeta(c)}${renderVersus(c.content,false)}</section>`;
  if(c.phase==='active'&&c.content.mystery)return mysteryStage(c);
  if(c.kind==='perfect20'&&c.phase==='active') return `${roundHead(c)}<section class="card wine center blind-tv"><div class="blind-orbit" aria-hidden="true">⏱️</div><p class="prompt small-prompt">Iedereen volgt zijn eigen verborgen klok.</p><p class="muted">De tijden blijven geheim tot de onthulling.</p></section>`;
  if(c.kind==='reaction') return `${roundHead(c)}<section class="card wine center"><div class="big-tap reaction-tv">WACHT OP GROEN</div><p class="muted">Wacht op groen en tik dan zo snel mogelijk op je telefoon.</p></section>`;
  if(c.kind==='memory') return `${roundHead(c)}${memoryMeta(c)}<section class="card wine"><div id="memory-items" class="memory-grid">${memoryCards(c.content)}</div><div id="memory-answer" class="hidden center"><h2 class="section-title">Woorden verdwenen!</h2><p>Vul nu zoveel mogelijk woorden in op je telefoon.</p></div></section>`;
  if(c.kind==='geo'&&c.phase==='active') return `${roundHead(c)}${liveMeta(c)}<section class="card wine center"><div class="game-emoji">📍</div><p class="prompt small-prompt">De gokfase is begonnen</p><p class="muted">Plaats je pin op je eigen telefoon.</p></section>`;
  return previousTVActive(c);
};

function seconds(value) { return value==null?'Time-out':Number(value).toFixed(3).replace('.',',')+' sec'; }
function distance(value) { return value==null?'—':value<1?(value*1000).toFixed(0)+' m':Number(value).toFixed(2).replace('.',',')+' km'; }
function sortedByRanks(ranks) { return [...state.players].sort((a,b)=>(ranks[a.id]?.rank||999)-(ranks[b.id]?.rank||999)); }
function playerLine(p, main, sub='', rank='', extra='') {
  return `<div class="series-player-line ${extra}"><span class="rank">${rank||'•'}</span>${avatar(p,'small')}<b>${esc(p.name)}</b><span>${main}</span><small>${sub}</small></div>`;
}
function correctBadge(answer) {
  if(answer.duplicate) return `<span class="answer-badge duplicate">${esc(answer.value)} · dubbel</span>`;
  return `<span class="answer-badge ${answer.correct?'correct':'wrong'}">${esc(answer.value)} · ${answer.correct?'goed ✓':'fout ✗'}</span>`;
}

function renderSeriesSubresults(c) {
  const r=c.results, step=c.step_index+1, last=step===c.series_total;
  let body='';
  if(c.kind==='higherlower') {
    const standings=Object.entries(r.standings).sort((a,b)=>b[1].correct-a[1].correct||b[1].best_streak-a[1].best_streak);
    const groups=[['✅ GOED',state.players.filter(p=>r.detail[p.id]?.guess!=null&&r.detail[p.id].correct),'hl-good'],['❌ FOUT',state.players.filter(p=>r.detail[p.id]?.guess!=null&&!r.detail[p.id].correct),'hl-wrong'],['⏳ GEEN ANTWOORD',state.players.filter(p=>r.detail[p.id]?.guess==null),'hl-missing']].filter(([,people])=>people.length);
    const verdict=`<div class="hl-verdict-grid">${groups.map(([label,people,cls])=>`<div class="card ${cls}"><h2>${label}</h2><div class="hl-verdict-people">${people.map(p=>`<span>${avatar(p,'small')}<b>${esc(p.name)}</b></span>`).join('')}</div></div>`).join('')}</div>`;
    body=`${verdict}<div class="card wine center"><div class="eyebrow">Het antwoord</div>${renderVersus(c.content,true)}<p class="gold">Verschil: ${Number(c.content.difficulty_gap).toLocaleString('nl-NL')} volgers</p></div><h2 class="section-title center">Tussenstand na vraag ${step}</h2><div class="result-list">${standings.map(([id,t],i)=>playerLine(playerOf(id),`✅ ${t.correct} goed`,`❌ ${t.wrong} fout · 🔥 ${t.best_streak} hoogste streak · deze vraag: ${r.detail[id].guess?esc(r.detail[id].guess):'geen antwoord'} · ${r.detail[id].guess==null?'GEEN ANTWOORD':r.detail[id].correct?'GOED ✓':'FOUT ✗'}`,`#${i+1}`)).join('')}</div>`;
  } else if(c.kind==='minority') {
    body=`<p class="prompt small-prompt">${esc(c.content.question)}</p>${minorityPair(c.content)}<div class="grid">${[0,1].map(index=>`<div class="card span-6 center ${r.minority===index?'minority-winner':''}"><div class="big-number">${r.counts[index]}</div><h3>${esc(c.content.options[index])}</h3><div class="lobby-people">${r.groups[index].map(id=>`<div class="player-bubble">${avatar(playerOf(id),'small')}<b>${esc(nameOf(id))}</b></div>`).join('')}</div></div>`).join('')}</div><p class="center gold">${r.minority==null?'Geen minderheid: deze vraag heeft geen winnaar.':'De minderheid wint deze vraag.'}</p><div class="result-list">${Object.entries(r.standings).sort((a,b)=>b[1]-a[1]).map(([id,total],i)=>playerLine(playerOf(id),`${total} keer minderheid`,`${r.minority==null?'Geen winnaar':r.detail[id].earned?'GOED ✓':'FOUT ✗'}`,`#${i+1}`)).join('')}</div>`;
  } else if(c.kind==='closest') {
    const ordered=[...state.players].sort((a,b)=>(r.detail[a.id].deviation??Infinity)-(r.detail[b.id].deviation??Infinity));
    body=`<section class="card wine center"><div class="eyebrow">Het juiste antwoord</div><h2 class="section-title">${esc(c.content.question)}</h2><div class="big-number">${Number(c.content.answer).toLocaleString('nl-NL')} ${esc(c.content.unit)}</div></section><div class="result-list">${ordered.map(p=>{const d=r.detail[p.id];return playerLine(p,d.answer==null?'Geen antwoord':`${Number(d.answer).toLocaleString('nl-NL')} ${esc(c.content.unit)}`,`Afwijking: ${d.deviation==null?'—':Number(d.deviation).toLocaleString('nl-NL')+' '+esc(c.content.unit)}`,`#${d.rank}`);}).join('')}</div><section class="card"><h2 class="section-title">Tussenstand na vraag ${step}</h2><div class="result-list">${Object.entries(r.standings).sort((a,b)=>b[1]-a[1]).map(([id],i)=>playerLine(playerOf(id),'','',`#${i+1}`)).join('')}</div></section>`;
  } else {
    const ordered=[...state.players].sort((a,b)=>r.detail[a.id].km-r.detail[b.id].km);
    body=`<div class="card wine center"><div class="eyebrow">De werkelijke locatie</div><h2 class="section-title">${esc(c.content.location)}</h2><div id="geo-map" class="geo-map" data-map="results"></div><p class="muted">Geen pin binnen de tijd = ${distance(20040)} strafafstand.</p></div><div class="geo-round-highlights"><div class="card geo-round-best"><div class="eyebrow">🏆 Dichtstbij deze locatie</div>${avatar(ordered[0],'small')}<h3>${esc(ordered[0].name)}</h3><b>${distance(r.detail[ordered[0].id].km)}</b></div><div class="card geo-round-worst"><div class="eyebrow">🍌 Verst weg deze locatie</div>${avatar(ordered[ordered.length-1],'small')}<h3>${esc(ordered[ordered.length-1].name)}</h3><b>${distance(r.detail[ordered[ordered.length-1].id].km)}</b></div></div><h2 class="section-title center">Alle afstanden · locatie ${step}</h2><div class="result-list">${ordered.map((p,i)=>playerLine(p,`📍 ${distance(r.detail[p.id].km)}`,r.detail[p.id].timeout?'Geen pin geplaatst':'Pin zichtbaar op de kaart',`#${i+1}`)).join('')}</div>${r.standings?`<div class="card center"><h2 class="section-title">Tussenstand totale afstand</h2><div class="result-list">${Object.entries(r.standings).sort((a,b)=>a[1]-b[1]).map(([id,total],i)=>playerLine(playerOf(id),distance(total),'cumulatief',`#${i+1}`)).join('')}</div></div>`:`<div class="card wine center"><h2 class="section-title">De finale nadert</h2><p>Alle pins en afstanden zijn onthuld. De host onthult nu pas het eindklassement.</p></div>`}`;
  }
  return `${roundHead(c)}<div class="eyebrow center">Onthulling ${step} van ${c.series_total}</div>${body}<p class="center muted">${last?'De host onthult het eindklassement.':'De host start de volgende vraag wanneer iedereen klaar is.'}</p>`;
}

function renderSeriesFinal(c) {
  const r=c.results, ranked=sortedByRanks(r.ranks);
  if(c.kind==='higherlower') return `${roundHead(c)}<section class="hero"><div class="eyebrow">Eén eindklassement · ${c.series_total} vragen</div><h2 class="game-title">📸 ${esc(ranked[0]?.name||'')}</h2><p>Meeste goede antwoorden: ${r.detail[ranked[0]?.id]?.correct||0}</p></section><div class="result-list">${ranked.map(p=>{const t=r.detail[p.id];return `<div class="card streak-result">${playerLine(p,`✅ ${t.correct} goed`,`❌ ${t.wrong} fout · 🔥 ${t.best_streak} hoogste streak · +${r.sips?.[p.id]??0} slokken`,`#${r.ranks[p.id].rank}`)}<div class="answer-badges">${t.answers.map((a,i)=>`<span class="answer-badge ${a.correct?'correct':'wrong'}">${i+1}. ${a.guess?esc(a.guess):'geen antwoord'} · ${a.correct?'goed ✓':'fout ✗'}</span>`).join('')}</div></div>`;}).join('')}</div>`;
  if(c.kind==='minority') return `${roundHead(c)}<section class="hero"><div class="eyebrow">Eén eindklassement · zes keuzes</div><h2 class="game-title">🎭 De minderheid wint</h2></section><div class="result-list">${ranked.map(p=>{const t=r.detail[p.id];return `<div class="card streak-result">${playerLine(p,`Eindpositie #${r.ranks[p.id].rank}`,`+${r.sips?.[p.id]??0} slokken`,`#${r.ranks[p.id].rank}`)}<div class="answer-badges">${t.answers.map((a,i)=>`<span class="answer-badge ${a.earned?'correct':'wrong'}">${i+1}. ${a.answer==null?'geen keuze':esc(r.rounds[i].content.options[a.answer])} · +${a.earned}</span>`).join('')}</div></div>`;}).join('')}</div>`;
  if(c.kind==='closest') return `${roundHead(c)}<section class="hero"><div class="eyebrow">Eén eindklassement · ${c.series_total} schatvragen</div><h2 class="game-title">🎯 ${esc(ranked[0]?.name||'')}</h2><p>De gezamenlijke uitslag bepaalt de verdiende slokken.</p></section><div class="result-list">${ranked.map(p=>{const t=r.detail[p.id];return `<div class="card streak-result">${playerLine(p,`Eindpositie #${r.ranks[p.id].rank}`,`+${r.sips?.[p.id]??0} slokken`,`#${r.ranks[p.id].rank}`)}<div class="answer-badges">${t.answers.map((a,i)=>`<span class="answer-badge">${i+1}. ${a.answer==null?'geen antwoord':Number(a.answer).toLocaleString('nl-NL')} · afwijking ${a.deviation==null?'—':Number(a.deviation).toLocaleString('nl-NL')} · +${a.earned}</span>`).join('')}</div></div>`;}).join('')}</div>`;
  const headers=r.rounds.map((_,i)=>`<th>Locatie ${i+1}</th>`).join('');
  const rows=ranked.map(p=>{const t=r.detail[p.id];return `<tr><td><span class="rank">#${r.ranks[p.id].rank}</span> ${avatar(p,'small')} <b>${esc(p.name)}</b></td>${t.distances.map(v=>`<td>${distance(v)}</td>`).join('')}<td class="gold"><b>${distance(t.total_km)}</b></td><td>+${r.sips?.[p.id]??0} slokken</td></tr>`;}).join('');
  return `${roundHead(c)}<section class="hero"><div class="eyebrow">Na ${c.series_total} locaties</div><h2 class="game-title">🌍 De wereldreiziger</h2><p>${esc(ranked[0]?.name||'')} zat cumulatief het dichtstbij.</p></section><div class="card"><div class="table-scroll"><table class="score-table"><thead><tr><th>Speler</th>${headers}<th>Totale afstand</th><th>Slokken</th></tr></thead><tbody>${rows}</tbody></table></div></div>`;
}

const previousRenderResults = window.renderResults;
window.renderResults = function(c,tv) {
  if(c.phase==='subresults') return renderSeriesSubresults(c);
  if(c.kind==='higherlower'||c.kind==='minority'||c.kind==='geo'||c.kind==='closest') {
    if(c.results?.rounds) return renderSeriesFinal(c);
    return previousRenderResults(c,tv); // historical results from the earlier format
  }
  let base=previousRenderResults(c,tv);
  if(!c.results||c.results.skipped) return base;
  if(c.kind==='perfect20') {
    const ids=[...state.players].sort((a,b)=>(c.results.ranks[a.id]?.rank||999)-(c.results.ranks[b.id]?.rank||999));
    base+=`<div class="card"><h2 class="section-title">Alle stoptijden</h2><div class="table-scroll"><table class="score-table"><thead><tr><th>Positie</th><th>Speler</th><th>Stoptijd</th><th>Afwijking</th></tr></thead><tbody>${ids.map(p=>{const d=c.results.detail[p.id];return `<tr><td>#${c.results.ranks[p.id].rank}</td><td>${avatar(p,'small')} ${esc(p.name)}</td><td>${seconds(d.answer)}</td><td>${d.deviation==null?'Time-out':seconds(d.deviation)}</td></tr>`;}).join('')}</tbody></table></div></div>`;
  }
  if(c.kind==='rebus') {
    base+=`<h2 class="section-title center">Alle pogingen</h2><div class="grid">${sortedByRanks(c.results.ranks).map(p=>{const d=c.results.detail[p.id];return `<div class="card span-6"><div class="result-person">${avatar(p)}<div><h3>#${c.results.ranks[p.id].rank} ${esc(p.name)}</h3><p>${d.attempts.length} poging${d.attempts.length===1?'':'en'} · ${d.seconds==null?'niet opgelost':seconds(d.seconds)+' tot goed antwoord'}</p></div></div><div class="answer-badges">${d.attempts.length?d.attempts.map(a=>correctBadge(a)).join(''):'Geen antwoorden ingevuld'}</div></div>`;}).join('')}</div>`;
    if(c.content.caption_image) base+=`<section class="card wine rebus-caption-reveal"><div class="eyebrow">De originele Instagram-caption</div><h2 class="section-title">Zo stond het er écht 🐒</h2><p class="prompt small-prompt">${esc(c.content.answers[0])}</p><img src="${esc(c.content.caption_image)}" alt="Originele Instagram-caption met het volledige rebusantwoord"></section>`;
  }
  if(c.kind==='memory') {
    base+=`<h2 class="section-title center">Wat iedereen heeft ingevuld</h2><div class="grid">${sortedByRanks(c.results.ranks).map(p=>{const d=c.results.detail[p.id];return `<div class="card span-6"><div class="result-person">${avatar(p)}<div><h3>#${c.results.ranks[p.id].rank} ${esc(p.name)}</h3><p>${d.count} / ${d.total||19} goed · ${d.answers.length} ingevuld</p></div></div><div class="answer-badges">${d.responses.length?d.responses.map(a=>correctBadge(a)).join(''):'Geen antwoorden ingevuld'}</div><p class="memory-forgotten"><b>Vergeten woorden:</b> ${(d.forgotten||[]).length?d.forgotten.map(esc).join(' · '):'Geen!'}</p></div>`;}).join('')}</div>`;
  }
  return base;
};

function awardStats(player) {
  return `<span>🍺 ${player.score} slokken verdiend</span><span>🎮 ${player.stats.wins} minigames gewonnen</span><span>🧾 ${player.stats.bid_total||0} ingezet · 💸 ${player.stats.spent} betaald</span><span>🍺 ${player.budget} over</span><span>🎯 ${player.stats.auction_wins||0} Auctions gewonnen</span><span>🔨 ${player.stats.auctions} opdrachten gekregen</span>`;
}
function awardPlayerCard(player, rank, title='') {
  return `<div class="card wine award-reveal-card"><span class="round-banner">${title||'Plaats '+rank}</span>${avatar(player,'large')}<h2>${esc(player.name)}</h2><div class="award-stats">${awardStats(player)}</div></div>`;
}
window.renderAwards = function() {
  const steps=state.award_steps||[], stage=state.awards_stage, step=steps[stage];
  if(!step) return `<section class="hero"><h1>De finale</h1></section>`;
  const head=`<section class="hero award-hero"><div class="spotlight left"></div><div class="spotlight right"></div><div class="eyebrow">DE GROTE KERSTFINALE · ONTHULLING ${stage+1} VAN ${steps.length}</div><h1>DE <em>AAPJES</em></h1>${screen==='tv'?'<button class="btn secondary small" data-action="enable-sound">🔊 Geluid activeren</button>':''}</section>`;
  if(step.type==='podium') {
    const revealed=new Map(steps.slice(0,stage+1).filter(s=>s.type==='podium').map(s=>[s.rank,playerOf(s.player)]));
    const blocks=[2,1,3].map(rank=>`<div class="podium-column ${rank===step.rank?'current':''}">${revealed.has(rank)?`${avatar(revealed.get(rank))}<h3>${esc(revealed.get(rank).name)}</h3><p>${revealed.get(rank).score} slokken verdiend</p>`:`<div class="avatar podium-secret">?</div><h3>Geheim</h3><p>•••</p>`}<div class="podium-step">${rank}</div></div>`).join('');
    return `${head}<div class="center"><span class="round-banner">${step.rank===1?'👑 DE OPPERAAP VAN 2026 🏆🐒':'Plaats '+step.rank+' onthuld'}</span></div><div class="podium award-podium">${blocks}</div>${step.rank===1?`<div class="winner-spot crown-winner">👑 🏆 🍌<h2>${esc(playerOf(step.player).name)}</h2><div class="award-stats">${awardStats(playerOf(step.player))}</div></div>`:''}`;
  }
  if(step.type==='placement') return `${head}<div class="center"><div class="eyebrow">De volgende plaats is voor…</div></div>${awardPlayerCard(playerOf(step.player),step.rank,`#${step.rank} van ${state.players.length}`)}`;
  if(step.type==='last_two') {
    const pair=step.players.map(playerOf).sort((a,b)=>a.name.localeCompare(b.name));
    return `${head}<div class="card wine last-two"><div class="eyebrow">Nog twee namen. Eén laatste plaats.</div><h2 class="game-title">Wie wordt de Onderaap?</h2><div class="last-two-players">${pair.map(p=>`<div class="suspense-player">${avatar(p,'large')}<h3>${esc(p.name)}</h3></div>`).join('')}</div><p>De host bepaalt wanneer de uitslag valt…</p><div class="drum-dots">● ● ● ● ●</div></div>`;
  }
  if(step.type==='underaap') return `${head}<div class="banana-rain" aria-hidden="true">🍌 🍌 🍌 🍌 🍌 🍌</div>${awardPlayerCard(playerOf(step.player),step.rank,'DE ONDERAAP VAN 2026 🍌🐒')}<p class="center muted">Een legendarische laatste plaats.</p>`;
  if(step.type==='full') {
    const ranked=[...state.players].sort((a,b)=>b.score-a.score||a.name.localeCompare(b.name));
    return `${head}<div class="card"><h2 class="section-title">Het volledige eindklassement</h2><div class="result-list">${ranked.map((p,i)=>playerLine(p,`🍺 ${p.score} slokken verdiend`,`🧾 ${p.stats.bid_total||0} ingezet · 💸 ${p.stats.spent} betaald · 🍺 ${p.budget} over · 🎯 ${p.stats.auction_wins||0} Auctions gewonnen · 🔨 ${p.stats.auctions} opdrachten`,`#${i+1}`)).join('')}</div></div>`;
  }
  const award=state.awards?.[step.index], player=playerOf(award?.player);
  if(!award||!player) return head;
  return `${head}<div class="card wine award-card"><div class="award-icon">${award.emoji}</div><div class="eyebrow">Speciale award ${step.index+1} van ${state.awards.length}</div><h2>${esc(award.title)}</h2>${avatar(player,'large')}<p class="prompt small-prompt">${esc(player.name)}</p><span class="pill">${award.value==null?'—':Number(award.value).toLocaleString('nl-NL',{maximumFractionDigits:2})} ${esc(award.unit)}</span></div>`;
};

function renderControl() {
  if(!state?.host) return renderHost();
  if(confirmChristmas) return renderChristmasConfirmation();
  const c=state.current, awards=state.awards_stage>=0;
  let action='', guide='';
  if(awards) action=`<button class="btn full" data-host="awards" ${state.awards_stage>=state.award_steps.length-1?'disabled':''}>Volgende onthulling →</button>`;
  else if(!c) action='<button class="btn full" data-host="next">VOLGENDE SPEL →</button>';
  else if(c.phase==='results') action=`<button class="btn full" data-host="next">${state.cursor>=state.schedule_count?'START AWARD SHOW':'VOLGENDE SPEL'} →</button>`;
  else if(c.phase==='reveal_pending') action='<button class="btn full" data-host="advance">TOON RESULTATEN →</button>';
  else if(c.phase==='subresults'&&c.kind==='higherlower') action='<p class="control-guide">De reeks gaat automatisch verder.</p>';
  else if(c.phase==='subresults') action=`<button class="btn full" data-host="${c.step_index+1===c.series_total?'advance':'next'}">${c.step_index+1===c.series_total?'TOON EINDKLASSEMENT':c.kind==='geo'?'VOLGENDE RONDE':'VOLGENDE VRAAG'} →</button>`;
  else if(c.phase==='tie_reveal') {action='<button class="btn full" data-host="advance">Toon uitleg beslissingsduel →</button>';guide=c.content.mystery?'De hoogste bieders spelen het duel.':'De laagste bieders spelen het duel.';}
  else if(c.phase==='tie_prepare') {action=`<button class="btn full" data-host="start_duel" ${Date.now()/1000+serverOffset<c.prepare_until?'disabled':''}>Start beslissingsduel →</button>`;guide='Alle biedingen zijn zichtbaar. Spelers krijgen minimaal acht seconden voorbereiding.';}
  else if(c.phase==='paused') action='<button class="btn full" data-host="resume">Hervat spel →</button>';
  else if(c.kind==='geo'&&c.phase==='preview') {action='<button class="btn full" data-host="advance">Start gokfase op telefoons →</button>';guide=c.content.video?'Speel eerst de video met geluid af. De timer begint pas na jouw klik.':'Bekijk eerst de foto samen. De timer begint pas na jouw klik.';}
  else if(c.phase==='auction_rules') action='<button class="btn full" data-host="advance">TOON OPDRACHT →</button>';
  else if(c.phase==='intro'&&c.kind==='auction') action='<button class="btn full" data-host="advance">START BIEDINGEN →</button>';
  else if(c.phase==='intro') action='<button class="btn full" data-host="advance">START SPEL →</button>';
  else if(c.phase==='countdown') action='<button class="btn full" disabled>De ronde begint vanzelf…</button>';
  else if(c.phase==='active') action=`<button class="btn full" data-host="finish_round">${c.kind==='auction'?'SLUIT BIEDINGEN':'TOON RESULTATEN'} →</button>`;
  else {action='<button class="btn full" disabled>Wacht op de uitslag…</button>';}
  const canFinish=c&&(['active','reveal_pending','tie_duel'].includes(c.phase)||(c.phase==='paused'&&['active','tie_duel'].includes(c.previous_phase)));
  const finishButton=c?`<button class="btn secondary small" data-host="finish_round" ${canFinish?'':'disabled title="Start eerst de speelronde"'}>${c.phase==='results'?'Ronde afgerond':'Ronde afronden'}</button>`:'';
  const auctionChoice=c?.kind==='auction'&&c.phase==='results'&&c.results?.loser&&!c.content.singalong?`<div class="card auction-choice"><div class="eyebrow">Opdracht</div><p>${esc(nameOf(c.results.loser))} heeft het laagst geboden en moet de opdracht uitvoeren.</p><div class="button-row"><button class="btn secondary small" data-action="auction-choice" data-auction-choice="accept">Opdracht gedaan</button></div></div>`:'';
  const extra=(awards?'<button class="btn secondary small" data-host="awards_reset">Sluit Award Show</button>':`${c?.phase==='results'?'<button class="btn secondary small" data-host="replay">Speel opnieuw</button>':''}${c&&['active','countdown','tie_duel'].includes(c.phase)?'<button class="btn secondary small" data-host="pause">Pauzeer</button>':''}${finishButton}${c&&c.phase!=='results'?'<button class="btn secondary small" data-host="skip">Sla spel over</button>':''}`)+'<button class="btn secondary small" data-action="test-sound">🔊 Test tv-geluid</button>';
  const playerToken=localStorage.getItem('aapjes-player-token');
  const playerPanel=playerToken?`<details id="control-player-panel" class="control-player"><summary>📱 Speel zelf mee op deze laptop</summary><p class="muted">Hier kun je als je aangemelde speler antwoorden. Klap dit dicht wanneer de tv gespiegeld wordt, zodat je keuze geheim blijft.</p><iframe id="control-player-frame" title="Jouw spelerpagina" src="/?screen=player&amp;room=${encodeURIComponent(state.room)}"></iframe></details>`:`<p class="muted">Wil je zelf meespelen? Open de spelerpagina op je telefoon en meld je aan met je eigen naam.</p>`;
  if(c?.phase==='results'&&!awards&&c.wheel?.open)action=wheelControls(c);
  else if(c?.phase==='results'&&!awards&&c.wheel?.mystery&&!c.wheel.done)action='<button class="btn full" data-action="wheel_open">OPEN MYSTERY WHEEL</button>';
  else if(c?.phase==='results'&&!awards&&c.wheel&&!c.wheel.done)action+=`<button class="btn full secondary" data-action="wheel_open">OPEN ${wheelIsFortune(c)?'WHEEL OF FORTUNE':'WHEEL OF DOOM'}</button>`;
  if(c?.phase==='results'&&c.kind==='rebus'&&!c.results?.skipped&&!c.rebus_ranking&&!c.wheel?.open&&!awards)
    action='<button class="btn full" data-action="rebus_ranking">VOLGENDE · EINDKLASSEMENT →</button>';
  if(c?.phase==='results'&&c.content.singalong&&!c.results?.skipped&&!awards&&!c.wheel?.open)
    action=singalongControls(c)+(c.results?.singalong?action:'');
  return `<div class="control-layout" data-room="${esc(state.room)}"><section id="control-stage" data-stage-key="${esc(c?.kind==='geo'&&c.phase==='preview'?c.id+':'+c.step_index+':'+(c.content.local_file||'')+':'+localGeoVersion:'')}" class="control-stage" aria-label="Live tv-presentatie">${renderTV()}</section><aside class="control-dock card"><div class="eyebrow">Live regie · kamer ${esc(state.room)}</div><h2 id="control-title" class="section-title">${awards?'De grote finale':c?`Spel ${c.number} · ${esc(state.kinds[c.kind])}`:'De kerstshow'}</h2><p id="control-status" class="muted">${c?.series_total>1?`${c.kind==='geo'?'Locatie':'Vraag'} ${c.step_index+1} van ${c.series_total} · `:''}${awards?'Prijsuitreiking':c?esc(phaseName(c.phase)):'Lobby'} · alle schermen verbonden</p><div id="control-actions" class="control-actions">${action}${auctionChoice}<p class="muted control-guide">${guide}</p></div>${backgroundControls()}${renderLocalGeoPanel()}<details id="control-extra" class="control-extra"><summary>Extra regie en instellingen</summary><div class="control-extra-buttons">${extra}</div><div class="control-links"><a class="btn secondary small" href="/?screen=host" target="_blank" rel="noopener">Bewerk inhoud en instellingen</a><a class="btn secondary small" href="/?screen=player&amp;room=${encodeURIComponent(state.room)}" target="_blank" rel="noopener">Open spelerpagina</a><a class="btn secondary small" href="/?screen=tv" target="_blank" rel="noopener">Tv zonder knoppen</a></div></details>${playerPanel}</aside></div>`;
}
const previousHost = window.renderHost;
window.renderHost = function() {
  const body=previousHost();
  return state?.host?`<div class="control-host-link"><a class="btn" href="/?screen=control">🎬 Open tv met regieknoppen</a><a class="btn secondary" href="/?screen=player&amp;room=${encodeURIComponent(state.room)}" target="_blank" rel="noopener">📱 Speel als aangemelde speler</a><button class="btn secondary" data-action="open-christmas-confirm">↺ RESET HELE SPEL</button></div>${body}`:body;
};
const previousOverview = window.adminOverview;
window.adminOverview = function() {
  const c=state.current, awardIndex=state.awards_stage;
  if(awardIndex>=0) {
    const current=state.award_steps?.[awardIndex];
    return `<div class="grid"><div class="card span-8"><div class="eyebrow">Live regie · grote finale</div><h2 class="section-title">Onthulling ${awardIndex+1} van ${state.award_steps.length}</h2><p>${current?.type==='last_two'?'De laatste twee staan klaar. Laat de spanning oplopen.':'Iedere onthulling blijft staan tot jij verder klikt.'}</p><div class="button-row"><button class="btn" data-host="awards" ${awardIndex>=state.award_steps.length-1?'disabled':''}>Volgende onthulling</button><button class="btn secondary" data-host="awards_reset">Sluit Award Show</button><a class="btn secondary" href="/?screen=tv" target="_blank">Open tv-scherm</a></div></div><div class="span-4">${renderScoreboard(true)}</div></div>`;
  }
  if(c?.kind==='geo' && c.phase==='intro') return `<div class="grid"><div class="card span-8"><div class="eyebrow">GeoGuessr · locatie ${c.step_index+1}/${c.series_total}</div><h2 class="section-title">De locatie staat klaar</h2><p>Toon het beeld eerst op de tv. De telefoons krijgen nog geen kaart.</p><div class="button-row"><button class="btn" data-host="advance">Toon video of foto op tv</button><button class="btn danger" data-host="skip">Sla de rest over</button><a class="btn secondary" href="/?screen=tv" target="_blank">Open tv-scherm</a></div></div><div class="span-4">${renderScoreboard(true)}</div></div>`;
  if(c?.kind==='geo' && c.phase==='preview') return `<div class="grid"><div class="card span-8"><div class="eyebrow">GeoGuessr · locatie ${c.step_index+1}/${c.series_total}</div><h2 class="section-title">Bekijk de video eerst samen</h2><p>Speel de video op de tv af, eventueel met geluid. Er loopt nog geen timer en spelers zien nog geen kaart.</p><div class="button-row"><button class="btn" data-host="advance">Start gokfase</button><button class="btn danger" data-host="skip">Sla de rest over</button><a class="btn secondary" href="/?screen=tv" target="_blank">Open tv-scherm</a></div></div><div class="span-4">${renderScoreboard(true)}</div></div>`;
  if(c?.phase==='subresults') return `<div class="grid"><div class="card span-8"><div class="eyebrow">De uitslag blijft zichtbaar</div><h2 class="section-title">${labelKind(c.kind)} · ${c.step_index+1}/${c.series_total}</h2><p>Neem de tijd om de keuzes en afstanden te bekijken. De volgende vraag start pas na jouw klik.</p><div class="button-row"><button class="btn" data-host="advance">${c.step_index+1===c.series_total?'Onthul eindklassement':'Volgende vraag'}</button><button class="btn danger" data-host="skip">Sla de rest over</button><a class="btn secondary" href="/?screen=tv" target="_blank">Open tv-scherm</a></div></div><div class="span-4">${renderScoreboard(true)}</div></div>`;
  return previousOverview();
};
const previousPhaseName = window.phaseName;
window.phaseName = function(phase) { return phase==='auction_rules'?'veilinguitleg':phase==='preview'?'samen kijken':phase==='subresults'?'tussenstand':phase==='reveal_pending'?'klaar voor onthulling':previousPhaseName(phase); };
const previousSettings = window.adminSettings;
window.adminSettings = function() {
  let html=previousSettings();
  html=html.replace(/(<input type="number" min="5" max="300" data-timer-kind="perfect20" value=")\d+("\s*)>/, (_, start, end) => `${start}35${end} disabled>`);
  html=html.replace(/(<input type="number" min="5" max="300" data-timer-kind="rebus" value=")\d+("\s*)>/, (_, start, end) => `${start}300${end} disabled>`);
  html=html.replace(/(<input type="number" min="5" max="300" data-timer-kind="memory" value=")\d+("\s*)>/, (_, start, end) => `${start}200${end} disabled>`);
  html=html.replace('min="5" max="300" data-timer-kind="reaction"', 'min="20" max="300" data-timer-kind="reaction"');
  html=html.replace('<div class="card span-12"><h2 class="section-title">Importeren', `<div class="card span-12"><h2 class="section-title">Minigames met meerdere rondes</h2><p>Minority Game heeft altijd zes vragen. GeoGuessr telt afstanden op en geeft pas na de laatste locatie slokken.</p><label>GeoGuessr-locaties per spel<input id="geo-round-count" type="number" min="1" max="${state.admin.catalog.geo.length}" value="${state.admin.settings.series_rounds?.geo||8}"></label></div><div class="card span-12"><h2 class="section-title">Importeren`);
  return html+`<section class="card"><h2 class="section-title">Wheel of Doom</h2><label for="wheel-options">Eén vak per regel. Begin een herkansing met 🔄.</label><textarea id="wheel-options" rows="10">${esc((state.admin.settings.wheel||[]).join('\n'))}</textarea><button class="btn" data-action="save-wheel">Bewaar vakken</button></section>${drinkEditor()}`;
};
const previousField = window.renderField;
window.renderField = function(path,label,type='text') {
  if(type==='source') {
    const value=getPath(draft,path)||'';
    return `<label class="wide">${esc(label)}<input data-field="${path}" data-type="text" value="${esc(value)}">${value?`<img class="source-preview" src="${esc(value)}" alt="Origineel Instagram-screenshot">`:''}<button type="button" class="btn secondary small" data-source="${path}">Kies screenshot uit bronmateriaal</button></label>`;
  }
  if(type==='video') {
    const value=getPath(draft,path)||'';
    return `<label class="wide">${esc(label)}<input data-field="${path}" data-type="text" value="${esc(value)}"><button type="button" class="btn secondary small" data-upload="${path}">Upload MP4 of WebM</button> <button type="button" class="btn secondary small" data-source="${path}">Kies uit bronmateriaal/locaties</button>${value?`<video src="${esc(value)}" controls preload="metadata" playsinline style="display:block;width:100%;max-height:260px;margin-top:12px"></video>`:''}</label>`;
  }
  if(selectedKind==='geo' && path==='image') return previousField(path,label,type).replace('</label>',' <button type="button" class="btn secondary small" data-source="image">Kies uit bronmateriaal/locaties</button></label>');
  return previousField(path,label,type);
};
const previousAdminContent = window.adminContent;
window.adminContent = function() {
  const html=previousAdminContent();
  if(selectedKind==='geo') {
    const pinNote=draft?.needs_pin?'<div class="note">Deze persoonlijke locatie staat klaar als concept. Klik op de kaart om de exacte pin te zetten en bewaar daarna de wijzigingen. Tot dan wordt deze locatie niet gespeeld.</div>':'';
    const matchNote=draft?.needs_match?'<div class="note">De koppeling tussen deze video en het adres is nog onzeker. Bekijk de video en klik pas na controle op <strong>Bevestig videokoppeling</strong>. Tot dan wordt deze locatie niet gespeeld. <button type="button" class="btn secondary small" data-action="confirm-geo-match">Bevestig videokoppeling</button></div>':'';
    const enabled=draft?.enabled!==false;
    const controls=`<div class="card"><h2 class="section-title">Deze locatie spelen?</h2><p>${enabled?'Deze locatie is ingeschakeld.':'Deze locatie wordt overgeslagen.'}</p><div class="button-row"><button type="button" class="btn secondary" data-action="toggle-geo-enabled">${enabled?'Uitschakelen':'Inschakelen'}</button><button type="button" class="btn secondary" data-action="move-geo-up" ${selectedIndex===0?'disabled':''}>↑ Eerder spelen</button><button type="button" class="btn secondary" data-action="move-geo-down" ${selectedIndex>=state.admin.catalog.geo.length-1?'disabled':''}>↓ Later spelen</button></div><p class="muted">Klik op Bewaar om de speelstatus op te slaan. De volgordeknoppen worden direct opgeslagen.</p></div>`;
    return `<div class="note">Upload MP4, WebM of foto's rechtstreeks naar Supabase. Bekijk het bestand en zet daarna de pin. De host start de gokfase apart. Beloningen voor de volledige GeoGuessr-reeks stel je in bij de eerste locatie.</div>${pinNote}${matchNote}${controls}${html}`;
  }
  if(selectedKind==='minority') return `<div class="note">Beloningen voor het hele Minority Game stel je in bij de eerste vraag.</div>${html}`;
  if(selectedKind!=='higherlower') return html;
  return `<div class="note">De elf screenshots zijn als accountgegevens toegevoegd. De originele screenshots tonen volgeraantallen en blijven daarom verborgen tijdens het raden. Upload een apart uitgesneden profielfoto als je die vóór de onthulling wilt tonen. Beloningen voor de volledige Instagramreeks stel je in bij het eerste account.</div>${html}`;
};

const previousChooseSource = window.chooseSource;
function locationSourceTile(file) {
  const preview=file.type.startsWith('video/')
    ? `<video src="${esc(file.url)}" controls preload="metadata" playsinline aria-label="Voorvertoning ${esc(file.name)}"></video>`
    : `<img src="${esc(file.url)}" alt="Voorvertoning ${esc(file.name)}">`;
  return `<div class="source-photo source-media-card">${preview}<span>${esc(file.name)}</span><button type="button" class="btn small" data-source-url="${esc(file.url)}">Kies dit bestand</button></div>`;
}

let lastAnimatedSipRound='';
function animateSipRewards() {
  const c=state?.current;
  if(!c||c.phase!=='results'||lastAnimatedSipRound===c.id)return;
  lastAnimatedSipRound=c.id;
  document.querySelectorAll('[data-budget-from][data-budget-to]').forEach(node=>{
    const from=Number(node.dataset.budgetFrom),to=Number(node.dataset.budgetTo);
    if(!Number.isFinite(from)||!Number.isFinite(to))return;
    node.textContent=String(from);
    const start=performance.now();
    const frame=time=>{
      const progress=Math.min(1,(time-start)/1400);
      node.textContent=String(Math.round(from+(to-from)*(1-(1-progress)**3)));
      if(progress<1)requestAnimationFrame(frame);
    };
    requestAnimationFrame(frame);
  });
}
function finalPerformance(c, d) {
  switch(c.kind){
    case 'reaction':
      return d.false?'Valse start':d.ms==null?'Geen reactie':`${Number(d.ms).toLocaleString('nl-NL',{maximumFractionDigits:3})} ms`;
    case 'rebus': {
      const last=d.attempts?.at(-1);
      const answer=d.answer??last?.value;
      if(answer==null)return 'Geen antwoord';
      return `<span class="rebus-answer">${esc(answer)}</span><strong class="${d.answer!=null||last?.correct?'result-good':'result-wrong'}">${d.answer!=null||last?.correct?'Goed':'Fout'} · ${seconds(d.seconds??last?.elapsed)}</strong>`;
    }
    case 'memory': {
      const seen=new Set();
      const responses=(d.responses||[]).filter(response=>{
        const key=(response.matched||response.value).trim().toLowerCase();
        if(seen.has(key))return false;
        seen.add(key);
        return true;
      });
      return `<b>${d.count??0}/${d.total||19} goed</b> ${responses.map(response=>`<span class="${response.correct?'result-good':'result-wrong'}">${response.correct?'✓':'×'} ${esc(response.value)}</span>`).join(' · ')}`;
    }
    case 'higherlower':
      return `<b>${d.correct??0} goed · reeks ${d.best_streak??0}</b> ${(d.answers||[]).map((answer,index)=>`<span class="${answer.correct?'result-good':'result-wrong'}">${index+1}: ${answer.guess==='higher'?'H':answer.guess==='lower'?'L':'—'}${answer.guess==null?'':answer.correct?' ✓':' ×'}</span>`).join(' · ')}`;
    case 'closest':
      return (d.answers||[]).map((answer,index)=>`<span>V${index+1}: ${answer.answer==null?'—':Number(answer.answer).toLocaleString('nl-NL')} · ±${answer.deviation==null?'—':Number(answer.deviation).toLocaleString('nl-NL')}</span>`).join('');
    case 'minority':
      return `<b>${d.points??0}× minderheid</b> ${(d.answers||[]).map((answer,index)=>`<span>${index+1}: ${answer.answer==null?'—':esc(c.results.rounds?.[index]?.content?.options?.[answer.answer]??(answer.answer===0?'A':'B'))}${answer.earned?' ✓':''}</span>`).join(' · ')}`;
    case 'geo':
      return `<b>Totaal ${distance(d.total_km)}</b>${(d.distances||[]).map((km,index)=>`<span>${index+1}: ${distance(km)}</span>`).join('')}`;
    default:
      return '';
  }
}
function renderFinalSipResults(c,tv=false) {
  const perfect20=c.kind==='perfect20';
  const heading={rebus:'Antwoord · goed/fout · tijd',memory:'Antwoorden',higherlower:'Reeks en keuzes',closest:'Schatting en afwijking',minority:'Keuzes',geo:'Afstanden'}[c.kind]||'Reactietijd';
  const ranked=[...state.players].sort((a,b)=>(c.results.ranks?.[a.id]?.rank??999)-(c.results.ranks?.[b.id]?.rank??999));
  const rows=ranked.map(p=>{
    const rank=c.results.ranks?.[p.id]?.rank, earned=c.results.sips?.[p.id];
    const d=c.results.detail?.[p.id]||{};
    const stop=d.answer==null?'Time-out':seconds(d.answer);
    const deviation=d.answer==null?'—':seconds(d.deviation??Math.abs(Number(d.answer)-20));
    const metric=perfect20?`${stop} · afwijking ${deviation}`:finalPerformance(c,d);
    const budget=earned==null?p.budget:`<b data-budget-from="${p.budget-earned}" data-budget-to="${p.budget}">${p.budget}</b>`;
    const player=`${avatar(p,'small')}<span class="final-player-text"><b>${esc(p.name)}</b>${tv?'':`<small>${metric}</small>`}</span>`;
    const performance=!tv?'':perfect20?`<span class="final-metric final-stop" role="cell">${stop}</span><span class="final-metric final-deviation" role="cell">${deviation}</span>`:
      `<span class="final-metric ${['geo','closest'].includes(c.kind)?'final-metric-series':''}" role="cell">${metric}</span>`;
    return `<div class="final-sips-row ${rank===1?'is-winner':''}" role="row"><span class="final-rank" role="cell">${rank===1?'🥇':rank===2?'🥈':rank===3?'🥉':`${rank??'—'}.`}</span><span class="final-player" role="cell">${player}</span>${performance}<strong class="final-earned" role="cell">${earned==null?'—':earned?'+'.concat(earned):'0'} <span aria-label="slokken">🍺</span></strong><strong class="final-budget" role="cell">${budget} <span aria-label="slokken">🍺</span></strong></div>`;
  }).join('');
  const headers=!tv?'':perfect20?'<span role="columnheader">Stoptijd</span><span role="columnheader">Afwijking</span>':`<span role="columnheader">${heading}</span>`;
  return `<section class="final-sips ${tv?'has-performance':''} is-${esc(c.kind)}" aria-label="Einduitslag ${esc(state.kinds[c.kind])}"><header class="final-sips-title"><span class="eyebrow">EINDUITSLAG</span><h2>🏆 ${esc(state.kinds[c.kind])}</h2></header><div class="final-sips-table" role="table"><div class="final-sips-columns" role="row"><span role="columnheader">Positie</span><span role="columnheader">Aapje</span>${headers}<span role="columnheader">Verdiend</span><span role="columnheader">Budget</span></div>${rows}</div></section>`;
}
function renderTVSubresults(c) {
  const r=c.results, step=c.step_index+1;
  const head=`<header class="subshow-head"><span class="eyebrow">${c.kind==='geo'?'LOCATIE':'VRAAG'} ${step} VAN ${c.series_total}</span><h2>${esc(state.kinds[c.kind])}</h2></header>`;
  const players=[...state.players];
  if(c.kind==='geo') {
    players.sort((a,b)=>(r.detail?.[a.id]?.km??Infinity)-(r.detail?.[b.id]?.km??Infinity));
    const rows=players.map((p,i)=>`<div class="subshow-row"><b class="subshow-rank">${i+1}.</b>${avatar(p,'small')}<b>${esc(p.name)}</b><strong>${distance(r.detail?.[p.id]?.km)}</strong>${r.standings?`<span>Totaal ${distance(r.standings[p.id])}</span>`:''}</div>`).join('');
    return `${head}<div class="subshow-geo"><section class="subshow-map"><h3>📍 ${esc(c.content.location)}</h3><div id="geo-map" class="geo-map" data-map="results"></div></section><section class="subshow-list"><div class="eyebrow">Alle afstanden</div>${rows}</section></div>`;
  }
  if(c.kind==='closest') {
    players.sort((a,b)=>(r.detail?.[a.id]?.deviation??Infinity)-(r.detail?.[b.id]?.deviation??Infinity));
    const rows=players.map((p,i)=>{const d=r.detail?.[p.id]||{};return `<div class="subshow-row"><b class="subshow-rank">${i+1}.</b>${avatar(p,'small')}<b>${esc(p.name)}</b><strong>${d.answer==null?'Geen antwoord':Number(d.answer).toLocaleString('nl-NL')}</strong><span>± ${d.deviation==null?'—':Number(d.deviation).toLocaleString('nl-NL')}</span></div>`;}).join('');
    return `${head}<div class="subshow-answer"><span>${esc(c.content.question)}</span><strong>${Number(c.content.answer).toLocaleString('nl-NL')} ${esc(c.content.unit)}</strong></div><section class="subshow-list">${rows}</section>`;
  }
  if(c.kind==='minority') {
    const groups=[0,1].map(index=>`<div class="subshow-choice ${r.minority===index?'minority-winner':''}">${c.content.images?.[index]?`<img src="${esc(c.content.images[index])}" alt="${esc(c.content.options[index])}">`:''}<h3>${esc(c.content.options[index])} · ${r.counts[index]}</h3><div>${r.groups[index].map(id=>`<span>${avatar(playerOf(id),'small')} ${esc(nameOf(id))}</span>`).join('')}</div></div>`).join('<strong class="subshow-vs">VS</strong>');
    return `${head}<p class="subshow-question">${esc(c.content.question)}</p><div class="subshow-choices">${groups}</div><p class="subshow-verdict">${r.minority==null?(r.counts[0]===r.counts[1]?'GELIJKSPEL – GEEN WINNAARS':'Geen minderheid'):'De minderheid wint deze vraag'}</p>`;
  }
  const verdict=`${esc(accountName(c.content.second))}: ${Number(c.content.second.followers).toLocaleString('nl-NL')} volgers`;
  const rows=players.map(p=>{const d=r.detail?.[p.id]||{};return `<div class="subshow-row">${avatar(p,'small')}<b>${esc(p.name)}</b><strong>${d.guess==null?'Geen antwoord':d.correct?'✅ Goed':'❌ Fout'}</strong></div>`;}).join('');
  return `${head}<div class="instagram-stage">${renderVersus(c.content,true)}</div><div class="subshow-answer"><span>${esc(accountName(c.content.first))}: ${Number(c.content.first.followers).toLocaleString('nl-NL')} volgers</span><strong>${verdict}</strong></div><section class="subshow-list">${rows}</section>`;
}
function compactTVResults(c) {
  const r=c.results, players=[...state.players], auction=c.kind==='auction';
  const title=auction?`Auction ${c.auction_number||c.number} · ${c.content.title}`:state.kinds[c.kind];
  const head=`<div class="tv-results-head"><span class="round-banner">RONDE ${c.number}</span><h2>${esc(title)}</h2></div>`;
  if(auction) {
    const loser=playerOf(r.loser), highest=Math.max(...Object.values(r.bids)), highestPlayers=players.filter(p=>r.bids[p.id]===highest), decider=playerOf(r.decider);
    const sharedDeciders=c.content.decider_rule&&highestPlayers.length>1;
    const role=sharedDeciders?`<div class="tv-result-hero decider"><strong>👑 DE BEPALERS</strong><div class="tv-shared-avatars">${highestPlayers.map(p=>avatar(p,'small')).join('')}</div><b>${highestPlayers.map(p=>esc(p.name)).join(' · ')}</b><span>Gelijk hoogste bod: ${highest} slokken</span><small>Jullie bepalen samen. ${esc(c.content.decider_rule)}</small></div>`:decider?`<div class="tv-result-hero decider"><strong>👑 DE BEPALER</strong>${avatar(decider,'large')}<b>${esc(decider.name)}</b><span>Hoogste bod: ${highest} slokken</span><small>${esc(c.content.decider_rule)}</small></div>`:`<div class="tv-result-hero decider"><strong>👑 HOOGSTE BOD</strong><b>${highestPlayers.map(p=>esc(p.name)).join(' · ')}</b><span>${highest} slokken</span></div>`;
    const rows=players.sort((a,b)=>r.bids[a.id]-r.bids[b.id]||a.name.localeCompare(b.name)).map(p=>{const paid=p.id===r.loser?0:r.bids[p.id]??0,duel=r.duel_ids?.includes(p.id)?` · ⚡ ${r.duel?.[p.id]==null?'geen tik':`${Math.round(r.duel[p.id])} ms`}`:'';return `<div class="tv-compact-row ${p.id===r.loser?'lowest':''} ${p.id===r.decider?'highest':''}">${avatar(p,'small')}<b>${esc(p.name)}</b><span>${r.exempt?.includes(p.id)?'🃏 Vrijgesteld':r.bids[p.id]+' geboden · −'+paid+' betaald'+duel}</span><strong>🍺 ${p.budget+paid} → <b data-budget-from="${p.budget+paid}" data-budget-to="${p.budget}">${p.budget}</b></strong></div>`;}).join('');
    return `${head}<div class="tv-result-heroes"><div class="tv-result-hero lowest"><strong>🙈 DE LUL · LAAGSTE BOD</strong>${avatar(loser,'large')}<b>${esc(loser.name)}</b><span>${r.bids[loser.id]} slokken · moet de opdracht uitvoeren</span></div>${role}</div><div class="tv-compact-task">${esc(c.content.text)}</div><div class="tv-compact-grid tv-auction-grid">${rows}</div><div class="tv-result-note">${r.duel_ids?.length?`⚡ Reactieduel tussen ${r.duel_ids.map(nameOf).map(esc).join(' en ')} · `:''}🍺 Virtuele slokken.</div>`;
  }
  return renderFinalSipResults(c,true);
}
const previousRewardResults = window.renderResults;
const previousPersonalOutcome = window.personalOutcome;
window.personalOutcome = function(c,me) {
  if(c.phase==='results'&&c.kind!=='auction')return '';
  const base=previousPersonalOutcome(c,me);
  const earned=c.phase==='results'?c.results?.sips?.[me.id]:undefined;
  if(earned===undefined) return base;
  const rank=c.results.ranks?.[me.id]?.rank;
  return `<div class="feedback-card feedback-good sip-personal"><strong>${rank?`#${rank} · `:''}🍺 +${earned} slokken verdiend</strong><span>🍺 Jouw budget: ${me.budget-earned} → ${me.budget} slokken voor de volgende Auction</span></div>${base}`;
};
window.renderResults = function(c,tv) {
  if(tv&&c.phase==='results'&&c.wheel?.open)return wheelStage(c);
  if(c.phase==='results'&&c.results?.mystery)return mysteryResult(c,tv);
  if(tv&&c.phase==='results'&&c.kind==='rebus'&&c.results&&!c.results.skipped&&!c.rebus_ranking)return rebusReveal(c);
  if(tv&&c.phase==='subresults'&&c.results&&['geo','closest','minority','higherlower'].includes(c.kind))return renderTVSubresults(c);
  if(c.phase==='results'&&c.results&&!c.results.skipped&&c.kind!=='auction')return renderFinalSipResults(c,tv);
  if(tv&&c.phase==='results'&&c.results&&!c.results.skipped)return compactTVResults(c);
  if(c.phase==='results'&&c.results?.exempt?.includes(state.me))return compactTVResults(c);
  const html=previousRewardResults(c,tv);
  if(c.phase!=='results'||!c.results||c.results.skipped) return html;
  const x=c.content, lines=[];
  if(c.kind==='auction') {
    if(x.penalty_last||x.text) lines.push(`<p><strong>Opdracht voor ${esc(nameOf(c.results.loser))}:</strong> ${esc(x.penalty_last||x.text)}</p>`);
    if(c.results.duel_ids?.length) lines.push(`<p><strong>Reactieduel bij gelijk laagste bod:</strong> ${c.results.duel_ids.map(nameOf).map(esc).join(' · ')}</p>`);
    lines.push(`<div class="result-list">${[...state.players].sort((a,b)=>a.budget-b.budget).map(p=>playerLine(p,`🍺 ${p.budget} slokken over`,`Bod: ${c.results.bids[p.id]} · ${p.id===c.results.loser?'moet de opdracht uitvoeren':'bod betaald'}`)).join('')}</div>`);
  } else if(c.results.ranks) {
    const ranks=Object.entries(c.results.ranks);
    for(const [rank,field,label] of [[1,'reward_first','Winnaar'],[2,'reward_second','Tweede plaats'],[3,'reward_third','Derde plaats']]) {
      if(x[field]) for(const [id,value] of ranks.filter(([,v])=>v.rank===rank)) lines.push(`<p><strong>${label} · ${esc(nameOf(id))}:</strong> ${esc(x[field])}</p>`);
    }
    if(x.penalty_last&&ranks.length) {
      const last=Math.max(...ranks.map(([,v])=>v.rank));
      for(const [id] of ranks.filter(([,v])=>v.rank===last)) lines.push(`<p><strong>Straf / challenge · ${esc(nameOf(id))}:</strong> ${esc(x.penalty_last)}</p>`);
    }
  }

  const sipRows=c.kind==='auction'||!c.results.sips?'':`<section class="card wine sip-results"><div class="eyebrow center">Feestelijk beloningsmoment</div><h2 class="section-title center">🍺 Slokken verdiend</h2><div class="result-list">${sortedByRanks(c.results.ranks).map(p=>{const earned=c.results.sips[p.id]||0,rank=c.results.ranks[p.id].rank;return `<div class="sip-result-row"><span class="rank">#${rank||'—'}</span>${avatar(p,'small')}<b>${esc(p.name)}</b><strong class="sip-gain">+${earned} SLOKKEN 🍺</strong><span class="sip-budget">${p.budget-earned} → <b data-budget-from="${p.budget-earned}" data-budget-to="${p.budget}">${p.budget}</b> slokken</span></div>`;}).join('')}</div><p class="muted center">De host start de volgende Auction wanneer iedereen de uitslag heeft gezien.</p></section>`;
  const playerChoice=c.kind==='auction'&&!tv&&state.me===c.results.loser?`<section class="card wine center"><div class="button-row"><button class="btn secondary" data-action="auction-choice-player" data-auction-choice="accept">Opdracht gedaan</button></div></section>`:'';
  return html+sipRows+(lines.length?`<section class="card wine"><h2 class="section-title">Beloningen en opdrachten</h2>${lines.join('')}</section>`:'')+playerChoice;
};
window.chooseSource = async function(field) {
  if(selectedKind!=='geo' || !['video','image'].includes(field)) return previousChooseSource(field);
  try {
    const response=await fetch('/api/source-files?kind=geo&token='+encodeURIComponent(token));
    const data=await response.json();
    if(!response.ok) throw Error(data.error||'Locatiebronmateriaal niet beschikbaar');
    const files=data.files.filter(file=>field==='video'?file.type.startsWith('video/'):file.type.startsWith('image/'));
    const overlay=document.createElement('div');overlay.className='source-overlay';
    overlay.innerHTML=`<div class="source-dialog card" role="dialog" aria-modal="true" aria-label="Kies locatiebestand"><div class="source-heading"><div><div class="eyebrow">Bronmateriaal · locaties</div><h2 class="section-title">Kies een ${field==='video'?'video':'foto'}</h2><p class="muted">Bestanden uit bronmateriaal/locaties</p></div><button class="btn secondary small" data-close-source>Sluiten</button></div>${files.length?`<div class="source-grid">${files.map(locationSourceTile).join('')}</div>`:`<p class="note">Nog geen ${field==='video'?'MP4-, M4V- of WebM-video’s':'foto’s'} in bronmateriaal/locaties. Zet je bestand daar neer en open deze kiezer opnieuw.</p>`}</div>`;
    overlay.addEventListener('click',event=>{
      const choice=event.target.closest('[data-source-url]');
      if(choice){setPath(draft,field,choice.dataset.sourceUrl.split('?')[0]);const input=document.querySelector(`[data-field="${field}"]`);if(input)input.value=choice.dataset.sourceUrl.split('?')[0];overlay.remove();notify('Locatiebestand gekozen. Klik op Bewaar wijzigingen.');}
      else if(event.target===overlay||event.target.closest('[data-close-source]'))overlay.remove();
    });
    document.body.appendChild(overlay);
  } catch(error) { notify(error.message); }
};

document.addEventListener('click', event=>{
  const button=event.target.closest('[data-action="enable-sound"]');
  if(button){playTone(700,.2);button.textContent='Geluid geactiveerd';}
  const confirm=event.target.closest('[data-action="confirm-geo-match"]');
  if(confirm && draft){draft.needs_match=false;notify('Koppeling bevestigd. Klik op Bewaar wijzigingen.');render();}
});

function playFinaleCue(kind, step) {
  if(!state?.settings.sound) return;
  try {
    soundCtx ||= new (window.AudioContext||window.webkitAudioContext)();
    soundCtx.resume();
    const ctx=soundCtx, start=ctx.currentTime;
    const note=(frequency,at,length=.25,type='triangle')=>{
      const tone=ctx.createOscillator(), volume=ctx.createGain();
      tone.type=type;tone.frequency.value=frequency;
      volume.gain.setValueAtTime(.0001,start+at);
      volume.gain.exponentialRampToValueAtTime(.1,start+at+.025);
      volume.gain.exponentialRampToValueAtTime(.0001,start+at+length);
      tone.connect(volume).connect(ctx.destination);tone.start(start+at);tone.stop(start+at+length);
    };
    if(kind==='last_two') {
      const samples=Math.floor(ctx.sampleRate*.07), buffer=ctx.createBuffer(1,samples,ctx.sampleRate), data=buffer.getChannelData(0);
      for(let i=0;i<samples;i++)data[i]=(Math.random()*2-1)*(1-i/samples);
      for(let i=0;i<16;i++){
        const hit=ctx.createBufferSource(), gain=ctx.createGain(), filter=ctx.createBiquadFilter();
        hit.buffer=buffer;filter.type='lowpass';filter.frequency.value=360;
        gain.gain.value=.18+(i/16)*.14;hit.connect(filter).connect(gain).connect(ctx.destination);hit.start(start+i*.09);
      }
    } else if(kind==='underaap') {
      for(let i=0;i<3;i++){
        const tone=ctx.createOscillator(), volume=ctx.createGain(), at=start+i*.23;
        tone.type='sawtooth';tone.frequency.setValueAtTime(580,at);tone.frequency.exponentialRampToValueAtTime(190,at+.18);
        volume.gain.setValueAtTime(.0001,at);volume.gain.exponentialRampToValueAtTime(.07,at+.02);volume.gain.exponentialRampToValueAtTime(.0001,at+.19);
        tone.connect(volume).connect(ctx.destination);tone.start(at);tone.stop(at+.2);
      }
    } else if(kind==='podium'&&step?.rank===1) {
      [392,494,587,784].forEach((frequency,i)=>note(frequency,i*.15,.7,'sine'));
    } else if(kind==='podium') {
      note(440,0,.2);note(660,.18,.35);
    } else note(690,0,.18);
  } catch { playTone(kind==='underaap'?220:780,.3); }
}

if(state) render();

function drinkEditor(){
  const {drink_inventory: drinks, settings} = state.admin;
  return `<section class="card"><h2 class="section-title">Shotjesrad · ${state.mode==='live'?'Speelvoorraad':'Testvoorraad'}</h2>
  <label>Quizmaster<select id="drink-host"><option value="">Quizmaster op tv</option>${state.players.map(p=>`<option value="${esc(p.id)}" ${p.id===settings.quizmaster?'selected':''}>${esc(p.name)}</option>`).join('')}</select></label>
  <div class="drink-stock-list">${(drinks||[]).map(d=>`<div class="drink-stock-row">
    ${drinkPicture(d.name,d.image)}<div><strong>${esc(d.name)}</strong><small>${d.remaining===0?'Niet beschikbaar':'Beschikbaar'} · ${d.selected}× gekozen · ${d.remaining===null?'Voor meerdere draaien':d.remaining+' op voorraad'}</small></div>
    <button class="btn small secondary" data-drink-stock="${esc(d.id)}">${d.remaining===0?'Vul aan':'Markeer leeg'}</button>
  </div>`).join('')}</div>
  ${globalThis.AAPJES_SUPABASE_URL?`<label class="drink-upload">Upload flesafbeeldingen<input type="file" id="drink-images" accept="image/png" multiple></label>`:''}</section>`;
}
document.addEventListener('change',async event=>{
  if(event.target.id==='drink-host'){
    await host('drinks_config',{quizmaster:event.target.value});
    return;
  }
  if(event.target.id!=='drink-images')return;
  const input=event.target;
  const files=[...input.files];
  const images=new Map(state.admin.drink_inventory.map(d=>[d.image.split('/').at(-1),d.image]));
  if(files.some(file=>!images.has(file.name))){
    notify('Selecteer de benoemde PNG-bestanden uit bronmateriaal/shotjesrad.');
    input.value='';
    return;
  }
  input.disabled=true;
  const failed=[];
  for(const file of files){
    const path=images.get(file.name);
    try{
      const response=await fetch('/api/upload',{method:'POST',headers:{'Content-Type':'application/json','X-Game-Token':token},
        body:JSON.stringify({content_type:'image/png',drink_image:path})});
      const signed=await response.json();
      if(!response.ok)throw Error(signed.error);
      const key=signed.key.split('/').map(encodeURIComponent).join('/');
      const url=`${window.AAPJES_SUPABASE_URL}/storage/v1/object/upload/sign/de-aapjes-media/${key}?token=${encodeURIComponent(signed.token)}`;
      const uploaded=await fetch(url,{method:'PUT',headers:{apikey:window.AAPJES_SUPABASE_KEY,'Content-Type':'image/png'},body:file});
      const verified=await fetch(path,{cache:'reload'});
      if(!verified.ok||!verified.headers.get('Content-Type')?.startsWith('image/png'))throw Error(uploaded.status);
    }catch{
      failed.push(file.name);
    }
  }
  render();
  notify(failed.length?`Uploadcontrole mislukt: ${failed.join(', ')}`:`${files.length} flesafbeeldingen beschikbaar.`);
});
document.addEventListener('click',async event=>{
  const button=event.target.closest('[data-drink-stock]');
  if(!button)return;
  const drink=state.admin.drink_inventory.find(d=>d.id===button.dataset.drinkStock);
  if(!drink)return;
  button.disabled=true;
  if(!await host('drink_stock',{session_id:state.admin.session_id,id:drink.id,selected:drink.selected,available:drink.remaining===0})){
    button.disabled=false;
  }
});

function mysteryStage(c) {
  return `${roundHead(c)}<section class="mystery-stage center">${c.phase==='active'?liveMeta(c):c.phase==='countdown'?`<div class="countdown" data-countdown>${remaining(c)}</div>`:''}<div class="mystery-gift" aria-hidden="true">🎁<b>?</b></div><div class="eyebrow">MYSTERY AUCTION</div><h2>Deze keer wint de HOOGSTE bieder!</h2><p>Het mysterie blijft geheim. Alleen de hoogste bieder betaalt zijn bod. Durf jij het aan?</p></section>`;
}
function mysteryResult(c,tv) {
  const r=c.results, winner=playerOf(r.winner);
  return `${roundHead(c)}<section class="mystery-stage center"><div class="game-emoji">${c.content.mystery_wheel?"🔮":"🃏"}</div><h2>${esc(r.prize||'DE GOUDEN JOKER – IMMUNITEIT')}</h2>${avatar(winner,'large')}<p><b>${esc(winner?.name)}</b> wint en betaalt ${r.paid} slokken.</p>${c.content.mystery_wheel?'':'<p>Zet je Joker in zolang een volgende open veiling nog openstaat.</p>'}<div class="mystery-bids">${state.players.map(p=>`<span>${esc(p.name)} · ${r.bids[p.id]} geboden · 🍺 ${p.budget}${p.joker?' 🃏':''}</span>`).join('')}</div></section>`;
}
function rebusReveal(c) {
  const caption=c.content.caption_image;
  return `<section class="rebus-reveal center"><h2>De originele caption van Reyer</h2>${caption?`<img src="${esc(caption)}" alt="Originele Instagram-caption van Reyer">`:''}<p>${esc(c.content.answers?.[0])}</p></section>`;
}
function jokerButton() {
  return '<button class="btn full joker-button" data-action="use-joker">🃏 ZET JOKER IN</button>';
}
function jokerAnnouncement(c) {
  return `<div class="joker-announcement" role="status">${c.exempt.map(id=>`<b>🃏 ${esc(nameOf(id))} heeft zijn Gouden Joker ingezet!</b>`).join('')}</div>`;
}
function personalWheel(attempt) {
  if(attempt.kind==='shot')return `<section class="card center personal-shot" role="status">${drinkPicture(attempt.outcome,attempt.images?.[attempt.index])}
    <h2 class="section-title">${esc(attempt.outcome)}</h2><p>Vrijwillig · alcoholvrij kan ook</p></section>`;
  return feedbackBanner(null,`Het rad koos: ${attempt.outcome}`,attempt.budget_change?`Jouw biedbudget: ${attempt.budget_change.winner_before} → ${attempt.budget_change.winner_after}`:'');
}
function wheelIsFortune(c) {
  return Boolean(c.wheel?.fortune_first&&c.wheel.index===0);
}
function wheelAttempt(c) {
  const wheel=c.wheel;
  if(!wheel)return null;
  const last=wheel.attempts.at(-1);
  return last&&(last.slot??(last.player===wheel.players[wheel.index]?wheel.index:-1))===wheel.index?last:null;
}
function wheelNeedsTarget(attempt) {
  return ['steal','remove'].includes(attempt?.effect)&&!attempt.budget_change;
}
function wheelControls(c) {
  const attempt=wheelAttempt(c);
  if(attempt?.kind==='shot'&&!attempt.outcome&&attempt.start_at>Date.now()/1000+serverOffset)return '<button class="btn full" disabled>SHOTJESRAD START ZO…</button>';
  if(attempt&&!attempt.outcome)return '<button class="btn full" data-wheel-wait disabled>HET RAD DRAAIT…</button>';
  if(['shot_self','shot_host'].includes(attempt?.effect))return '<p>Het Shotjesrad verschijnt zo…</p>';
  if(wheelNeedsTarget(attempt))return '<p class="gold">Klik op een Aapje op het tv-scherm.</p>';
  if(!attempt||attempt.effect==='reroll'||attempt.outcome.startsWith('🔄'))return '<button class="btn full" data-action="wheel_spin">DRAAI HET RAD</button>';
  return `<button class="btn full" data-action="wheel_next">VOLGENDE →</button>`;
}
function wheelTargetStage(attempt, player) {
  const options=state.players.filter(p=>p.id!==player.id);
  const title=attempt.effect==='steal'?'Van wie steelt deze Aap 2 slokken?':'Bij welke Aap verdwijnen 3 slokken?';
  return `<section class="wheel-stage fortune center"><h2>${esc(title)}</h2><div class="wheel-person">${avatar(player,'small')} <b>${esc(player.name)}</b></div><div class="wheel-targets">${options.map(p=>`<button class="btn secondary" data-action="wheel_target" data-target="${esc(p.id)}" ${screen==='control'?'':'disabled'}>${avatar(p,'small')}<span>${esc(p.name)}</span><b>🍺 ${p.budget}</b></button>`).join('')}</div></section>`;
}
function wheelBudgetResult(player, attempt) {
  const change=attempt?.budget_change;
  if(!change)return '';
  if(!change.target){
    const delta=change.winner_after-change.winner_before;
    return `<div class="wheel-change ${delta<0?'wheel-debit':''}"><strong>${delta>0?'+':''}${delta} 🍺</strong><span>Biedbudget ${change.winner_before} → ${change.winner_after}</span></div>`;
  }
  const target=esc(nameOf(change.target)), winner=esc(player.name), steal=attempt.effect==='steal';
  const unit=change.amount===1?'slok':'slokken';
  const title=steal?`${winner} steelt ${change.amount} ${unit} van ${target}!`:`${change.amount} ${unit} van ${target} ${change.amount===1?'verdwijnt':'verdwijnen'}!`;
  return `<h3>${title}</h3><div class="wheel-budget-change"><span>${target} · 🍺 ${change.target_before} → ${change.target_after} <b class="wheel-loss">−${change.amount}</b></span>${steal?`<span>${winner} · 🍺 ${change.winner_before} → ${change.winner_after}</span>`:''}</div>`;
}
function wheelPicture(label) {
  const variants=['jäger','stëlz','salmari','kersen','citroen','alcoholvrij'];
  const index=variants.findIndex(word=>label.toLocaleLowerCase().includes(word));
  return index<0?'':`<i class="wheel-drink" style="--sprite-x:${index%3*50}%;--sprite-y:${index<3?0:100}%" aria-hidden="true"></i>`;
}
function drinkPicture(label,image){
  return image?`<img class="drink-picture" src="${esc(image)}" alt="">`:wheelPicture(label);
}
function wheelStage(c) {
  const wheel=c.wheel, attempt=wheelAttempt(c), shot=attempt?.kind==='shot';
  const fortune=!shot&&wheelIsFortune(c), mystery=!shot&&wheel.mystery;
  const player=shot?(playerOf(attempt.player)||{name:'De quizmaster'}):playerOf(wheel.players[wheel.index]);
  if(wheelNeedsTarget(attempt))return wheelTargetStage(attempt,player);
  const options=attempt?.labels||wheel.labels||(fortune?wheel.fortune_options:wheel.options);
  const arc=360/(options.length||1), colors=shot?['#116274','#8b3260','#28684e','#97482d','#3c5180','#76562b']:mystery?['#48236c','#241431','#603777','#301b49']:fortune?['#155e3c','#217a4f','#0a4b32','#2a8b55']:['#871c2b','#391117','#a52736','#55131f'];
  const gradient=options.map((_,i)=>`${colors[i%colors.length]} ${i*arc}deg ${(i+1)*arc}deg`).join(',');
  const outcome=attempt?.outcome;
  const angle=attempt&&options.length?3240-(attempt.index+.5)*arc:0;
  const title=shot?'SHOTJESRAD VOOR '+(attempt.quizmaster?'DE QUIZMASTER':player.name.toUpperCase()):mystery?'🔮 MYSTERY WHEEL':fortune?'🍀 WHEEL OF FORTUNE 🏆':'😈 WHEEL OF DOOM 💀';
  const sectors=options.map((label,i)=>{
    const icon=shot?drinkPicture(label,attempt.images?.[i]):mystery?'✦':fortune?['✦','☘','★'][i%3]:wheelPicture(label)||['✦','💀'][i%2];
    return `<span class="wheel-sector" style="--label-angle:${(i+.5)*arc}deg"><i aria-hidden="true">${icon}</i><b>${esc(label.replace(/^[^\p{L}\p{N}+-]+/u,''))}</b></span>`;
  }).join('');
  return `<section class="wheel-stage wheel-show ${shot?'shot':mystery?'mystery':fortune?'fortune':'doom'} ${outcome?'wheel-revealed':''} center">
    ${options.length?`<div class="wheel-machine"><div class="wheel-pointer" aria-hidden="true">▼</div><div class="wheel-disc" data-wheel-angle="${angle}" style="background:conic-gradient(${gradient});--wheel-angle:${outcome?angle:0}deg">${sectors}<div class="wheel-hub" aria-hidden="true">${shot?'✦':mystery?'?':fortune?'🍀':'💀'}</div></div></div>`:''}
    <div class="wheel-presentation"><h2>${esc(title)}</h2><div class="wheel-person">${avatar(player,'large')} <b>${esc(player?.name)}</b></div>
    ${outcome?`${shot?`<div class="drink-reveal">${drinkPicture(outcome,attempt.images?.[attempt.index])}</div>`:''}<h3 class="wheel-outcome">${esc(outcome)}</h3>${attempt.transfers?`<div class="heist-transfers">${attempt.transfers.map(t=>`<span>${esc(nameOf(t.id))} −2 🍺 → ${t.balance}</span>`).join('')}</div>`:''}${wheelBudgetResult(player,attempt)}${shot?'<p class="shot-note">Vrijwillig · alcoholvrij kan ook</p>':''}`:attempt?'<p role="status">Het rad draait…</p>':''}</div>
  </section>`;

}

let backgroundAudio=null, backgroundWanted=false, backgroundVolume=.13, singalongAudio=null, singalongFile='', challengePlaying=false, challengeReady=false, challengeTimers=[];
function backgroundControls() {
  return `<details class="music-controls"><summary>🎄 Kerstmuziek</summary><button class="btn secondary small" data-action="toggle-background">${backgroundWanted?'Zet muziek uit':'Zet muziek aan'}</button> <button class="btn secondary small" data-action="choose-background">Kies audiobestand</button><label>Volume <input type="range" min="0" max="1" step=".01" value="${backgroundVolume}" data-background-volume></label></details>`;
}
function refreshBackground() {
  if(!backgroundAudio)return;
  const video=document.querySelector('[data-geo-video]');
  const geoPlaying=video&&!video.paused&&!video.ended;
  const wheel=state?.current?.wheel?.open && wheelAttempt(state.current);
  const wheelPlaying=wheel&&wheel.reveal_at>Date.now()/1000+serverOffset;
  if(backgroundWanted&&!challengePlaying&&!geoPlaying&&!wheelPlaying&&state?.awards_stage<0)backgroundAudio.play().catch(()=>{});
  else backgroundAudio.pause();
}
function audioPicker(onPick) {
  const input=document.createElement('input');
  input.type='file';
  input.accept='audio/*,.mp3,.m4a,.wav,.ogg';
  input.onchange=()=>{if(input.files[0])onPick(input.files[0]);};
  input.click();
}
function setLocalAudio(old,file) {
  if(old){old.pause();if(old.src.startsWith('blob:'))URL.revokeObjectURL(old.src);}
  return new Audio(URL.createObjectURL(file));
}
function singalongControls(c) {
  const verdict=c.results?.singalong;
  if(verdict)return `<p><strong>${verdict.verdict==='pass'?'Geslaagd':'Mislukt · Wheel of Doom'}</strong></p>`;
  return `<button class="btn secondary" data-action="choose-singalong">${singalongFile?esc(singalongFile):'Kies lokaal audiobestand'}</button><button class="btn full secondary" data-action="play-singalong" ${singalongAudio&&!challengePlaying?'':'disabled'}>${challengePlaying?'CHALLENGE SPEELT…':'START ZANGCHALLENGE'}</button><div class="button-row"><button class="btn small secondary" data-action="singalong-pass" ${challengeReady?'':'disabled'}>GESLAAGD</button><button class="btn small secondary" data-action="singalong-fail" ${challengeReady?'':'disabled'}>MISLUKT</button></div>`;
}
function stopSingalong() {
  for(const timer of challengeTimers)clearTimeout(timer);
  challengeTimers=[];
  if(singalongAudio){singalongAudio.pause();singalongAudio.muted=false;}
  challengePlaying=false;
  refreshBackground();
}
async function playSingalong(c) {
  const audio=singalongAudio;
  if(!audio||challengePlaying)return;
  if(!Number.isFinite(audio.duration)||audio.duration<=20){notify('Kies een afspeelbaar fragment van meer dan 20 seconden.');return;}
  challengeReady=false;
  challengePlaying=true;
  audio.currentTime=0;
  audio.muted=false;
  refreshBackground();
  try{
    await audio.play();
    if(!await host('singalong_start',{round_id:c.id}))throw Error('Challenge kon niet starten.');
    const started=performance.now();
    const update=()=>{
      if(state.current?.id!==c.id){stopSingalong();return;}
      audio.muted=audio.currentTime>=10&&audio.currentTime<20;
      const ready=audio.currentTime>=20&&performance.now()-started>=20000;
      if(ready&&!challengeReady){challengeReady=true;render();}
      if(audio.ended||(ready&&audio.currentTime>=30)){stopSingalong();render();}
    };
    const interval=setInterval(update,50);
    challengeTimers=[interval];
    render();
  }catch(error){stopSingalong();notify(error.message);}
}
if(screen==='host')document.addEventListener('click',async event=>{
  if(!event.target.closest('[data-action="save-wheel"]'))return;
  const options=$('#wheel-options').value.split('\n').map(option=>option.trim()).filter(Boolean);
  if(await host('wheel_config',{options}))notify('Vakken bewaard.');
});
if(screen==='control'){
  document.addEventListener('click',async event=>{
    const button=event.target.closest('button[data-action]');
    if(!button)return;
    const action=button.dataset.action, c=state?.current;
    if(action==='toggle-background'){
      backgroundAudio ||= new Audio('/christmas-loop.wav');
      backgroundAudio.loop=true;
      backgroundAudio.volume=backgroundVolume;
      backgroundWanted=!backgroundWanted;
      button.textContent=backgroundWanted?'Zet muziek uit':'Zet muziek aan';
      refreshBackground();
    }else if(action==='choose-background'){
      audioPicker(file=>{
        backgroundAudio=setLocalAudio(backgroundAudio,file);
        backgroundAudio.loop=true;
        backgroundAudio.volume=backgroundVolume;
        backgroundWanted=true;
        button.textContent='Wijzig audiobestand';
        const toggle=$('[data-action="toggle-background"]');
        if(toggle)toggle.textContent='Zet muziek uit';
        refreshBackground();
      });
    }else if(action==='choose-singalong'){
      audioPicker(file=>{singalongAudio=setLocalAudio(singalongAudio,file);singalongFile=file.name;render();});
    }else if(action==='play-singalong'){
      await playSingalong(c);
    }else if(action==='singalong-pass'||action==='singalong-fail'){
      if(await host('singalong_result',{round_id:c.id,verdict:action==='singalong-pass'?'pass':'fail'})){
        stopSingalong();challengeReady=false;
      }
    }else if(['wheel_open','wheel_spin','wheel_next','wheel_target','rebus_ranking'].includes(action)){
      button.disabled=true;
      if(action==='wheel_spin'){playTone(360,.3);if(backgroundAudio)backgroundAudio.pause();}
      if(!await host(action,{round_id:c.id,target:button.dataset.target,attempt_id:wheelAttempt(c)?.id}))button.disabled=false;
    }
  });
  document.addEventListener('input',event=>{
    if(!event.target.matches('[data-background-volume]'))return;
    backgroundVolume=Number(event.target.value);
    if(backgroundAudio)backgroundAudio.volume=backgroundVolume;
  });
  setInterval(refreshBackground,300);
}

if(screen==='control'||screen==='tv'){
  let lastSpin=null, lastTick=0, stopPlayed=false;
  setInterval(()=>{
    const c=state?.current, attempt=c?.wheel?.open&&wheelAttempt(c), disc=$('[data-wheel-angle]');
    if(!attempt||!disc)return;
    const spinId=attempt.id||attempt.reveal_at;
    if(lastSpin!==spinId){lastSpin=spinId;lastTick=0;stopPlayed=false;}
    const duration=(attempt.reveal_at-(attempt.start_at||attempt.reveal_at-10));
    const progress=Math.min(1,Math.max(0,1-(attempt.reveal_at-Date.now()/1000-serverOffset)/duration));
    const angle=(1-(1-progress)**3)*Number(disc.dataset.wheelAngle);
    disc.style.setProperty('--wheel-angle',angle+'deg');
    const slots=attempt.labels?.length||c.wheel.labels?.length||(wheelIsFortune(c)?c.wheel.fortune_options.length:c.wheel.options.length);
    const tick=Math.floor(angle*slots/360);
    if(tick!==lastTick&&progress<1){lastTick=tick;playTone(470+tick%3*60,.023);}
    if(progress===1&&!stopPlayed){stopPlayed=true;const fortune=wheelIsFortune(c);playTone(fortune?920:280,.45);if(fortune)confetti();}
  },32);
}
