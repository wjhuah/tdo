'use strict';
let dictionary = [], filtered = [], shown = 0;
const pageSize = 20;
const status = document.querySelector('#status');
const results = document.querySelector('#results');
const input = document.querySelector('#query');
const more = document.querySelector('#more-results');
const buckets = new Map();
const typeNames = {annotated_sentence:'Treebank sentence',provided_segment:'Corpus segment',transcription_line:'Transcription line'};
const translationNames = {interlinear_gloss:'Gloss',reference_translation:'Reference',aligned_reference_text:'Chinese text',unspecified_translation_or_gloss:'Chinese',translation:''};
const posNames = {N:'Noun',V:'Verb',ADJ:'Adjective',ADV:'Adverb',PRON:'Pronoun',NUM:'Numeral',PART:'Particle'};
function element(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}
function link(text, url) {
  const a = element('a', text);
  if (/^https?:\/\//.test(url)) {a.href=url;a.target='_blank';a.rel='noopener noreferrer';}
  return a;
}
function highlight(text, form) {
  const node = element('p', undefined, 'tangut');
  let start=0, at;
  while ((at=text.indexOf(form,start)) >= 0) {
    node.append(document.createTextNode(text.slice(start,at)),element('mark',form));
    start=at+form.length;
  }
  node.append(document.createTextNode(text.slice(start)));
  return node;
}
async function fetchJSON(path) {
  const response=await fetch(path+'.gz');
  if(!response.ok) throw new Error('Data unavailable');
  const stream=response.body.pipeThrough(new DecompressionStream('gzip'));
  return new Response(stream).json();
}
async function example(id) {
  const bucket=(parseInt(id.slice(-2),16)%32).toString(16).padStart(2,'0');
  if(!buckets.has(bucket)) {
    const pending=fetchJSON('data/examples-'+bucket+'.json').catch(error=>{buckets.delete(bucket);throw error;});
    buckets.set(bucket,pending);
  }
  const row=(await buckets.get(bucket))[id];
  if(!row) throw new Error('Example unavailable');
  return row;
}
function exampleNode(row, entry) {
  const node=element('div',undefined,'example');
  node.append(highlight(row.text,entry.form));
  const seen=new Set();
  const trs=[...row.translations].sort((a,b)=>({en:0,zh:1,ja:2}[a.lang]??3)-({en:0,zh:1,ja:2}[b.lang]??3));
  for(const tr of trs) {
    if(tr.kind==='interlinear_gloss')continue;
    if(seen.has(tr.text))continue;
    seen.add(tr.text);
    const p=element('p',undefined,'translation');
    const name=translationNames[tr.kind]??tr.lang;
    p.append(element('span',name || tr.lang.toUpperCase(),'translation-type'),document.createTextNode(tr.text));
    node.append(p);
  }
  const cite=element('p',undefined,'citation');
  if(row.url)cite.append(link(row.work,row.url)); else cite.append(document.createTextNode(row.work));
  cite.append(document.createTextNode(' · '+row.location+' · '+(typeNames[row.type]||row.type)));
  if(row.flags.length)cite.append(document.createTextNode(' · Editorial marks'));
  node.append(cite);
  return node;
}
function entryNode(entry) {
  const article=element('article');article.id=entry.id;
  const top=element('div',undefined,'entry-top');
  const glyph=element('a',entry.form,'glyph');glyph.href='#'+encodeURIComponent(entry.form);
  const meta=element('div');
  const reading=element('div',entry.reading,'reading');
  if(entry.pos)reading.append(element('span',posNames[entry.pos]||entry.pos,'pos'));
  meta.append(reading,element('div',[entry.lf?'LF '+entry.lf:'',entry.id].filter(Boolean).join(' · '),'entry-meta'));
  top.append(glyph,meta);article.append(top);
  if(entry.en.length)article.append(element('p',entry.en.join(' · '),'meaning'));
  if(entry.zh.length)article.append(element('p',entry.zh.join('；'),'zh'));
  
  const sources=element('div',undefined,'entry-sources');
  for(const source of entry.sources)sources.append(link(source.name,source.url));
  article.append(sources);
  if(entry.examples.length) {
    const section=element('section',undefined,'usage');
    section.append(element('p','Example usage: (automatically extracted)','usage-heading'));
    const holder=element('div','Loading examples…');section.append(holder);article.append(section);
    Promise.all(entry.examples.slice(0,3).map(example)).then(rows=>{
      holder.replaceChildren(...rows.map(row=>exampleNode(row,entry)));
    }).catch(()=>{holder.textContent='Examples could not load. Please refresh to retry.';});
  }

  return article;
}
function nextPage() {
  const page=filtered.slice(shown,shown+pageSize);shown+=page.length;
  results.append(...page.map(entryNode));more.hidden=shown>=filtered.length;
}
function search(updateURL=true) {
  if(!dictionary.length)return;
  const q=input.value.trim().normalize('NFC').toLowerCase();
  results.replaceChildren();shown=0;
  if(!q) {
    filtered=[];more.hidden=true;
    status.textContent='';
    if(updateURL)history.replaceState(null,'',location.pathname+location.search);
    return;
  }
  const lf=q.match(/^(?:lf\s*)?0*(\d+)$/i);
  const code=q.match(/^(?:u\+|0x)([0-9a-f]+)$/i);
  filtered=dictionary.map(entry=>{
    if(lf)return entry.lf && Number(entry.lf)===Number(lf[1]) ? [0,entry] : null;
    if(code)return entry.id.toLowerCase()==='u+'+code[1] ? [0,entry] : null;
    if(entry.form===q)return [0,entry];
    const defs=[...entry.en,...entry.zh,...entry.ja];
    if(defs.some(s=>s.toLowerCase()===q))return [1,entry];
    if((entry.reading+' '+defs.join(' ')).normalize('NFC').toLowerCase().includes(q))return [2,entry];
    return null;
  }).filter(Boolean).sort((a,b)=>a[0]-b[0]||b[1].count-a[1].count).map(x=>x[1]);
  status.textContent=filtered.length?filtered.length.toLocaleString()+(filtered.length===1?' entry':' entries'):'No matching entry. Try another meaning, character or LF number.';
  nextPage();
  if(updateURL)history.replaceState(null,'','#'+encodeURIComponent(input.value.trim()));
}
document.querySelector('#search-form').addEventListener('submit',event=>{event.preventDefault();search();});
more.addEventListener('click',nextPage);
document.querySelectorAll('[data-query]').forEach(button=>button.addEventListener('click',()=>{input.value=button.dataset.query;search();}));
function fromHash() {
  if(location.hash==='#sources'){input.value='';search(false);return;}
  try {input.value=decodeURIComponent(location.hash.slice(1));}catch(error){input.value='';}
  search(false);
}
window.addEventListener('hashchange',fromHash);
fetchJSON('data/dictionary.json').then(data=>{dictionary=data;fromHash();}).catch(()=>{status.textContent='Dictionary could not load. Please refresh to retry.';});
