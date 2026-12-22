"use strict";
const $ = id => document.getElementById(id);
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
const byName = new Intl.Collator('en',{sensitivity:'base',numeric:true});
const norm=s=>s.normalize('NFD').replace(/[\u0300-\u036f]/g,'').toLowerCase().replace(/['’]/g,'').replace(/[^\p{L}\p{N}+]+/gu,' ').trim();
let games, byID, tagCounts, page=1, opened=null;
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
    checked=Math.max(checked,...g.switch.map(s=>s[1]?.[2]||0));
  }
  $('updated').textContent=(location.protocol==='file:'?'Snapshot · ':'')+(checked?'Last price check '+new Date(checked*1000).toLocaleString([], {month:'short',day:'numeric',hour:'numeric',minute:'2-digit'}):'No prices checked');
}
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
    value=(sale?'<span class="discount">−'+sale+'%</span><del>'+money(p[0])+'</del>':'')+money(p[1]);
  }else if(p?.[0]!=null){
    value='<span class="na">Base</span>'+money(p[0]);
  }else value='<span class="na" title="Price unavailable">—</span>';
  return '<div class="row"><span class="left">'+icon('nintendo-switch')+'Switch</span><span class="price">'+value+'</span></div>';
}
function cover(g) {
  return '<div class="cover"><img loading="lazy" alt="" referrerpolicy="no-referrer" src="https://shared.steamstatic.com/store_item_assets/steam/apps/'+encodeURIComponent(g.id)+'/header.jpg"></div>';
}
document.addEventListener('load',e=>{if(e.target.tagName==='IMG')e.target.classList.add('loaded')},true);
function reviewRow(g,full=false){
  const r=g.reviews;
  let value=r?'No reviews yet':'Reviews unavailable';
  if(r?.count){
    const rating=r.label && (r.source||r.count>=10)?escapeHTML(r.label):'';
    const count=r.count.toLocaleString('en-US')+(r.count===1?' review':' reviews');
    const tone=r.positive>=70?'positive':r.positive>=40?'mixed':'negative';
    value='<span class="rating '+tone+'">'+r.positive+'% positive</span> · '+count;
    if(full && rating)value=rating+' · '+value;
  }
  return '<div class="reviews" title="'+escapeHTML(r?.label || 'Steam reviews')+'">'+icon('steam')+
    '<span><span class="sr-only">Steam reviews · </span>'+value+'</span></div>';
}
function tagList(g,full=false){
  const tags=full?g.tags:g.tags.slice(0,3);
  return '<div class="tagline" role="group" aria-label="Steam tags">'+(tags.map(t=>
    '<button class="chip" aria-pressed="'+(filters.get(t)==='include')+'" data-tag="'+escapeHTML(t)+'">'+escapeHTML(t)+'</button>'
  ).join('')||'<span class="na">No Steam tags</span>')+'</div>';
}
function card(g){
  const title=escapeHTML(g.name);
  return '<article class="card">'+cover(g)+'<div class="title"><button class="open" data-game="'+escapeHTML(g.id)+'" title="'+title+'">'+title+'</button>'+
    reviewRow(g)+'</div><div class="rows">'+row(g.offer)+tagList(g)+'</div></article>';
}
function matchResults(){
  const q=norm($('search').value), words=q.split(' '),sort=$('sort').value;
  const selected=[...filters], minDiscount=Number($('sale').value), minReviews=Number($('minReviews').value);
  const results=games.filter(g=>{
    if(minReviews && (!g.reviews?.count || g.reviews.positive<minReviews))return false;
    g.offer=switchPrice(g,minDiscount,sort);
    return discount(g.offer)>=minDiscount &&
      selected.every(([tag,mode])=>g.tags.includes(tag)===(mode==='include')) &&
      words.every(w=>g.text.includes(w));
  });
  const score=g=>!q?0:g.id===q?-1:g.key===q?0:g.key.startsWith(q)?1:g.key.includes(q)?2:3;
  const cost=g=>g.offer?.[1]??Infinity;
  return results.sort((a,b)=>{
    let order=0;
    if(sort==='featured')order=score(a)-score(b)||a.rank-b.rank;
    if(sort==='saving')order=discount(b.offer)-discount(a.offer);
    if(sort==='switch')order=cost(a)-cost(b);
    return order||byName.compare(a.name,b.name);
  });
}
function press(id,state){$(id).setAttribute('aria-pressed',String(state))}
function updateRange(input,output,unit,empty){
  const value=Number(input.value);
  output.value=value?value+'%'+(value<100?'+':''): 'Any';
  input.setAttribute('aria-valuetext',value?'At least '+value+'% '+unit:empty);
  input.style.setProperty('--score',value+'%');
}
function render(resetPage=false){
  if(resetPage)page=1;
  const results=matchResults(), count=results.length, last=Math.ceil(count/size);
  page=Math.max(1,Math.min(page,last));
  $('sort').style.width=['switch','saving'].includes($('sort').value)?'164px':'';
  updateRange($('sale'),$('saleValue'),'off','All prices');
  updateRange($('minReviews'),$('reviewValue'),'positive','Any rating');
  $('clear').hidden=!$('search').value;
  document.querySelector('kbd').hidden=!$('clear').hidden;
  $('count').textContent=count.toLocaleString('en-US')+(count===1?' Steam game matching':' Steam games matching');
  $('tags').querySelector('span').textContent=filters.size?'Tags ('+filters.size+')':'Tags';
  $('clearTags').disabled=!filters.size;
  $('filters').innerHTML=[...filters].map(([tag,mode])=>{
    const label=(mode==='exclude'?'Without ':'')+escapeHTML(tag);
    return '<button class="chip '+mode+'" data-tag="'+escapeHTML(tag)+'" data-mode="remove" aria-label="Remove filter '+label+'">'+label+icon('x-lg')+'</button>';
  }).join('');
  // Count before pagination and keep active filters available even at zero.
  tagCounts=new Map([...filters.keys()].map(t=>[t,0]));
  for(const game of results){
    for(const t of game.tags)tagCounts.set(t,(tagCounts.get(t)||0)+1);
  }
  if(!$('tagMenu').hidden)showOptions();
  $('results').innerHTML=results.slice((page-1)*size,page*size).map(card).join('');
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
    const url='https://www.nintendo.com/us/store/products/'+encodeURIComponent(slug)+'/';
    return (g.switch.length>1?'<p>'+escapeHTML(slug)+'</p>':'')+row(p)+
      '<a class="btn btn-secondary link" href="'+url+'" target="_blank" rel="noopener noreferrer">View on Nintendo eShop'+icon('box-arrow-up-right')+'</a>'+time;
  }
  $('details').innerHTML=cover(g)+'<div class="detailbody"><h2 id="gameName">'+escapeHTML(g.name)+'</h2>'+
    '<p>Steam app ID '+escapeHTML(g.id)+(g.reviews?.appId?' · Reviews from app '+escapeHTML(g.reviews.appId):'')+'</p>'+reviewRow(g,true)+
    '<a class="btn btn-secondary link" href="'+reviewsUrl+'" target="_blank" rel="noopener noreferrer">Read Steam reviews'+icon('box-arrow-up-right')+'</a>'+
    (g.switch.map(store).join('')||'<p>No Switch listing in the catalog.</p>')+
    '<h3>Steam tags</h3>'+tagList(g,true)+'</div>';
  if(!$('info').open)$('info').showModal();
}
function showOptions(){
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
  $('search').value='';$('sort').value='featured';render(true);
}
$('reset').onclick=reset;
document.querySelector('.brand').onclick=e=>{e.preventDefault();reset()};
$('sale').oninput=$('minReviews').oninput=()=>render(true);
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
  const {game,tag,mode='include',page:target}=b.dataset;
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
  if($('info').open)return;
  if(e.key==='Escape'&&!$('tagMenu').hidden){menu(false);$('tags').focus()}
  if(e.key==='/'&&!e.ctrlKey&&!e.metaKey&&!e.altKey&&e.target.tagName!=='INPUT'){
    e.preventDefault();menu(false);$('search').focus();
  }
});
prepare(JSON.parse($('data').textContent));render();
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
    const r=await fetch('/catalog.json',{cache:'no-store'});
    if(!r.ok)throw Error();
    prepare(await r.json());render();
    if(opened&&byID.has(opened))detail(byID.get(opened));
  }catch{$('updated').textContent='Refresh failed · Showing previously loaded data'}
}
if(location.protocol==='http:'||location.protocol==='https:')setInterval(refresh,60000);
