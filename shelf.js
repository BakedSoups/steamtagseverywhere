"use strict";
const $ = id => document.getElementById(id);
const icons = {
  heart:'<path d="M20.7 5.6a5.45 5.45 0 0 0-7.7 0l-1 1-1-1a5.45 5.45 0 0 0-7.7 7.7l8.7 8.4 8.7-8.4a5.45 5.45 0 0 0 0-7.7Z"/>',
  books:'<path d="M4 4v16M9 4v16m5-15 5 15"/>',
  search:'<circle cx="10.5" cy="10.5" r="7.5"/><path d="m16 16 5 5"/>',
  x:'<path d="m6 6 12 12M6 18 18 6"/>',
  percent:'<path d="m5 19 14-14"/><circle cx="6" cy="6" r="2.5"/><circle cx="18" cy="18" r="2.5"/>',
  down:'<path d="m6 9 6 6 6-6"/>',
  tag:'<path d="M3 3h9l9 9-9 9-9-9z"/><circle cx="8" cy="8" r="1"/>',
  sort:'<path d="M3 6h13M3 11h9M3 16h5M18 10v11m-3-3 3 3 3-3"/>',
  grid:'<g fill="currentColor" stroke="none"><rect x="2" y="2" width="8.6" height="8.6" rx="1.8"/><rect x="13.4" y="2" width="8.6" height="8.6" rx="1.8"/><rect x="2" y="13.4" width="8.6" height="8.6" rx="1.8"/><rect x="13.4" y="13.4" width="8.6" height="8.6" rx="1.8"/></g>',
  list:'<path d="M8 5h13M8 12h13M8 19h13M3 5h.3M3 12h.3M3 19h.3"/>',
  prev:'<path d="m14 6-6 6 6 6"/>', next:'<path d="m10 6 6 6-6 6"/>',
  external:'<path d="M14 4h6v6m0-6L9 15m1-10H4v15h15v-6"/>',
  steam:'<circle cx="12" cy="12" r="11" fill="currentColor" stroke="none"/><g stroke="#191922" stroke-width="2"><path d="m1 12 7 3 7-7-6 8" stroke-width="3"/><circle cx="15.5" cy="8.5" r="4" fill="currentColor"/><circle cx="15.5" cy="8.5" r="1.3"/><circle cx="8" cy="16" r="3" stroke-width="1.3"/></g>',
  switch:'<path d="M10 2H8C4 2 2 5 2 8v8c0 3 2 6 6 6h2z"/><circle cx="6.2" cy="8" r="1" fill="currentColor"/><path fill="currentColor" stroke="none" fill-rule="evenodd" d="M13 1h3q7 0 7 7v8q0 7-7 7h-3zm5 11a2 2 0 1 0 .001 4A2 2 0 0 0 18 12"/>'
};
function icon(key) {
  return '<svg aria-hidden="true" class="ico" viewBox="0 0 24 24">'+icons[key]+'</svg>';
}
document.querySelectorAll('[data-icon]').forEach(el=>el.outerHTML=icon(el.dataset.icon));
function escapeHTML(s){
  return String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
}
function readSaved(){
  try { return new Set(JSON.parse(localStorage.getItem('game-shelf-saved') || '[]')); }
  catch { return new Set(); }
}
const favorites=readSaved(), filters=new Set();
const featured=['413150','1145360','367520','504230','2379780','1868140','268910','588650','632470','646570','105600','391540','1313140','620','553420','1055540','972660','1030300','261570','292030'];
const byName = new Intl.Collator('en',{sensitivity:'base',numeric:true});
const norm=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/['’]/g,'').replace(/[^\p{L}\p{N}+]+/gu,' ').trim();
let games, byID, tagCounts, savedOnly=false, saleOnly=false, page=1, opened=null;
const size=24;
function prepare(records) {
  games=records;
  byID=new Map();
  let checked=0;
  for(const g of games){
    g.key=norm(g.name);
    g.text=norm([g.name,...g.names,...g.slugs,g.id].join(' '));
    g.rank=featured.indexOf(g.id);
    if(g.rank<0)g.rank=featured.length;
    byID.set(g.id,g);
    checked=Math.max(checked,g.steam?.[2]||0,...g.switch.map(s=>s[1]?.[2]||0));
  }
  $('updated').textContent=(location.protocol==='file:'?'Snapshot · ':'')+(checked?'Last price check '+new Date(checked*1000).toLocaleString([], {month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}):'No prices checked');
}
function money(value){return value===0?'Free':'$'+(value/100).toFixed(2)}
function discount(p){
  if(p?.[1]==null||!p[0]||p[1]>=p[0])return 0;
  return Math.max(1,Math.round((1-p[1]/p[0])*100));
}
function saving(g){return Math.max(discount(g.steam),...g.switch.map(s=>discount(s[1])))}
function row(platform,p){
  const sale=discount(p);
  let value;
  if(p?.[1]!=null){
    value=(sale?'<span class="discount">−'+sale+'%</span><del>'+money(p[0])+'</del>':'')+money(p[1]);
  }else if(p?.[0]!=null){
    value='<span class="na">Base</span>'+money(p[0]);
  }else value='<span class="na" title="Price unavailable">—</span>';
  return '<div class="row"><span class="left">'+icon(platform)+(platform==='steam'?'Steam':'Switch')+'</span><span class="price">'+value+'</span></div>';
}
// A local pixel landscape stays visible until the Steam cover loads.
function landscape(g){
  const palettes=[
    ['#509fea','#b4ecd9','#4984b7','#417d5c','#153d3d'],
    ['#791a3d','#ff993b','#b53934','#6b203e','#260f29'],
    ['#172446','#8494c4','#415682','#273659','#0b122b'],
    ['#7753b8','#ff92ad','#9a57a3','#643982','#241949'],
    ['#0d5971','#df9460','#894752','#553359','#211d36'],
    ['#278eb9','#9ff4dd','#2089a6','#155072','#0d283f'],
    ['#eca047','#ffea99','#e07c40','#9a4235','#45263c'],
    ['#7a2650','#fd866e','#b64255','#512a58','#271942']
  ];
  let seed=Number(g.id);
  function rand(n){seed=(seed*16807)%2147483647;return Math.floor(seed/2147483647*n)}
  const color=palettes[(g.rank<8?g.rank:seed)%palettes.length];
  const id='sky'+String(g.id).replace(/[^0-9]/g,'')+(opened===g.id?'detail':'');
  let svg='<svg viewBox="0 0 138 65" preserveAspectRatio="none" aria-hidden="true" shape-rendering="crispEdges"><defs><linearGradient id="'+id+'" x2="0" y2="1"><stop stop-color="'+color[0]+'"/><stop offset="1" stop-color="'+color[1]+'"/></linearGradient></defs><path fill="url(#'+id+')" d="M0 0h138v65H0z"/>';
  const x=rand(85)+25,y=15+rand(17);
  svg+='<circle fill="#fff5da" opacity=".87" cx="'+x+'" cy="'+y+'" r="10"/>';
  for(let i=0;i<28;i++)svg+='<path fill="#fff" opacity=".63" d="M'+rand(138)+' '+rand(30)+'h'+(i%6?1:6)+'v1h-'+(i%6?1:6)+'z"/>';
  for(let i=0;i<3;i++){
    let d='M0 65';
    for(let j=0;j<140;j+=2)d+='H'+j+'V'+Math.round(35+i*10+Math.sin(j*.09+i)*7-Math.abs(70-j)*.16+rand(4));
    svg+='<path fill="'+color[2+i]+'" d="'+d+'V65Z"/>';
  }
  for(let i=0;i<26;i++){
    const a=rand(138),b=58-rand(14)-Math.round(Math.abs(a-69)*.16);
    svg+='<path fill="'+color[4]+'" d="M'+a+' '+b+'l-3 9h2l-4 9h4v16h2V'+(b+18)+'h4l-4-9h2Z"/>';
  }
  return svg+'</svg>';
}
function cover(g) {
  return '<div class="cover">'+landscape(g)+'<img loading="lazy" alt="" referrerpolicy="no-referrer" src="https://shared.steamstatic.com/store_item_assets/steam/apps/'+encodeURIComponent(g.id)+'/header.jpg"></div>';
}
document.addEventListener('load',e=>{if(e.target.tagName==='IMG')e.target.classList.add('loaded')},true);
function heart(g){
  return '<button class="favorite" aria-pressed="'+favorites.has(g.id)+'" aria-label="Save '+escapeHTML(g.name)+'" data-fav="'+escapeHTML(g.id)+'">'+icon('heart')+'</button>';
}
function card(g){
  const title=escapeHTML(g.name);
  return '<article>'+cover(g)+'<div class="title"><button class="open" data-game="'+escapeHTML(g.id)+'" title="'+title+'">'+title+'</button>'+heart(g)+'</div><div class="rows">'+row('steam',g.steam)+row('switch',g.switch[0]?.[1])+'</div></article>';
}
function matchResults(){
  const q=norm($('search').value), words=q.split(' '),sort=$('sort').value;
  const selected=[...filters];
  const results=games.filter(g=>(!savedOnly||favorites.has(g.id))&&(!saleOnly||saving(g)>0)&&
      selected.every(t=>g.tags.includes(t))&&words.every(w=>g.text.includes(w)));
  const score=g=>!q?0:g.id===q?-1:g.key===q?0:g.key.startsWith(q)?1:g.key.includes(q)?2:3;
  const cost=g=>(sort==='steam'?g.steam:g.switch[0]?.[1])?.[1]??Infinity;
  return results.sort((a,b)=>{
    let order=0;
    if(sort==='featured')order=score(a)-score(b)||a.rank-b.rank;
    if(sort==='saving')order=saving(b)-saving(a);
    if(sort==='steam'||sort==='switch')order=cost(a)-cost(b);
    return order||byName.compare(a.name,b.name);
  });
}
function press(id,state){$(id).setAttribute('aria-pressed',String(state))}
function render(resetPage=false){
  if(resetPage)page=1;
  const results=matchResults(), count=results.length, last=Math.ceil(count/size);
  page=Math.max(1,Math.min(page,last));
  $('savedCount').textContent=favorites.size;
  $('sort').style.width=['steam','switch','saving'].includes($('sort').value)?'164px':'';
  press('library',!savedOnly);press('saved',savedOnly);press('sale',saleOnly);
  document.querySelector('h1').textContent=savedOnly?'Saved games':'Game library';
  $('clear').hidden=!$('search').value;
  document.querySelector('kbd').hidden=!$('clear').hidden;
  $('count').textContent=count.toLocaleString('en-US')+(count===1?' game':' games');
  $('tags').querySelector('span').textContent=filters.size?'Tags ('+filters.size+')':'Tags';
  $('filters').innerHTML=[...filters].map(t=>'<button class="chip" data-tag="'+escapeHTML(t)+'">'+escapeHTML(t)+icon('x')+'</button>').join('');
  // Compute the next choices before paginating. Checked tags stay removable at zero.
  tagCounts=new Map([...filters].map(t=>[t,0]));
  let tagged=0;
  for(const game of results){
    if(game.tags.length)tagged++;
    for(const t of game.tags)tagCounts.set(t,(tagCounts.get(t)||0)+1);
  }
  $('coverage').textContent=tagged.toLocaleString('en-US')+' of '+count.toLocaleString('en-US')+
    ' games tagged. Match all selected.';
  if(!$('tagMenu').hidden)showOptions();
  $('results').innerHTML=results.slice((page-1)*size,page*size).map(card).join('');
  const emptySaved=savedOnly&&!favorites.size;
  $('empty').hidden=!!count;
  $('empty').querySelector('h2').textContent=emptySaved?'No saved games yet':'No games found';
  $('empty').querySelector('p').textContent=emptySaved?'Choose the heart on a game to save it here.':'Try a different title, app ID or filter.';
  $('reset').textContent=emptySaved?'Browse games':'Reset filters';
  let pages='';
  if(last>1){
    const btn=(i,label)=>'<button data-page="'+i+'" aria-label="Page '+i+'" '+(i===page?'aria-current="page"':'')+'>'+label+'</button>';
    if(page>1)pages+=btn(page-1,icon('prev'));
    for(let i=1;i<=last;i++){
      if(i===1||i===last||Math.abs(page-i)<=1)pages+=btn(i,i);
      else if(i===page-2||i===page+2)pages+='<span>…</span>';
    }
    if(page<last)pages+=btn(page+1,icon('next'));
  }
  $('pages').innerHTML=pages;
}
function detail(g){
  opened=g.id;
  function store(label,p,url){
    const time=p?.[2]?'<p>Checked '+new Date(p[2]*1000).toLocaleString()+
      (discount(p)&&p[3]?' · Sale ends '+new Date(p[3]*1000).toLocaleString():'')+'</p>':'';
    return row(label,p)+'<a class="link" href="'+url+'" target="_blank" rel="noopener noreferrer">View on '+(label==='steam'?'Steam':'Nintendo eShop')+icon('external')+'</a>'+time;
  }
  $('details').innerHTML=cover(g)+'<div class="detailbody"><div class="detailtitle"><h2 id="gameName">'+escapeHTML(g.name)+'</h2>'+heart(g)+'</div>'+
    '<p>Steam app ID '+escapeHTML(g.id)+'</p>'+store('steam',g.steam,'https://store.steampowered.com/app/'+encodeURIComponent(g.id)+'/')+
    g.switch.map(([slug,p])=>(g.switch.length>1?'<p>'+escapeHTML(slug)+'</p>':'')+store('switch',p,'https://www.nintendo.com/us/store/products/'+encodeURIComponent(slug)+'/')).join('')+
    (g.switch.length?'':'<p>No Switch listing in the catalog.</p>')+
    '<div class="tagline">'+g.tags.map(t=>'<button class="chip" data-tag="'+escapeHTML(t)+'">'+escapeHTML(t)+'</button>').join('')+'</div></div>';
  if(!$('info').open)$('info').showModal();
}
function showOptions(){
  const term=norm($('tagSearch').value);
  const focused=$('options').contains(document.activeElement)?document.activeElement.value:null;
  const options=[...tagCounts.keys()].filter(t=>norm(t).includes(term))
      .sort((a,b)=>Number(filters.has(b))-Number(filters.has(a))||byName.compare(a,b));
  $('options').innerHTML=options.map(t=>
    '<label><input type="checkbox" value="'+escapeHTML(t)+'" '+(filters.has(t)?'checked':'')+'>'+
    escapeHTML(t)+'<span>'+tagCounts.get(t).toLocaleString('en-US')+'</span></label>').join('')||
    (term?'No matching tags':'No tags for these games');
  if(focused)[...$('options').querySelectorAll('input')].find(el=>el.value===focused)?.focus();
}
function menu(open){
  $('tagMenu').hidden=!open;
  $('tags').setAttribute('aria-expanded',String(open));
  if(open){$('tagSearch').value='';showOptions();$('options').scrollTop=0;$('tagSearch').focus()}
}
function reset(){
  filters.clear();saleOnly=false;$('search').value='';$('sort').value='featured';render(true);
}
$('reset').onclick=()=>{if(!favorites.size)savedOnly=false;reset()};
document.querySelector('.brand').onclick=e=>{e.preventDefault();savedOnly=false;reset()};
$('library').onclick=()=>{savedOnly=false;reset()};
$('saved').onclick=()=>{savedOnly=true;reset()};
$('sale').onclick=()=>{saleOnly=!saleOnly;render(true)};
$('tags').onclick=()=>menu($('tagMenu').hidden);
$('tagSearch').oninput=showOptions;
$('options').onchange=e=>{
  const t=e.target.value;
  if(e.target.checked)filters.add(t);else filters.delete(t);
  $('tagSearch').value='';
  render(true);
  $('options').scrollTop=0;
};
$('sort').onchange=()=>render(true);
$('search').oninput=()=>render(true);
$('clear').onclick=()=>{$('search').value='';$('search').focus();render(true)};
$('grid').onclick=$('list').onclick=e=>{
  const list=e.currentTarget.id==='list';
  $('results').classList.toggle('list',list);press('list',list);press('grid',!list);
};
$('close').onclick=()=>$('info').close();
$('info').onclose=()=>{opened=null};
$('info').onclick=e=>{if(e.target===$('info'))$('info').close()};
document.addEventListener('click',e=>{
  if(!e.target.closest('.tags'))menu(false);
  const b=e.target.closest('button');
  if(!b)return;
  const {game,fav,tag,page:target}=b.dataset;
  if(game)detail(byID.get(game));
  if(fav){
    if(favorites.has(fav))favorites.delete(fav);else favorites.add(fav);
    try {localStorage.setItem('game-shelf-saved',JSON.stringify([...favorites]))}catch{}
    if($('info').open)b.setAttribute('aria-pressed',String(favorites.has(fav)));
    render();
  }
  if(tag){
    if($('info').open){
      $('info').close();savedOnly=false;reset();filters.add(tag);
    }else filters.delete(tag);
    render(true);
  }
  if(target){
    page=Number(target);render();
    document.querySelector('.toolbar').scrollIntoView({block:'start'});
  }
});
document.addEventListener('keydown',e=>{
  if($('info').open)return;
  if(e.key==='Escape'&&!$('tagMenu').hidden){menu(false);$('tags').focus()}
  if(e.key==='/'&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&e.target.tagName!=='INPUT'){
    e.preventDefault();menu(false);$('search').focus();
  }
});
prepare(JSON.parse($('data').textContent));render();
async function refresh(){
  if(document.hidden)return;
  try {
    const r=await fetch('/catalog.json',{cache:'no-store'});
    if(!r.ok)throw Error();
    prepare(await r.json());render();
    if(opened&&byID.has(opened))detail(byID.get(opened));
  }catch{$('updated').textContent='Refresh failed · Showing previously loaded data'}
}
if(location.protocol==='http:'||location.protocol==='https:')setInterval(refresh,60000);
