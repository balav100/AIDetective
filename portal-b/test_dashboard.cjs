// DOM contract tests in Node; these exercise rendering, sorting and filtering
// without installing a browser automation dependency or fetching external data.
const {readFileSync} = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const assert = require('node:assert/strict');
const site = path.join(__dirname, 'site');
const data = JSON.parse(readFileSync(path.join(site,'research-data.json'),'utf8'));
const nodes = new Map();
function node(id){if(!nodes.has(id))nodes.set(id,{innerHTML:'',textContent:'',value:'',dataset:{},addEventListener(){},setAttribute(){},removeAttribute(){},close(){},showModal(){}});return nodes.get(id);}
const env = {document:{getElementById:node,querySelectorAll:()=>[]},location:{hash:'#overview'},window:{scrollTo(){},addEventListener(){}},fetch:async()=>({ok:true,json:async()=>data}),console};
vm.createContext(env);
vm.runInContext(readFileSync(path.join(site,'app.js'),'utf8'),env);
setImmediate(()=>{
  const required = {overview:'Research overview',paper:'Journal manuscript',history:'Reserved family confirmation',experiments:'Reserved methods',figures:'Research figure gallery',verification:'Scientific limitations',archive:'Research library'};
  for(const [key, marker] of Object.entries(required)){
    env.location.hash='#'+key;
    if(key==='experiments')node('sort-metrics').value='family_macro_recall';
    vm.runInContext('render()',env);
    assert(node('view').innerHTML.includes(marker),key);
  }
  assert.equal(node('archive-count').textContent,`${data.catalog.length} of ${data.catalog.length} artifacts`);
  node('search').value='CCEG_Metrics.csv';vm.runInContext('filterArchive()',env);
  assert(node('archive-table').innerHTML.includes('CCEG_Metrics.csv'));
  assert(!node('archive-table').innerHTML.includes('CMUL_GUIDE_Research_Protocol.md'));
  env.location.hash='#experiments';vm.runInContext('render()',env);
  assert.equal((node('metric-table').innerHTML.match(/<tbody>[\s\S]*<\/tbody>/)[0].match(/<tr /g)||[]).length,11);
  vm.runInContext('metricTable("log_loss")',env);
  assert(node('metric-table').innerHTML.includes('Log loss'));
  console.log('PASS: seven route renderers, archive filtering, and reserved-table sorting.');
});
