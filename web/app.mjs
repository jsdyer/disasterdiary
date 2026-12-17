import {provinces, index, select, connections, csv, formatDays} from './model.mjs';

const $ = id => document.getElementById(id);
const num = value => value.toLocaleString('en-CA');
function element(tag, label, cls) {
  const el = document.createElement(tag);
  if (label !== undefined) el.textContent = label;
  if (cls) el.className = cls;
  return el;
}
function button(label, action) {
  const b = element('button',label);
  b.type = 'button';
  b.addEventListener('click',action);
  return b;
}
function focus(id) {
  $(id).focus({preventScroll:true});
  $(id).scrollIntoView({block:'start'});
}

async function load(path) {
  const response = await fetch(new URL(path, import.meta.url));
  if (!response.ok) throw new Error('Archive request failed');
  return response.json();
}

function start(events, config, status) {
  if (!Array.isArray(events) || events.length !== status.count ||
      new Set(events.map(e=>e.id)).size !== events.length) throw new Error('Archive incomplete');
  const rows = index(events, config.notes);
  const byID = new Map(rows.map(row=>[row.id,row]));
  const {pageSize,featured} = config;
  let results = [], decade = '', current = null, page = 0;
  const picks = new Map();
  const bars = new Map();

  function options(target, pairs) {
    for (const [code,name] of [...pairs].sort((a,b)=>a[1].localeCompare(b[1]))) {
      target.append(new Option(name,code));
    }
  }
  options($('type'),new Map(rows.map(r=>[r.type,r.label])));
  options($('region'),new Map(rows.flatMap(r=>r.provinces.map(p=>[p,provinces[p]]))));
  $('book').href = status.download;
  $('book').textContent = 'Download workbook (XLSX)';
  $('coverage').textContent = 'Workbook published '+status.published+' and retrieved '+status.retrieved+
    '. We checked '+num(status.sourceRows-status.continuations.length)+' unique events. '+
    num(status.count)+' Canadian natural disaster records are included.';

  function drawBars(bins) {
    const max = Math.max(1,...bins.map(([,n])=>n));
    for (const [year,n] of bins) {
      if (!bars.has(year)) {
        const b = button('',()=>{
          decade = decade === year ? '' : year;
          filter();
        });
        b.append(element('span','','value'),element('span','','bar'),element('span',year+'s','year'));
        $('bars').append(b);
        bars.set(year,b);
      }
      const b = bars.get(year);
      b.firstChild.textContent = num(n);
      const label = year+'–'+Math.min(+year+9,Number(status.lastStart.slice(0,4)))+' · '+num(n)+' records';
      b.setAttribute('aria-label',label);
      b.title = label;
      b.setAttribute('aria-pressed',String(decade===year));
      b.disabled = n === 0 && decade !== year;
      b.style.setProperty('--size', n ? Math.max(4,Math.round(55*n/max))+'px' : '0px');
    }
    $('all').setAttribute('aria-pressed',String(!decade));
  }

  function showEvent(row) {
    const {note} = row;
    $('stamp').textContent = formatDays(row)+'   /   #'+row.id;
    $('name').textContent = note.title || row.label;
    $('place').textContent = row.place;
    $('story').replaceChildren();
    const area = element('p',row.provinces.join(' · ')+(note.title ? '   /   '+row.label : ''),'tags');
    $('story').append(area);
    if (note.summary) $('story').append(element('p',note.summary));
    $('figures').replaceChildren();
    const fields = [['deaths','Deaths'],['injured','Injured / infected'],['evacuated','Evacuated'],['cost','Cost (CAD)']];
    for (const [key,label] of fields) {
      const box = element('div');
      const value = row[key] == null ? '—' : (key==='cost'?'$':'')+num(row[key]);
      box.append(element('dt',label),element('dd',value));
      $('figures').append(box);
    }
    $('basis').textContent = 'Whole event. A dash means no figure was supplied. '+
      (fields.some(([key])=>row[key]===0)?'A recorded zero can reflect a gap in reporting. ':'')+
      (row.cost!=null?'Costs are estimates in dollars of the time.':'');
    $('journey').replaceChildren();
    for (const [when,what] of note.timeline||[]) {
      const step = element('div',undefined,'step');
      step.append(element('b',when),element('span',what));
      $('journey').append(step);
    }
    $('related').replaceChildren();
    if (note.gauge) {
      const {station,peak,pairs,at} = note.gauge;
      const detail = element('div',undefined,'tide');
      detail.append(element('b',station+'  ·  '+at.slice(0,10)+'  '+at.slice(11,16)+' UTC'),
        element('p','Water reached '+peak+' m above the predicted tide. This was the largest difference at this gauge in '+pairs+' paired readings over 48 hours.'));
      $('related').append(detail);
    }
    for (const [label,url] of connections(row)) {
      const link = element('a',label+' ↗');
      link.href = url;
      $('related').append(link);
    }
    $('reference').href = 'https://cdd.publicsafety.gc.ca/dtpg-eng.aspx?cultureCode=en-Ca&dynamic=false&eventId='+
      row.id+'&eventTypes=%27'+row.type+'%27&normalizedCostYear=1';
    $('reference').textContent = 'Read the full account · CDD #'+row.id+' ↗';
    $('copied').textContent = '';
    $('link').hidden = true;
    for (const [id,pick] of picks) pick.setAttribute('aria-pressed',String(id===row.id));
  }

  function setCurrent(row, {scroll=false,save=false}={}) {
    current = row;
    for (const el of $('matches').children) el.setAttribute('aria-pressed',String(+el.dataset.id===row.id));
    showEvent(row);
    if (save) {
      const hash = '#event='+row.id;
      if (location.hash!==hash) history.pushState(null,'',hash);
      $('notice').hidden = true;
    }
    if (scroll) focus('entry');
  }

  function showPage(selection) {
    $('matches').replaceChildren();
    const offset = page*pageSize;
    for (const row of results.slice(offset,offset+pageSize)) {
      const b = button('',()=>setCurrent(row,{scroll:true,save:true}));
      b.dataset.id = row.id;
      b.append(element('small',formatDays(row)),element('strong',row.note.title||row.label),
        element('span',row.place));
      $('matches').append(b);
    }
    $('page').textContent = num(offset+1)+'–'+num(Math.min(offset+pageSize,results.length))+' of '+num(results.length);
    $('prev').disabled = !page;
    $('next').disabled = offset+pageSize>=results.length;
    setCurrent(selection||results[offset]);
  }

  function forgetHash() {
    if (location.hash.startsWith('#event=')) history.replaceState(null,'',location.pathname+location.search);
  }

  function filter(selection=null) {
    $('notice').hidden = true;
    if (!selection) forgetHash();
    const output = select(rows,{query:$('query').value,type:$('type').value,region:$('region').value,
      decade,sort:$('sort').value});
    results = output.results;
    drawBars(output.bins);
    $('count').textContent = num(results.length)+(results.length===1?' record':' records')+
      (decade?' · '+decade+'s':'');
    $('empty').hidden = results.length!==0;
    $('download').disabled = $('workspace').hidden = !results.length;
    page = Math.max(0,Math.floor(results.indexOf(selection)/pageSize));
    if (results.length) showPage(selection);
    else for (const pick of picks.values()) pick.setAttribute('aria-pressed','false');
  }

  function reset(selection) {
    for (const id of ['region','type','query']) $(id).value = '';
    $('sort').value = 'desc';
    decade = '';
    filter(selection);
  }
  function restore() {
    const id = new URLSearchParams(location.hash.slice(1)).get('event');
    const match = id && byID.get(+id);
    reset(match||byID.get(featured[0]));
    if (id && !match) {
      $('notice').hidden = false;
      $('notice').textContent = 'That event is unavailable in this edition. Showing a featured record instead.';
    } else if (match) focus('entry');
  }

  for (const id of featured) {
    const row = byID.get(id);
    const b = button(row.note.title,()=>{reset(row);setCurrent(row,{save:true,scroll:true});});
    $('picks').append(b);
    picks.set(id,b);
  }
  for (const id of ['query','type','region','sort']) $(id).addEventListener('input',()=>filter());
  $('all').onclick = ()=>{decade='';filter();};
  $('clear').onclick = $('reset').onclick = ()=>{forgetHash();reset(byID.get(featured[0]));$('query').focus();};
  function turn(amount) {
    forgetHash();
    page += amount;
    showPage();
    focus('results');
  }
  $('prev').onclick = ()=>turn(-1);
  $('next').onclick = ()=>turn(1);
  $('copy').onclick = async()=>{
    const url = new URL(location.pathname,location.origin);
    url.hash = 'event='+current.id;
    try {
      await navigator.clipboard.writeText(url.href);
      $('copied').textContent = 'Event link copied.';
    } catch {
      $('link').hidden = false;
      $('link').value = url.href;
      $('link').select();
      $('copied').textContent = 'Copy the selected link.';
    }
  };
  $('download').onclick = ()=>{
    const url = URL.createObjectURL(new Blob(['\uFEFF',csv(results)],{type:'text/csv;charset=utf-8'}));
    const link = element('a');
    link.href = url;
    link.download = 'disaster-diary-cdd-2022.csv';
    link.click();
    setTimeout(()=>URL.revokeObjectURL(url),30000);
  };
  window.addEventListener('hashchange',()=>{if (!location.hash || location.hash.startsWith('#event=')) restore();});
  $('archive').hidden = false;
  $('loading').hidden = true;
  restore();
}

try {
  start(...await Promise.all(['data/events.json','config.json','data-status.json'].map(load)));
} catch (error) {
  console.error(error);
  $('archive').hidden = true;
  $('loading').hidden = false;
  $('loading').textContent = 'The archive could not open. Reload or use the source workbook below.';
}
