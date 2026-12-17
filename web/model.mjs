export const provinces = {
  AB:'Alberta', BC:'British Columbia', MB:'Manitoba', NB:'New Brunswick',
  NL:'Newfoundland and Labrador', NT:'Northwest Territories', NS:'Nova Scotia',
  NU:'Nunavut', ON:'Ontario', PE:'Prince Edward Island', QC:'Quebec', SK:'Saskatchewan', YT:'Yukon'
};

const fold = value => value.normalize('NFD').replace(/\p{M}/gu,'').toLowerCase()
  .replace(/[’']/g,'').replace(/[^\p{L}\p{N}]+/gu,' ').trim();
const decadeOf = row => row.start.slice(0,3)+'0';

export function index(events, notes) {
  return events.map(row => {
    const note = notes[row.id] || {};
    const area = row.provinces.flatMap(code => [code,provinces[code]]);
    const search = fold([row.id,row.start,row.place,...area,row.label,note.title,note.summary].join(' '));
    return {...row, note, search, decade:decadeOf(row)};
  });
}

export function select(rows, {query='', region='', type='', decade='', sort='desc'}) {
  const terms = fold(query).split(' ');
  const bins = new Map(rows.map(row => [row.decade,0]));
  const results = [];
  for (const row of rows) {
    if ((region && !row.provinces.includes(region)) || (type && type !== row.type) ||
        !terms.every(term => row.search.includes(term))) continue;
    bins.set(row.decade,bins.get(row.decade)+1);
    if (!decade || row.decade === decade) results.push(row);
  }
  if (sort === 'asc') results.reverse();
  return {results, bins: [...bins].sort(([a],[b]) => a.localeCompare(b))};
}

export function formatDays(row) {
  const fmt = new Intl.DateTimeFormat('en-CA',{timeZone:'UTC',month:'short',day:'numeric',year:'numeric'});
  const first = new Date(row.start+'T00:00:00Z');
  return !row.end ? 'From '+fmt.format(first) :
    fmt.formatRange(first,new Date(row.end+'T00:00:00Z'));
}

export function connections(row) {
  const {storm, gauge, station} = row.note;
  const links = [];
  if (storm) links.push(['Replay the storm track','https://coolcode.ca/stormtracks/#storm='+storm]);
  if (gauge) {
    links.push(['Compare water levels at the peak','https://coolcode.ca/stormtracks/#'+new URLSearchParams({storm,gauge:gauge.at})]);
    links.push(['See gauge coverage and sources','https://coolcode.ca/stormtracks/events/'+gauge.slug+'/']);
  }
  if (station && row.end) {
    const params = new URLSearchParams({a:station,from:row.start,through:row.end,metric:'MEAN_TEMPERATURE'});
    links.push(['Check Halifax airport temperatures','https://coolcode.ca/weatherarchive/?'+params]);
  }
  return links;
}

export function csv(rows) {
  const columns = ['id','start','end','place','provinces','label','deaths','injured','evacuated','cost'];
  const cell = value => {
    if (value == null) return '';
    if (typeof value === 'number') return String(value);
    const text = Array.isArray(value) ? value.join(' ') : value;
    const safe = /^\s*[=+\-@]/.test(text) ? "'"+text : text;
    return '"'+safe.replaceAll('"','""')+'"';
  };
  return ['CDD_EVENT_ID,start,end,place,province_codes,event_type,deaths,injured_or_infected,evacuated,total_cost_nominal_CAD',
    ...rows.map(row => columns.map(col => cell(row[col])).join(','))].join('\r\n')+'\r\n';
}
