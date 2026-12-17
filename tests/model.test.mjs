import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import {connections, csv, formatDays, index, select} from '../web/model.mjs';

const data = path => JSON.parse(readFileSync(new URL('../web/'+path,import.meta.url),'utf-8'));
const events = data('data/events.json');
const config = data('config.json');
const rows = index(events,config.notes);
const event = id => rows.find(row=>row.id===id);

test('one multi-province record has one identity and one start decade',()=>{
  for (const region of ['NS','NL','QC','PE','NB','ON','']) {
    const {results,bins} = select(rows,{region,type:'HU',query:'Fiona',decade:'2020'});
    assert.deepEqual(results.map(r=>r.id),[1587]);
    assert.equal(bins.reduce((n,[,k])=>n+k,0),1);
  }
  assert.equal(select(rows,{region:'AB',query:'Fiona'}).results.length,0);
  assert.equal(select(rows,{type:'FL',decade:'1900'}).bins.reduce((n,[,k])=>n+k,0),344);
});

test('free search ignores accents and punctuation and combines with province and order',()=>{
  assert.ok(select(rows,{query:'Montreal 2022'}).results.some(r=>r.id===1586));
  assert.equal(select(rows,{query:'   1998 ice   storm ',region:'NB'}).results[0].id,277);
  assert.deepEqual(select(rows,{query:'does not exist'}).results,[]);
  assert.equal(select(rows,{sort:'asc'}).results[0].start,'1900-09-11');
  assert.equal(rows[0].start,'2022-12-22');
  assert.equal(select(rows,{query:'1941',type:'EP'}).results.some(e=>e.id===1384),true);
  assert.doesNotMatch(formatDays(event(1384)),/1914/);
});

test('a new note beyond the featured examples is searchable',()=>{
  const picked = event(1586);
  assert.ok(!config.featured.includes(picked.id));
  const entries = index(events,{...config.notes,[picked.id]:{title:'Rainfall example'}});
  assert.deepEqual(select(entries,{query:'rainfall example'}).results.map(r=>r.id),[1586]);
});

test('links honour storm IDs, matched water readings and original station days',()=>{
  for (const row of rows.filter(row=>row.note.storm)) {
    assert.equal(new URL(connections(row)[0][1]).hash,'#storm='+row.note.storm);
    assert.equal(row.note.storm.slice(0,4),row.start.slice(0,4));
  }
  assert.equal(connections(event(1434))[2][1],'https://coolcode.ca/stormtracks/events/dorian-2019/');
  assert.equal(connections(event(376))[0][1],'https://coolcode.ca/stormtracks/#storm=2003268N28298');
  assert.deepEqual(connections(event(1135)),[]);
});

test('export preserves zeros, missing values, quoted locations and decimals',()=>{
  const text = csv([event(1587),event(489),{...event(1384),place:'=SUM("unsafe")'}]);
  assert.ok(text.includes(',3,0,,\r\n'));
  assert.ok(text.includes(',2805156.51\r\n'));
  assert.ok(text.includes('"\u0027=SUM(""unsafe"")"'));
  assert.ok(!text.includes('1914-11-15'));
  assert.equal(csv(rows).split('\r\n').length,rows.length+2);
});
