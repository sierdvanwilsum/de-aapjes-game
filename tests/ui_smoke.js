// Run with: osascript -l JavaScript tests/ui_smoke.js
ObjC.import('Foundation');
const read = path => $.NSString.stringWithContentsOfFileEncodingError(path, $.NSUTF8StringEncoding, null).js;
const appSource = read('web/app.js').replace(/\nconnect\(\);\s*$/, '');
const seriesSource = read('web/series-ui.js').replace(/window\.(roundHead|renderIntro|renderCountdown|waiting|renderVersus|renderActive|renderTVActive|renderResults|personalOutcome|renderAwards|renderHost|adminOverview|phaseName|adminSettings|renderField|adminContent|chooseSource)/g, '$1');
const documentStub = {addEventListener() {}, querySelector() {return null;}};
function makeApp(screen) {
  return new Function('document','location','localStorage','setInterval','URLSearchParams','structuredClone', appSource+seriesSource+
    '; return {setState: s => state=s, setContent: (kind,item) => {selectedKind=kind; draft=item;}, setContentAt: (kind,index) => {selectedKind=kind; selectedIndex=index; draft=null;}, setLocalFiles: entries => {localGeoFiles.clear();localGeoFolder="Testmap";entries.forEach(([key,url])=>localGeoFiles.set(key,{url,file:{type:"video/mp4"}}));}, findLocalGeo, renderField, renderActive, renderTVActive, renderIntro, renderCountdown, renderResults, renderPlayer, renderHost, renderControl, renderChristmasConfirmation, personalOutcome, adminContent, adminSettings, adminSchedule, renderAwards, renderGeoPreview, locationSourceTile, memoryTiming};')(
      documentStub,{search:'?screen='+screen},{getItem(){return '';}},()=>{},class {get(){return screen;}},value=>JSON.parse(JSON.stringify(value)));
}
const sample=JSON.parse(read('examples/import-template.json'));
const p1={id:'a',name:'Aap Een',photo:'',budget:27,score:10,instagram:{followers:100},stats:{wins:1,losses:0,auctions:0,spent:0,sips_earned:7,auction_wins:0,positions:[],geo_best:null,memory_best:0}};
const p2={id:'b',name:'Aap Twee',photo:'',budget:26,score:0,instagram:{followers:200},stats:{wins:0,losses:1,auctions:1,spent:5,sips_earned:6,auction_wins:1,positions:[],geo_best:null,memory_best:0}};
const kinds={auction:'The Auction',perfect20:'Perfect 20',rebus:'Rebus Race',higherlower:'Instagram Higher or Lower',reaction:'Reaction Battle',memory:'Memory Madness',closest:'Closest Wins',minority:'Minority Game',geo:'GeoGuessr: De Aapjes Edition'};
const ranks={a:{rank:1,points:10},b:{rank:2,points:0}};
const mkState=c=>({players:[p1,p2],me:'a',room:'ABCDE',kinds,current:c,settings:{sound:false},admin:{catalog:sample.catalog,schedule:sample.schedule,settings:sample.settings,history:[]},host:true,cursor:0,schedule_count:17,join_url:'http://localhost:8765',awards_stage:-1});
const assert=(condition,message)=>{if(!condition)throw Error(message);};
let lobbyRenders=0;
const lobbyApp={set innerHTML(value){lobbyRenders++;},get innerHTML(){return '';}};
const lobbyDoc={addEventListener(){},querySelector(selector){return selector==='#app'?lobbyApp:null;},querySelectorAll(){return [];}};
const lobby=new Function('document','location','localStorage','setInterval','URLSearchParams','structuredClone',appSource+seriesSource+';return {receive};')(lobbyDoc,{search:'?screen=tv',origin:'http://localhost'},{getItem(){return '';}},()=>{},class{get(){return 'tv';}},value=>JSON.parse(JSON.stringify(value)));
const lobbyState={...mkState(null),revision:5,server_now:Date.now()/1000};
lobby.receive(lobbyState);
lobby.receive({...lobbyState,server_now:lobbyState.server_now+1});
assert(lobbyRenders===1,'Ongewijzigde lobby mag niet elke seconde opnieuw navigeren');
lobby.receive({...lobbyState,room:'FGHIJ',revision:0});
assert(lobbyRenders===2,'Nieuwe kamer met lagere revisie moet zichtbaar worden');
const wheelView=makeApp('control');
const wheelRound={kind:'auction',phase:'results',number:9,content:{mystery:true,mystery_wheel:true},results:{mystery:true,winner:'a',paid:2,bids:{a:2,b:0},prize:'Mystery Wheel'},wheel:{open:true,mystery:true,index:0,players:['a'],labels:['Bankoverval','Test'],attempts:[]}};
wheelView.setState(mkState(wheelRound));
assert(wheelView.renderResults(wheelRound,true).includes('wheel-show mystery'),'Mystery Wheel wordt door de veilinguitslag verborgen');
wheelRound.wheel.attempts=[{slot:0,kind:'shot',quizmaster:true,player:null,index:0,labels:['Jägermeister Original Mini'],images:['/bronmateriaal/shotjesrad/jagermeister-mini.png'],outcome:'Jägermeister Original Mini',effect:'drink'}];
const shotScreen=wheelView.renderResults(wheelRound,true);
assert(shotScreen.includes('SHOTJESRAD VOOR DE QUIZMASTER')&&shotScreen.includes('drink-reveal'),'Shotjesrad mist ontvanger of grote drankafbeelding');
const scheduleHost=makeApp('host');
const hostSchedule=mkState(null);
hostSchedule.admin.schedule=['perfect20','auction','geo','auction','memory','auction','auction','auction'];
hostSchedule.admin.catalog={...hostSchedule.admin.catalog,auction:[
  {title:'Pink Prison'}, {title:'Mystery Auction',mystery:true}, {title:'Mystery Auction',mystery:true,mystery_wheel:true},
  {title:'TikTok Challenge'}, {title:'René Le Blanc Challenge'}
]};
scheduleHost.setState(hostSchedule);
const scheduleHtml=scheduleHost.adminSchedule();
assert(scheduleHtml.includes('Auction 2 · Mystery Auction · Gouden Joker')&&scheduleHtml.includes('Auction 3 · Mystery Auction · Mystery Wheel'),'Beide Mystery Auctions moeten herkenbaar in het schema staan');
assert(scheduleHtml.includes('Auction 1 · Pink Prison')&&scheduleHtml.includes('Auction 4 · TikTok Challenge')&&scheduleHtml.includes('Auction 5 · René Le Blanc Challenge'),'Gewone Auctions missen hun nummer of titel');
hostSchedule.cursor=2;
hostSchedule.admin.auction_count=2;
assert(scheduleHost.adminSchedule().includes('Auction 3 · Mystery Auction · Mystery Wheel'),'Volgende geplande Auction houdt geen rekening met handmatig gestarte Auctions');
hostSchedule.admin.default_schedule=['perfect20','auction','geo','auction','memory','auction','reaction','auction','auction'];
hostSchedule.admin.schedule=hostSchedule.admin.default_schedule.slice(0,-1);
hostSchedule.cursor=hostSchedule.admin.schedule.length;
const legacySchedule=scheduleHost.adminSchedule();
assert(legacySchedule.includes('Speelschema bij START KERSTDINER')&&legacySchedule.includes('<li>Auction 5 · René Le Blanc Challenge</li>'),'Ouder schema moet ook de volledige volgorde voor een nieuwe sessie tonen');
const controlGeo=makeApp('control');
controlGeo.setState({...mkState(null),mode:'live'});
assert(!controlGeo.renderControl().includes('open-christmas-confirm')&&!controlGeo.renderControl().includes('RESET HELE SPEL'),'Resetknop mag niet op het tv-regiescherm staan');
assert(controlGeo.renderHost().includes('RESET HELE SPEL'),'Host mist resetknop in de beheeromgeving');
controlGeo.setState({...mkState(null),mode:'test'});
assert(!controlGeo.renderControl().includes('open-christmas-confirm'),'Nieuwe sessie mag ook in testmodus niet vanaf het tv-regiescherm gestart worden');
controlGeo.setState({...mkState(null),mode:'live'});
const resetConfirm=controlGeo.renderChristmasConfirmation();
assert(resetConfirm.includes('nieuwe roomcode')&&resetConfirm.includes('4 slokken')&&resetConfirm.includes('ronde 1')&&resetConfirm.includes('data-action="start-christmas"'),'Resetbevestiging legt nieuwe kamer en speelstart niet uit');
const auctionTie={id:'auction-tie',kind:'auction',number:1,content:{text:'Testopdracht',decider_rule:'Kies samen de opdracht.'},phase:'tie_reveal',submissions:{a:0,b:0},tie_ids:['a','b'],duel:{},results:null};
controlGeo.setState(mkState(auctionTie));
assert(controlGeo.renderControl().includes('beslissingsduel'),'Host mist het reactieduel na een gelijk laagste bod');
const openTie=controlGeo.renderControl();
assert(openTie.includes('Gelijk laagste bod')&&!openTie.includes('${c.content'),'Veilingscherm toont een letterlijke templatevariabele');
auctionTie.content.mystery=true;
assert(controlGeo.renderControl().includes('Gelijk hoogste bod'),'Mysteryduel mist hoogste bod');
delete auctionTie.content.mystery;
auctionTie.phase='tie_prepare';auctionTie.prepare_until=Date.now()/1000-1;
assert(controlGeo.renderControl().includes('Start beslissingsduel'),'Host kan de groene knop niet starten');
const auctionPhone=makeApp('player');auctionTie.phase='tie_duel';auctionTie.go_at=Date.now()/1000+3;auctionTie.ends_at=auctionTie.go_at+7;auctionTie.duel_count=0;
auctionPhone.setState(mkState(auctionTie));
assert(auctionPhone.renderPlayer().includes('data-action="duel"'),'Speler met gelijk laagste bod mist de groene knop');
auctionTie.phase='results';auctionTie.results={bids:{a:0,b:0},loser:'a',duel:{a:350,b:220},duel_ids:['a','b'],highest_ids:['a','b'],decider:null,choice:null};
controlGeo.setState(mkState(auctionTie));
const auctionTieResult=controlGeo.renderControl();
assert(auctionTieResult.includes('DE BEPALERS')&&auctionTieResult.includes('Jullie bepalen samen')&&auctionTieResult.includes('Reactieduel')&&auctionTieResult.includes('350 ms')&&!auctionTieResult.includes('Loting'),'Gelijkspel moet reactietijden en gezamenlijke beslissers tonen');
const localRound={id:'local-geo',kind:'geo',number:1,content:{...sample.catalog.geo[0],local_file:'Videos geoguesser /locatie.mp4'},phase:'preview',step_index:0,series_total:7};
controlGeo.setState(mkState(localRound));
assert(controlGeo.renderControl().includes('Selecteer lokale mediamap'),'Host mist lokale mapselectie');
assert(controlGeo.renderGeoPreview(localRound,true).includes(localRound.content.video),'Regie mist online terugval bij ontbrekende lokale map');
const onlyLocal={...localRound,content:{...localRound.content,video:'',image:''}};
assert(controlGeo.renderGeoPreview(onlyLocal,true).includes('Lokaal bestand ontbreekt'),'Melding voor ontbrekend lokaal bestand zonder online versie ontbreekt');
const compactRound={...localRound,content:{...localRound.content,tv_video:'/uploads/tv-test.mp4'}};
assert(controlGeo.renderGeoPreview(compactRound,true).includes('/uploads/tv-test.mp4'),'Compacte tv-video heeft geen voorrang bij online afspelen');
controlGeo.setLocalFiles([['locatie.mp4','blob:compact']]);
assert(controlGeo.findLocalGeo('Videos geoguesser /locatie.MOV')?.key==='locatie.mp4','Compacte MP4 moet een bestaande MOV-koppeling herkennen');
controlGeo.setLocalFiles([]);
let finishButton=controlGeo.renderControl().match(/<button[^>]*>Ronde afronden<\/button>/)?.[0];
assert(finishButton?.includes('disabled'),'Ronde afronden mag tijdens videovoorvertoning niet de gokfase starten');
localRound.phase='active';
finishButton=controlGeo.renderControl().match(/<button[^>]*>Ronde afronden<\/button>/)?.[0];
assert(finishButton&&!finishButton.includes('disabled'),'Ronde afronden moet tijdens de actieve gokfase beschikbaar zijn');
localRound.phase='preview';
controlGeo.setLocalFiles([['locatie.mp4','blob:lokale-video']]);
assert(controlGeo.findLocalGeo(localRound.content.local_file)?.key==='locatie.mp4','Videomap zelf selecteren moet opgeslagen pad herkennen');
assert(controlGeo.renderGeoPreview(localRound,true).includes('blob:lokale-video'),'Lokale video wordt na mapselectie niet getoond');
controlGeo.setLocalFiles([['vakantie/locatie.mp4','blob:een'],['feest/locatie.mp4','blob:twee']]);
assert(!controlGeo.findLocalGeo(localRound.content.local_file),'Dubbele bestandsnamen mogen niet automatisch worden gekoppeld');
controlGeo.setLocalFiles(sample.catalog.geo.map((item,index)=>[item.local_file.split('/').pop(),'blob:video-'+index]));
assert(controlGeo.renderControl().includes('7/7 gekoppeld'),"Zeven video's uit de rechtstreeks gekozen videomap moeten automatisch koppelen");
localRound.phase='results';localRound.results={skipped:true};
assert(controlGeo.renderControl().includes('Ronde afgerond'),'Na de uitslag moet duidelijk zijn dat de ronde al klaar is');
localRound.phase='preview';localRound.results=null;
controlGeo.setState(mkState({...localRound,kind:'rebus',content:sample.catalog.rebus[0],phase:'active'}));
finishButton=controlGeo.renderControl().match(/<button[^>]*>Ronde afronden<\/button>/)?.[0];
assert(finishButton&&!finishButton.includes('disabled')&&finishButton.includes('data-host="finish_round"'),'Host moet een lopende rebusronde kunnen afronden');
controlGeo.setState(mkState({...localRound,kind:'higherlower',content:{first:sample.catalog.higherlower[0],second:sample.catalog.higherlower[1]},phase:'active'}));
finishButton=controlGeo.renderControl().match(/<button[^>]*>Ronde afronden<\/button>/)?.[0];
assert(finishButton&&!finishButton.includes('disabled'),'Host moet Instagram Higher or Lower kunnen afronden');
const phoneGeo=makeApp('player');phoneGeo.setState(mkState(localRound));
assert(!phoneGeo.renderGeoPreview(localRound,false).includes('locatie.mp4'),'Telefoon mag lokaal mediabestand niet tonen');
let rendered=0;
for(const screen of ['player','tv']) {
  const app=makeApp(screen);
  for(const kind of Object.keys(kinds)) {
    const content=kind==='higherlower'?{first:sample.catalog.higherlower[0],second:sample.catalog.higherlower[1],difficulty_gap:214}:sample.catalog[kind][0];
    const c={id:'round-'+kind,kind,number:1,content,phase:'active',ends_at:Date.now()/1000+30,started_at:Date.now()/1000-5,submissions:{},submitted_count:0,total_count:2,step_index:0,series_total:['higherlower','minority','geo','closest'].includes(kind)?(kind==='higherlower'?10:kind==='geo'?8:kind==='closest'?4:6):1};
    app.setState(mkState(c));
    for(const html of [app.renderIntro(c),app.renderCountdown(c),app.renderActive(c,p1),app.renderTVActive(c)]) {
      assert(html&&html.length>50,'Leeg '+screen+'-scherm voor '+kind);rendered++;
    }
    if(kind!=='auction') assert(app.renderIntro(c).includes('intro-simple')&&!app.renderIntro(c).includes('sip-reward-guide')&&!app.renderIntro(c).includes('SPELREGELS'),'Korte speluitleg ontbreekt');
    if(kind==='perfect20') {
      assert(!app.renderActive(c,p1).includes('data-timer'),'Perfect 20 toont een klok');
      assert(app.renderCountdown(c).includes('data-countdown'),'Perfect 20 mist gezamenlijke countdown');
      assert(!app.renderTVActive(c).includes('data-timer'),'TV toont verborgen klok');
    }
    if(kind==='auction') {const auctionIntro=app.renderIntro(c),auctionPlay=app.renderActive(c,p1);assert(auctionIntro.includes('intro-head')&&!auctionIntro.includes('SPELREGELS')&&!auctionIntro.includes('competitiepunten'),'Auction-uitleg is niet compact');assert(auctionPlay.includes('Je biedt met slokken bier')&&auctionPlay.includes('Je hebt nog 27 slokken')&&!auctionPlay.includes('Alternatief:'),'Auction biedt niet duidelijk met slokken bier');}
    if(kind==='reaction') assert(app.renderTVActive(c).includes('reaction-tv')&&!app.renderTVActive(c).includes('data-timer')&&!app.renderActive(c,p1).includes('data-timer'),'Reaction toont een klok of mist rood/groen');
    if(kind==='memory') {
      assert(app.renderActive(c,p1).includes('placeholder="Vul hier je antwoorden in..."'),'Memory placeholder fout');
      assert(app.renderActive(c,p1).includes('data-memory-timer')&&app.renderTVActive(c).includes('data-memory-timer'),'Memory heeft geen aparte klok op telefoon of tv');
      const clock={started_at:1000,ends_at:1200,memory_view:120};
      assert(app.memoryTiming(clock,1000).seconds===120&&app.memoryTiming(clock,1000).viewing,'Kijktimer begint niet op 120 seconden');
      assert(app.memoryTiming(clock,1119.5).seconds===1&&app.memoryTiming(clock,1120).seconds===80&&!app.memoryTiming(clock,1120).viewing,'Antwoordtimer begint niet op 80 seconden');
    }
    if(kind==='minority')assert(app.renderActive(c,p1).includes('data-choice="0"')&&app.renderTVActive(c).includes('minority-pair'),'Minority-beeldkeuzes ontbreken');
    if(kind==='higherlower'){
      assert(!app.renderActive(c,p1).includes('361'),'Volgers van tweede account gelekt');
      assert(app.renderActive(c,p1).includes('data-choice="higher"'),'Speler kan niet Higher kiezen');
      assert(app.renderActive(c,p1).includes('Goos heeft MEER dan Rijk'),'Vergelijking op telefoon onduidelijk');
      assert(app.renderTVActive(c).includes('instagram-stage'),'TV moet de gedeelde vergelijking tonen');
    }
    if(kind==='geo') {
      c.content.video='/bronmateriaal/locaties/test.mp4';
      c.phase='preview';
      assert(!app.renderGeoPreview(c,false).includes('<video'),'Telefoon toont de video tijdens samen kijken');
      assert(app.renderGeoPreview(c,true).includes('data-geo-audio'),'TV-video mist apart audiospoor');
      assert(app.renderGeoPreview(c,true).includes('Speel met geluid'),'TV-video mist geluidsknop');
      assert(app.renderGeoPreview(c,true).includes('id="geo-volume"'),'TV-video mist volumeregelaar');
      assert(app.renderHost().includes('Start gokfase'),'Host kan gokfase niet starten');
      assert(app.renderControl().includes('Start gokfase op telefoons'),'Regie mist overgang na video');
      c.phase='active';
      assert(app.renderControl().includes('TOON RESULTATEN'),'Regie moet actief spel kunnen afronden');
      assert(!app.renderActive(c,p1).includes('<video'),'Telefoon speelt video tegelijk met kaart');
      assert(!app.renderTVActive(c).includes('<video'),'TV speelt video tegelijk met gokfase');
      rendered+=3;
    }
    const detail={a:{},b:{}};
    if(kind==='perfect20')detail.a=detail.b={answer:20.14,deviation:.14};
    if(kind==='rebus')detail.a=detail.b={answer:'Bro net uit de bios #captain amarica #sival wat',seconds:4,attempts:[{value:'verkeerd',correct:false},{value:'Bro net uit de bios #captain amarica #sival wat',correct:true}]};
    if(kind==='reaction')detail.a=detail.b={ms:250,false:false};
    if(kind==='memory')detail.a=detail.b={count:1,matched:['ster'],answers:['ster'],responses:[{value:'ster',correct:true}]};
    if(kind==='closest')detail.a=detail.b={answer:165,deviation:0,rank:1,earned:10};
    if(kind==='minority')detail.a={answer:0,earned:1};
    if(kind==='minority')detail.b={answer:1,earned:0};
    if(kind==='geo')detail.a=detail.b={answer:{lat:52,lng:4},km:10};
    c.phase='results';
    if(kind==='auction')c.results={bids:{a:10,b:5},loser:'b',duel:{},lottery_ids:[],choice:null};
    else if(kind==='higherlower')c.results={detail:{a:{best_streak:2,correct:3,wrong:1,answers:[{guess:'higher',correct:true}]},b:{best_streak:0,correct:0,wrong:4,answers:[{guess:'lower',correct:false}]}},ranks,rounds:[{content,detail:{a:{guess:'higher',correct:true},b:{guess:'lower',correct:false}}}]};
    else if(kind==='minority')c.results={detail:{a:{points:3,answers:[{answer:0,earned:1}]},b:{points:0,answers:[{answer:1,earned:0}]}},ranks,rounds:[{content,detail}]};
    else if(kind==='geo')c.results={detail:{a:{total_km:10,distances:[10]},b:{total_km:20,distances:[20]}},ranks,rounds:[{content,detail}]};
    else if(kind==='closest')c.results={detail:{a:{points:40,answers:[detail.a]},b:{points:0,answers:[detail.b]}},ranks,rounds:[{content,detail}]};
    else c.results={detail,ranks};
    if(kind!=='auction')c.results.sips={a:7,b:6};
    if(kind==='rebus'){
      assert(app.renderResults(c,true).includes('rebus-reveal'),'De grote captiononthulling ontbreekt');
      c.rebus_ranking=true;
    }
    const html=app.renderResults(c,true);assert(html&&html.length>50,'Geen uitslag voor '+kind);rendered++;
    if(kind!=='auction')assert(html.includes('final-sips')&&html.includes('data-budget-from="20"')&&html.includes('data-budget-to="27"')&&html.includes('+7')&&!/competitiepunten|spelpunten|40 spelpunten/.test(html),'Uniforme slokkenuitslag ontbreekt');
    if(kind!=='auction')assert(app.personalOutcome(c,p1)===''&&app.renderResults(c,false).includes('final-sips'),'Telefoon toont geen uniforme slokkenuitslag');
    if(kind!=='auction') assert(!html.includes('<details')&&html.includes('final-metric'),'Spelresultaten moeten direct op tv staan');
    if(kind==='perfect20')assert(html.includes('>Stoptijd</span>')&&html.includes('>Afwijking</span>')&&html.includes('20,140 sec')&&html.includes('0,140 sec')&&app.renderResults(c,false).includes('20,140 sec · afwijking 0,140 sec'),'Perfect 20 mist exacte stoptijd of afwijking op tv en telefoon');
    if(kind==='rebus')assert(html.includes('rebus-answer')&&html.includes('Goed · 4,000 sec'),'Rebus mist antwoord, correctheid of tijd');
    if(kind==='reaction')assert(html.includes('250 ms'),'Reaction Battle mist reactietijd');
    if(kind==='geo')assert(html.includes('Totaal 10,00 km')&&html.includes('1: 10,00 km'),'GeoGuessr mist rondeafstand of totale afstand');
    if(kind==='auction')assert(html.includes('DE LUL')&&html.includes('HOOGSTE BOD')&&html.includes('betaald')&&html.includes('→'),'Auction toont laagste, hoogste of budgetverandering niet');
    if(kind==='auction'&&screen==='player'){
      app.setState({...mkState(c),me:'b'});
      const playerAuction=app.renderResults(c,false);
      assert(playerAuction.includes('data-action="auction-choice-player"'),'Speler met de opdracht kan niet kiezen');
      assert(app.personalOutcome(c,p2).includes('Jij hebt het laagst geboden en moet de opdracht uitvoeren'),'Laagste bieder mist duidelijke persoonlijke uitslag');
      assert(!playerAuction.includes('Vrijwillige keuze')&&!playerAuction.includes('aangeboden'),'Verouderde Auction-tekst staat nog op de speleruitslag');
    }




    if(['higherlower','minority','geo','closest'].includes(kind)) {
      c.phase='subresults';c.results=kind==='higherlower'?{detail:{a:{guess:'higher',correct:true},b:{guess:'lower',correct:false}},standings:{a:{best_streak:1,correct:1,wrong:0},b:{best_streak:0,correct:0,wrong:1}}}:kind==='minority'?{detail,counts:[1,1],minority:null,groups:[['a'],['b']],standings:{a:0,b:0}}:kind==='closest'?{detail,standings:{a:10,b:0}}:{detail,standings:{a:10,b:20}};
      assert(app.renderResults(c,true).length>100,'Tussenstand ontbreekt voor '+kind);rendered++;
      if(kind==='geo'){
        assert(app.renderResults(c,true).includes('Alle afstanden'),'GeoGuessr-afstanden ontbreken');
        assert(app.renderResults(c,true).includes('id="geo-map"'),'GeoGuessr-kaart ontbreekt');
        assert(app.renderControl().includes('VOLGENDE RONDE'),'Regie mist volgende locatie');
      }
      if(kind==='higherlower')assert(app.personalOutcome(c,p1).includes('Goed geraden'),'Speler ziet geen Instagram-feedback');
      if(kind==='minority')assert(app.renderResults(c,true).includes('GELIJKSPEL – GEEN WINNAARS'),'Gelijke Minority-uitslag onduidelijk');
    }
  }
  const state=mkState(null);state.awards_stage=0;state.award_steps=[{type:'podium',rank:2,player:'b'},{type:'podium',rank:1,player:'a'},{type:'last_two',players:['a','b']},{type:'underaap',rank:2,player:'b'},{type:'full'}];state.awards=[];
  app.setState(state);assert(app.renderAwards().includes('Geheim'),'Podium onthult teveel');state.awards_stage=2;assert(app.renderAwards().includes('Onderaap'),'Laatste twee ontbreken');state.awards_stage=3;assert(app.renderAwards().includes('DE ONDERAAP VAN 2026'),'Onderaap ontbreekt');rendered+=3;
  assert(app.renderHost().includes('regie'),'Hostscherm ontbreekt');rendered++;
  assert(app.adminSettings().includes('id="geo-round-count"'),'Geo instellingen ontbreken');rendered++;
  assert(app.adminSettings().includes('data-timer-kind="perfect20" value="35" disabled'),'Perfect 20 limiet onjuist');
  app.setState(mkState(null));
  assert(app.renderControl().includes('Open spelerpagina'),'Gecombineerde regie mist spelerlink');
  assert(app.renderControl().includes('VOLGENDE SPEL'),'Gecombineerde regie mist hostbediening');
  assert(app.renderControl().includes('Test tv-geluid'),'Tv-regie mist de geluidstest');
  app.setContent('higherlower',sample.catalog.higherlower[0]);
  assert(app.renderField('photo','Profielfoto','image').includes('Kies uit bronmateriaal'),'Foto kiezer ontbreekt');
  app.setContent('geo',sample.catalog.geo[0]);
  assert(app.renderField('video','Locatievideo','video').includes('Kies uit bronmateriaal/locaties'),'Videokiezer ontbreekt');
  assert(app.locationSourceTile({name:'proef.m4v',url:'/bronmateriaal/locaties/proef.m4v',type:'video/mp4'}).includes('<video'),'Videovoorvertoning ontbreekt');
  app.setState(mkState(null));app.setContentAt('geo',sample.catalog.geo.length-1);
  assert(app.adminContent().includes('Carrer de son Duran'),'Mallorca-locatie ontbreekt in beheer');
}
const shortInstructions={perfect20:'Stop de timer zo dicht mogelijk bij 20 seconden, zonder de timer te zien.',rebus:'Los binnen vijf minuten de rebus op. De snelste met het juiste antwoord wint.',higherlower:'Raad wie meer volgers heeft. De langste reeks goede antwoorden op rij wint.',geo:'Bekijk het beeldmateriaal op de tv en raad waar het is opgenomen.',memory:'Onthoud de woorden in twee minuten. Daarna heb je 80 seconden om ze in te voeren.',closest:'Schat het juiste antwoord. Degene die over alle vragen het beste presteert, wint.',minority:'Kies het antwoord waarvan jij denkt dat de minste Aapjes het kiezen.',reaction:'Druk zo snel mogelijk wanneer het scherm groen wordt.'};
const tenPlayers=Array.from({length:10},(_,i)=>({...p1,id:'p'+i,name:'Speler '+(i+1),budget:20+[8,6,5,4,3,2,1,1,0,0][i],score:0}));
for(const kind of Object.keys(shortInstructions)) {
  const game={id:'ten-'+kind,kind,number:1,phase:'intro',content:sample.catalog[kind][0],step_index:0,series_total:kind==='geo'?7:kind==='closest'?4:kind==='minority'?6:1};
  const app=makeApp('control');app.setState({...mkState(game),players:tenPlayers});
  assert(app.renderIntro(game).includes(shortInstructions[kind]),'Korte uitleg onjuist voor '+kind);
  game.phase='results';if(kind==='rebus')game.rebus_ranking=true;game.results={ranks:Object.fromEntries(tenPlayers.map((p,i)=>[p.id,{rank:i+1,points:100-i}])),sips:Object.fromEntries(tenPlayers.map((p,i)=>[p.id,[8,6,5,4,3,2,1,1,0,0][i]]))};
  if(kind==='perfect20')game.results.detail=Object.fromEntries(tenPlayers.map((p,i)=>[p.id,i===9?{answer:null,deviation:null}:{answer:20+(i+1)/1000,deviation:(i+1)/1000}]));
  const html=app.renderControl();
  assert((html.match(/class=\"final-sips-row/g)||[]).length===10,'Niet alle tien spelers zichtbaar voor '+kind);
  if(kind==='perfect20')assert(html.includes('>Stoptijd</span>')&&html.includes('>Afwijking</span>')&&html.includes('20,001 sec')&&html.includes('Time-out'),'Perfect 20 met tien spelers mist de exacte tijden of time-out');
  assert(html.includes('data-budget-from=\"20\"')&&!/competitiepunten|spelpunten/.test(html),'Slokkenuitslag onjuist voor '+kind);
}
`UI smoke: ${rendered} schermen gerenderd`;
