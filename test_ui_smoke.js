// Node DOM stub: checks key script interactions without a browser executable.
const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'Funding_Strategy_Lab.html'),'utf8'),script=html.match(/<script>([\s\S]*)<\/script>/)[1];
const elems={};function el(id){if(!elems[id]){elems[id]={_value:'',innerHTML:'',textContent:'',disabled:false};Object.defineProperty(elems[id],'value',{get(){return this._value},set(v){this._value=String(v)}})}return elems[id]}
for(const id of ['sourceInputs','cfInputs','bufInputs'])Object.defineProperty(el(id),'innerHTML',{set(v){this._html=v;for(const match of v.matchAll(/id="([^"]+)" type="number" min="0" step="any" value="([^"]+)"/g))el(match[1]).value=match[2]},get(){return this._html}});
const context={document:{getElementById:el},window:{},console};
vm.createContext(context);vm.runInContext(script,context);
const check=(ok,msg)=>{if(!ok)throw Error(msg)};
const set=(id,v)=>{el(id).value=v;el('inputs').oninput()};
check(el('kpis').innerHTML.includes('832.1')&&el('kpis').innerHTML.includes('24.3'),'no robust results');
check(el('tables').innerHTML.includes('593.796'),'no robust detail table');
check(el('status').innerHTML.includes('1.0 ')&&el('status').innerHTML.includes('130.0'),'premium sentence wrong');
el('modeBase').onchange();check(el('kpis').innerHTML.includes('801.9')&&el('cashNote').innerHTML.includes('bad'),'no base results or breach note');
set('s2max','0');check(el('status').innerHTML.includes('ไม่มีแผน')&&el('results').hidden&&el('copy').disabled,'infeasible not detected');
el('reset').onclick();check(el('kpis').innerHTML.includes('801.9')&&!el('results').hidden,'reset must restore inputs and keep the chosen plan');
el('modeRobust').onchange();
set('opening','');check(el('live').textContent.includes('เงินสดตั้งต้น')&&el('export').disabled,'missing input not reported');
set('opening','200');check(!el('export').disabled&&el('kpis').innerHTML.includes('832.1'),'no recovery after fixing input');
set('s0min','400');check(el('live').textContent.includes('กู้ได้สูงสุด'),'min above max not reported');
console.log('HTML script DOM-stub smoke test passed: robust, base, live edit, infeasible, reset, invalid input');
