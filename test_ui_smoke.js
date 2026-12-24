// Node DOM stub: checks key script interactions without a browser executable.
const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'Funding_Strategy_Lab.html'),'utf8'),script=html.match(/<script>([\s\S]*)<\/script>/)[1];
const elems={};function el(id){if(!elems[id]){elems[id]={_value:id==='mode'?'robust':'',innerHTML:'',disabled:false,firstChild:{}};Object.defineProperty(elems[id],'value',{get(){return this._value},set(v){this._value=String(v)}})}return elems[id]}
for(const id of ['sourceInputs','cfInputs'])Object.defineProperty(el(id),'innerHTML',{set(v){this._html=v;for(const match of v.matchAll(/id="([^"]+)" type="number" min="0" step="any" value="([^"]+)"/g))el(match[1]).value=match[2]},get(){return this._html}});
const context={document:{getElementById:el,querySelectorAll:()=>[]},console};
vm.createContext(context);vm.runInContext(script,context);
if(!el('kpis').innerHTML.includes('24.314'))throw Error('no robust results '+el('status').firstChild.textContent);
el('mode').value='base';el('mode').onchange();if(!el('kpis').innerHTML.includes('23.288'))throw Error('no base results');
el('s2max').value='0';el('solve').onclick();if(!el('status').innerHTML.includes('Infeasible'))throw Error('infeasible not detected');
el('reset').onclick();if(!el('kpis').innerHTML.includes('24.314'))throw Error('reset fail');
el('opening').value='';el('solve').onclick();if(!el('status').firstChild.textContent.includes('Opening cash'))throw Error('missing false');
console.log('HTML script DOM-stub smoke test passed: robust, base, infeasible, reset, invalid input');
