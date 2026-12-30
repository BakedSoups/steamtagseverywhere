"use strict";
const $ = id => document.getElementById(id);
const snapshot=document.documentElement.dataset.mode==='snapshot';
const hosted=document.documentElement.dataset.mode==='hosted';
let steamMode=false, steamGames=null, switchGames=JSON.parse($('data').textContent);
$('download').hidden=snapshot;
function icon(name) {
  return '<svg aria-hidden="true" class="ico" viewBox="0 0 16 16"><use href="#bi-'+name+'"></use></svg>';
}
document.querySelectorAll('[data-icon]').forEach(el=>el.outerHTML=icon(el.dataset.icon));
function escapeHTML(s){
  return String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
}
// Each tag can be included, excluded, or absent from the map.
const filters=new Map();
const featured=['413150','1145360','367520','504230','2379780','1868140','268910','588650','632470','646570','105600','391540','1313140','620','553420','1055540','972660','1030300','261570','292030'];
const steamFeatured=['730','1245620','1086940','1091500','570','440','413150','1174180','105600','1145360','620','367520','292030','646570','2379780','1054490'];
const byName = new Intl.Collator('en',{sensitivity:'base',numeric:true});
const norm=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/['’]/g,'').replace(/[^\p{L}\p{N}+]+/gu,' ').trim();
let games, byID, tagCounts, results, page=1, opened=null;
const size=24;
function prepare(records) {
  games=records;
  byID=new Map();
  const picks=steamMode?steamFeatured:featured;
  let checked=0;
  for(const g of games){
    g.key??=norm(g.name);
    g.text??=steamMode?g.key+' '+g.id:norm([g.name,...g.names,...g.slugs,g.id].join(' '));
    g.rank=picks.indexOf(g.id);
    if(g.rank<0)g.rank=picks.length;
    // Weight sentiment strongly and give each additional review diminishing influence.
    const r=g.reviews;
    g.relevance=r?.count ? (r.positive/100)**2 * Math.log1p(r.count) : -1;
    byID.set(g.id,g);
    if(steamMode)checked=Math.max(checked,g.offer?.[2]||0);
    else checked=Math.max(checked,...g.switch.map(s=>s[1]?.[2]||0));
  }
  $('updated').textContent=(snapshot?'Snapshot · ':'')+(checked?'Last price check '+new Date(checked*1000).toLocaleString([], {month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}):'No prices checked');
}
async function loadSteam(){
  const embedded=$('steamData').textContent;
  let stream;
  if(embedded){
    const bytes=Uint8Array.fromBase64?Uint8Array.fromBase64(embedded):Uint8Array.from(atob(embedded),c=>c.charCodeAt(0));
    stream=new Blob([bytes]).stream();
  }else{
    const response=await fetch('steam.json.gz');
    if(!response.ok)throw Error('Steam catalog missing');
    stream=response.body;
  }
  const {checked,tags,games:rows}=await new Response(stream.pipeThrough(new DecompressionStream('gzip'))).json();
  if(!rows.length)throw Error('Empty Steam catalog');
  const records=rows.map(([id,name,ids,price,r,screenshots])=>({
    id:String(id),name,tags:ids.map(id=>tags[id]).filter(Boolean),screenshots,
    reviews:r?{count:r[0],positive:r[1],label:r[2]}:null,
    offer:price?[price[0],price[1],checked,price[2]]:null,
  }));
  // Compute alphabetical order once for the larger Steam catalog.
  records.sort((a,b)=>byName.compare(a.name,b.name));
  records.forEach((g,i)=>g.order=i);
  return records;
}
async function changeStore(steam){
  const toggle=$('storeToggle'),status=$('storeStatus');
  if(toggle.disabled||steamMode===steam)return;
  status.hidden=true;
  if(steam&&!steamGames){
    toggle.disabled=true;
    status.hidden=false;
    status.textContent='Loading Steam games…';
    try{
      steamGames=await loadSteam();
    }catch{
      status.textContent='Could not load the Steam catalog. Click the blue tag to retry.';
      return;
    }finally{toggle.disabled=false}
  }
  status.hidden=true;
  steamMode=steam;
  const store=steam?'Steam':'Switch';
  toggle.title=steam?'Browse Switch games':'Browse Steam games';
  toggle.setAttribute('aria-label',toggle.title);
  press('storeToggle',steam);
  $('modeTitle').textContent=steam?'Steam':'Catalog';
  $('switchMatch').hidden=$('matchFrom').hidden=steam;
  $('saleLabel').textContent=store+' discount';
  $('sale').setAttribute('aria-label','Minimum '+store+' discount');
  $('priceSort').textContent='Lowest '+store+' price';
  prepare(steam?steamGames:switchGames);
  render(true);
}
$('storeToggle').onclick=()=>changeStore(!steamMode);
function money(value){return value===0?'Free':'$'+(value/100).toFixed(2)}
function discount(p){
  if(p?.[1]==null||!p[0]||p[1]>=p[0])return 0;
  return Math.max(1,Math.round((1-p[1]/p[0])*100));
}
function switchPrice(g,minDiscount,sort){
  // Listings arrive cheapest first. Show the qualifying offer used for sorting.
  if(g.switch.length<2)return g.switch[0]?.[1];
  const offers=g.switch.map(s=>s[1]).filter(p=>discount(p)>=minDiscount);
  if(sort==='saving')offers.sort((a,b)=>discount(b)-discount(a));
  return offers[0];
}
function row(p){
  const sale=discount(p);
  let value;
  if(p?.[1]!=null){
    value=money(p[1])+(sale?'<del>'+money(p[0])+'</del><span class="discount">−'+sale+'%</span>':'');
  }else if(p?.[0]!=null){
    value=money(p[0])+'<span class="na">Base</span>';
  }else value='<span class="na">Price unavailable</span>';
  const store=steamMode?'Steam':'Nintendo Switch';
  return '<div class="row" title="'+store+'"><span class="sr-only">'+store+' price </span>'+icon(steamMode?'steam':'nintendo-switch')+'<span class="price">'+value+'</span></div>';
}
function cover(g) {
  return '<div class="cover"><img loading="lazy" alt="" referrerpolicy="no-referrer" src="https://shared.steamstatic.com/store_item_assets/steam/apps/'+encodeURIComponent(g.id)+'/header.jpg"></div>';
}
document.addEventListener('error',e=>{
  if(e.target.matches?.('.cover img'))e.target.hidden=true;
},true);
function screenshotURL(path,thumbnail=false){
  const file=thumbnail?path.replace(/\.jpg$/,'.600x338.jpg'):path;
  return 'https://shared.steamstatic.com/store_item_assets/'+file;
}
function galleryStrip(node,g){
  const images=g.screenshots||[];
  const key=images.join('|');
  let strip=node.querySelector('.shots');
  if(strip?.dataset.paths===key)return;
  if(!strip){
    strip=document.createElement('div');
    strip.className='shots';
    node.querySelector('.cover').after(strip);
  }
  strip.dataset.paths=key;
  strip.innerHTML=images.map((path,i)=>
    '<button data-shot="'+i+'" aria-label="Enlarge '+escapeHTML(g.name)+' screenshot '+(i+1)+'">'+
    '<img alt="" loading="lazy" referrerpolicy="no-referrer" src="'+escapeHTML(screenshotURL(path,true))+'"></button>'
  ).join('')||'<span class="na">No Steam screenshots available</span>';
  strip.querySelectorAll('img').forEach((img,i)=>{
    img.onerror=()=>{
      img.onerror=()=>{img.parentNode.textContent='Screenshot unavailable'};
      img.src=screenshotURL(images[i]);
    };
  });
}
let shotGame,shotNumber;
function showShot(game,index){
  const count=game.screenshots.length;
  shotGame=game;
  shotNumber=(index+count)%count;
  $('shotTitle').textContent=game.name;
  $('shotIndex').textContent=(shotNumber+1)+' / '+count;
  $('previousShot').hidden=$('nextShot').hidden=count<2;
  $('shotError').hidden=true;
  $('fullShot').hidden=false;
  $('fullShot').alt=game.name+' screenshot '+(shotNumber+1);
  $('fullShot').src=screenshotURL(game.screenshots[shotNumber]);
  if(!$('viewer').open)$('viewer').showModal();
}
$('fullShot').onerror=()=>{$('fullShot').hidden=true;$('shotError').hidden=false};
$('previousShot').onclick=()=>showShot(shotGame,shotNumber-1);
$('nextShot').onclick=()=>showShot(shotGame,shotNumber+1);
$('closeShot').onclick=()=>$('viewer').close();
$('viewer').onclick=e=>{if(e.target===$('viewer'))$('viewer').close()};
function reviewRow(g,full=false){
  const r=g.reviews;
  let value=r?'No reviews yet':'Reviews unavailable';
  if(r?.count){
    const rating=r.label && (r.source||r.count>=10)?escapeHTML(r.label):'';
    const count=r.count.toLocaleString('en-US')+(r.count===1?' review':' reviews');
    const tone=r.positive>=70?'positive':r.positive>=40?'mixed':'negative';
    value='<span class="rating '+tone+'"><strong>'+r.positive+'%</strong> positive</span> <span>'+count+'</span>';
    if(full && rating)value+=' <span class="reviewLabel">'+rating+'</span>';
  }
  return '<div class="reviews" title="'+escapeHTML(r?.label || 'Steam reviews')+'">'+icon('steam')+
    '<span class="sr-only">Steam reviews · </span>'+value+'</div>';
}
function tagList(g,full=false){
  const tags=full?g.tags:g.tags.slice(0,3);
  return '<div class="tagline" role="group" aria-label="Steam tags">'+(tags.map(t=>
    '<button class="chip" aria-pressed="'+(filters.get(t)==='include')+'" data-tag="'+escapeHTML(t)+'">'+escapeHTML(t)+'</button>'
  ).join('')||'<span class="na">No Steam tags</span>')+'</div>';
}
// Keep whole tags on one line in cards. The details dialog always shows every tag.
const tagWidths=new ResizeObserver(entries=>{
  for(const {target} of entries)for(const chip of target.children)chip.hidden=false;
  const overflow=[];
  for(const {target} of entries){
    const right=target.getBoundingClientRect().right;
    for(const chip of target.children){
      if(chip.getBoundingClientRect().right>right+0.5)overflow.push(chip);
    }
  }
  for(const chip of overflow)chip.hidden=true;
});
// Keep recent covers mounted on their cards when filtering or switching back and forth.
const cards=new Map();
function card(g){
  const title=escapeHTML(g.name);
  const body='<div class="title"><button class="open" data-game="'+escapeHTML(g.id)+'" title="'+title+'">'+title+'</button>'+
    reviewRow(g)+'</div><div class="rows">'+row(g.offer)+tagList(g)+'</div>';
  let entry=cards.get(g.id);
  if(!entry){
    const node=document.createElement('article');
    node.className='card';
    node.innerHTML=cover(g);
    entry={node};
  }
  if(entry.body!==body){
    const node=entry.node;
    if(entry.body){
      tagWidths.unobserve(node.querySelector('.tagline'));
      node.querySelector('.title').remove();
      node.querySelector('.rows').remove();
    }
    node.insertAdjacentHTML('beforeend',body);
    entry.body=body;
  }
  if($('results').classList.contains('gallery'))galleryStrip(entry.node,g);
  cards.delete(g.id);
  cards.set(g.id,entry);
  return entry.node;
}
function renderCards(visible){
  const grid=$('results');
  const next=visible.map(card);
  for(const node of [...grid.children]){
    if(!next.includes(node)){
      tagWidths.unobserve(node.querySelector('.tagline'));
      node.remove();
    }
  }
  next.forEach((node,i)=>{
    if(grid.children[i]!==node)grid.insertBefore(node,grid.children[i]||null);
    tagWidths.observe(node.querySelector('.tagline'));
  });
  // Limit retained DOM and images to three pages, including the current one.
  while(cards.size>size*3)cards.delete(cards.keys().next().value);
}
function matchResults(){
  const q=norm($('search').value), words=q.split(' '),sort=$('sort').value;
  const selected=[...filters], minDiscount=Number($('sale').value), minReviews=Number($('minReviews').value);
  const min=$('minCount').valueAsNumber, max=$('maxCount').valueAsNumber;
  const invalid=!$('minCount').validity.valid || !$('maxCount').validity.valid;
  $('emptyReason').textContent=invalid?'Enter whole review counts of zero or more.':
    min>max?'The minimum review count must be at or below the maximum.':'Try a different title, app ID or filter.';
  $('niche').hidden=invalid || min>max || !(max<200);
  if(invalid || min>max)return [];
  const results=games.filter(g=>{
    if(!Number.isNaN(min) || !Number.isNaN(max)){
      if(!g.reviews || g.reviews.count<min || g.reviews.count>max)return false;
    }
    if(minReviews && (!g.reviews?.count || g.reviews.positive<minReviews))return false;
    if(!steamMode)g.offer=switchPrice(g,minDiscount,sort);
    return discount(g.offer)>=minDiscount &&
      selected.every(([tag,mode])=>g.tags.includes(tag)===(mode==='include')) &&
      words.every(w=>g.text.includes(w));
  });
  const score=g=>!q?0:g.id===q?-1:g.key===q?0:g.key.startsWith(q)?1:g.key.includes(q)?2:3;
  const cost=g=>g.offer?.[1]??Infinity;
  return results.sort((a,b)=>{
    let order=0;
    if(sort==='featured')order=score(a)-score(b)||a.rank-b.rank;
    if(sort==='relevance')order=b.relevance-a.relevance;
    if(sort==='saving')order=discount(b.offer)-discount(a.offer);
    if(sort==='price')order=cost(a)-cost(b);
    return order||(steamMode?a.order-b.order:byName.compare(a.name,b.name));
  });
}
function press(id,state){$(id).setAttribute('aria-pressed',String(state))}
function updateRange(input,output,unit,empty){
  const value=Number(input.value);
  output.value=value?value+'%'+(value<100?'+':''): 'Any';
  input.setAttribute('aria-valuetext',value?'At least '+value+'% '+unit:empty);
  input.style.setProperty('--score',value+'%');
}
function updateSliders(){
  updateRange($('sale'),$('saleValue'),'off','All prices');
  updateRange($('minReviews'),$('reviewValue'),'positive','Any rating');
}
let sliderTimer;
function render(resetPage=false){
  clearTimeout(sliderTimer);
  sliderTimer=null;
  if(resetPage)page=1;
  results=matchResults();
  const count=results.length, last=Math.ceil(count/size);
  page=Math.max(1,Math.min(page,last));
  updateSliders();
  $('clear').hidden=!$('search').value;
  document.querySelector('kbd').hidden=!$('clear').hidden;
  $('count').textContent=count.toLocaleString('en-US')+(count===1?' Steam game':' Steam games')+(steamMode?'':' matching');
  $('tags').querySelector('span').textContent=filters.size?'Tags ('+filters.size+')':'Tags';
  $('clearTags').disabled=!filters.size;
  $('filters').innerHTML=[...filters].map(([tag,mode])=>{
    const label=(mode==='exclude'?'Without ':'')+escapeHTML(tag);
    return '<button class="chip '+mode+'" data-tag="'+escapeHTML(tag)+'" data-mode="remove" aria-label="Remove filter '+label+'">'+label+icon('x-lg')+'</button>';
  }).join('');
  tagCounts=null;
  if(!$('tagMenu').hidden)showOptions();
  renderCards(results.slice((page-1)*size,page*size));
  $('empty').hidden=!!count;
  let pages='';
  if(last>1){
    const btn=(i,label)=>'<button data-page="'+i+'" aria-label="Page '+i+'" '+(i===page?'aria-current="page"':'')+'>'+label+'</button>';
    if(page>1)pages+=btn(page-1,icon('chevron-left'));
    for(let i=1;i<=last;i++){
      if(i===1||i===last||Math.abs(page-i)<=1)pages+=btn(i,i);
      else if(i===page-2||i===page+2)pages+='<span>…</span>';
    }
    if(page<last)pages+=btn(page+1,icon('chevron-right'));
  }
  $('pages').innerHTML=pages;
}
function detail(g){
  opened=g.id;
  const id=encodeURIComponent(g.reviews?.appId||g.id);
  const reviewsUrl=g.reviews?.source||!g.reviews
    ?'https://steamcommunity.com/app/'+id+'/reviews/'
    :'https://store.steampowered.com/app/'+id+'/#app_reviews_hash';
  function store([slug,p]){
    const time=p?.[2]?'<p>Checked '+new Date(p[2]*1000).toLocaleString()+
      (discount(p)&&p[3]?' · Sale ends '+new Date(p[3]*1000).toLocaleString():'')+'</p>':'';
    const url=steamMode?'https://store.steampowered.com/app/'+encodeURIComponent(g.id)+'/':
      'https://www.nintendo.com/us/store/products/'+encodeURIComponent(slug)+'/';
    return (g.switch?.length>1?'<p>'+escapeHTML(slug)+'</p>':'')+row(p)+
      '<a class="btn btn-secondary link" href="'+url+'" target="_blank" rel="noopener noreferrer">View on '+
      (steamMode?'Steam':'Nintendo eShop')+icon('box-arrow-up-right')+'</a>'+time;
  }
  $('details').innerHTML=cover(g)+'<div class="detailbody"><h2 id="gameName">'+escapeHTML(g.name)+'</h2>'+
    '<p>Steam app ID '+escapeHTML(g.id)+(g.reviews?.appId?' · Reviews from app '+escapeHTML(g.reviews.appId):'')+'</p>'+reviewRow(g,true)+
    '<a class="btn btn-secondary link" href="'+reviewsUrl+'" target="_blank" rel="noopener noreferrer">Read Steam reviews'+icon('box-arrow-up-right')+'</a>'+
    (steamMode?store([g.id,g.offer]):g.switch.map(store).join('')||'<p>No Switch listing in the catalog.</p>')+
    '<h3>Steam tags</h3>'+tagList(g,true)+'</div>';
  if(!$('info').open)$('info').showModal();
}
function showOptions(){
  if(!tagCounts){
    tagCounts=new Map([...filters.keys()].map(t=>[t,0]));
    for(const game of results){
      for(const t of game.tags)tagCounts.set(t,(tagCounts.get(t)||0)+1);
    }
  }
  const term=norm($('tagSearch').value);
  const focused=$('options').contains(document.activeElement)?document.activeElement.dataset:null;
  const options=[...tagCounts.keys()].filter(t=>norm(t).includes(term))
      .sort((a,b)=>Number(filters.has(b))-Number(filters.has(a))||byName.compare(a,b));
  $('options').innerHTML=options.map(tag=>{
    const name=escapeHTML(tag), active=filters.get(tag);
    const count=active==='exclude'?'':tagCounts.get(tag).toLocaleString('en-US');
    const toggle=(mode,label)=>'<button class="btn btn-sm btn-outline-'+(mode==='include'?'primary':'danger')+
      (active===mode?' active':'')+'" data-tag="'+name+'" data-mode="'+mode+
      '" aria-label="'+label+' '+name+'" aria-pressed="'+(active===mode)+'">'+label+'</button>';
    return '<div class="tagOption"><span>'+name+'</span><small>'+count+'</small>'+
      toggle('include','Include')+toggle('exclude','Exclude')+'</div>';
  }).join('')||
    (term?'No matching tags':'No tags for these games');
  if(focused)[...$('options').querySelectorAll('button')].find(el=>
    el.dataset.tag===focused.tag && el.dataset.mode===focused.mode)?.focus();
}
function menu(open){
  $('tagMenu').hidden=!open;
  $('tags').setAttribute('aria-expanded',String(open));
  if(open){$('tagSearch').value='';showOptions();$('options').scrollTop=0;$('tagSearch').focus()}
}
function reset(){
  filters.clear();$('sale').value='0';$('minReviews').value='0';
  $('minCount').value=$('maxCount').value='';
  $('search').value='';$('sort').value='featured';render(true);
}
$('reset').onclick=reset;
$('home').onclick=e=>{e.preventDefault();reset()};
const metrics=document.querySelector('.metrics');
metrics.oninput=e=>{
  if(e.target.type!=='range' || !e.target.matches(':active'))return render(true);
  updateSliders();
  clearTimeout(sliderTimer);
  sliderTimer=setTimeout(()=>render(true),100);
};
metrics.onchange=()=>{if(sliderTimer)render(true)};
$('tags').onclick=()=>menu($('tagMenu').hidden);
$('tagSearch').oninput=showOptions;
$('clearTags').onclick=()=>{
  filters.clear();
  $('tagSearch').value='';
  render(true);
  $('options').scrollTop=0;
  $('tagSearch').focus();
};
$('sort').onchange=()=>render(true);
$('search').oninput=()=>render(true);
$('clear').onclick=()=>{$('search').value='';$('search').focus();render(true)};
const layouts=['grid','list','gallery'];
for(const layout of layouts){
  $(layout).onclick=()=>{
    for(const id of layouts)press(id,id===layout);
    $('results').className=layout;
    if(layout==='gallery'){
      for(const node of $('results').children)galleryStrip(node,byID.get(node.querySelector('.open').dataset.game));
    }
  };
}
$('close').onclick=()=>$('info').close();
$('info').onclose=()=>{opened=null};
$('info').onclick=e=>{if(e.target===$('info'))$('info').close()};
document.addEventListener('click',e=>{
  if(!e.target.closest('.tags'))menu(false);
  const b=e.target.closest('button');
  if(!b)return;
  const {game,tag,mode='include',page:target}=b.dataset;
  if(b.dataset.shot!==undefined){
    const id=b.closest('article').querySelector('.open').dataset.game;
    showShot(byID.get(id),Number(b.dataset.shot));
  }
  if(game)detail(byID.get(game));
  if(tag){
    if($('info').open)$('info').close();
    if(mode==='remove'||filters.get(tag)===mode)filters.delete(tag);
    else filters.set(tag,mode);
    $('tagSearch').value='';
    render(true);
  }
  if(target){
    page=Number(target);render();
    document.querySelector('.toolbar').scrollIntoView({block:'start'});
  }
});
document.addEventListener('keydown',e=>{
  if($('viewer').open){
    if(e.key==='ArrowLeft')$('previousShot').click();
    if(e.key==='ArrowRight')$('nextShot').click();
    return;
  }
  if($('info').open)return;
  if(e.key==='Escape'&&!$('tagMenu').hidden){menu(false);$('tags').focus()}
  if(e.key==='/'&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&e.target.tagName!=='INPUT'){
    e.preventDefault();menu(false);$('search').focus();
  }
});
prepare(switchGames);render();
if(location.hash==='#steam')changeStore(true);
async function refreshStars(){
  const link=document.querySelector('.github');
  const url='https://api.github.com/repos'+new URL(link.href).pathname;
  let count, cached=false;
  try {
    const response=await fetch(url,{credentials:'omit',referrerPolicy:'no-referrer'});
    if(!response.ok)throw Error();
    count=(await response.json()).stargazers_count;
    if(!Number.isSafeInteger(count)||count<0)throw Error();
    try { localStorage.setItem(url,String(count)); } catch {}
  } catch {
    try { count=Number.parseInt(localStorage.getItem(url),10); } catch { return; }
    if(!Number.isSafeInteger(count)||count<0)return;
    cached=true;
  }
  const label=count.toLocaleString('en-US');
  $('starCount').textContent=label;
  $('starCount').title=(cached?'Last known count · ':'')+label+(count===1?' GitHub star':' GitHub stars');
  link.setAttribute('aria-label','Star Steam Tags Everywhere on GitHub, '+$('starCount').title);
}
refreshStars();
setInterval(()=>{if(!document.hidden)refreshStars()},600000);
async function refresh(){
  if(document.hidden)return;
  try {
    const url=hosted?'https://raw.githubusercontent.com/BakedSoups/steamtagseverywhere/catalog-data/catalog.json':'/catalog.json';
    const r=await fetch(url,{credentials:'omit',cache:hosted?'default':'no-store'});
    // The hosted catalog can run entirely from the build until a feed is published.
    if(hosted && r.status===404)return;
    if(!r.ok)throw Error();
    const records=await r.json();
    if(!Array.isArray(records)||!records.length)throw Error();
    switchGames=records;
    if(steamMode)return;
    prepare(records);render();
    if(opened&&byID.has(opened))detail(byID.get(opened));
  }catch{if(!steamMode)$('updated').textContent='Refresh failed · Showing previously loaded data'}
}
if(hosted)refresh();
if(!snapshot)setInterval(refresh,hosted?900000:60000);
