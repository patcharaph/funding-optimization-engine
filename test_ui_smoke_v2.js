// Node DOM stub: checks key V2 script interactions without a browser executable.
const fs=require('fs'),vm=require('vm'),path=require('path');
const html=fs.readFileSync(path.join(__dirname,'Funding_Strategy_Lab_V2.html'),'utf8'),script=html.match(/<script>([\s\S]*)<\/script>/)[1];
const elems={};
function el(id){
  if(!elems[id]){
    let value='',inner='';
    elems[id]={textContent:'',disabled:false,checked:false,setAttribute(){}};
    Object.defineProperty(elems[id],'value',{get:()=>value,set:v=>{value=String(v);}});
    // Rendering markup creates its controls, as a browser would.
    Object.defineProperty(elems[id],'innerHTML',{get:()=>inner,set:v=>{inner=v;
      for(const m of v.matchAll(/<input[^>]*id="([^"]+)" type="number"[^>]*value="([^"]*)"/g))el(m[1]).value=m[2];
      for(const m of v.matchAll(/<input id="([^"]+)" type="checkbox"( checked)?/g))el(m[1]).checked=!!m[2];
      for(const m of v.matchAll(/<select[^>]*id="([^"]+)">(.*?)<\/select>/g))el(m[1]).value=m[2].match(/value="([^"]*)" selected/)[1];
      const own=v.match(/^<option.*value="([^"]*)" selected/);if(own)value=own[1];}});
  }
  return elems[id];
}
el('cmpAmount').value='100';
const context={document:{getElementById:el},window:{},console};
vm.createContext(context);vm.runInContext(script,context);
const check=(ok,msg)=>{if(!ok)throw Error(msg);},set=(id,v)=>{el(id).value=v;el('inputs').oninput();};
check(el('cardRobust').innerHTML.includes('38.4')&&el('cardBase').innerHTML.includes('122.4'),'default plans wrong');
check(el('flowChart').innerHTML.includes('⟳')&&el('refi').innerHTML.includes('165.6'),'no refinancing events');
check(el('cmpOut').innerHTML.includes('3.30')&&el('cmpOut').innerHTML.includes('3.10')&&el('cmpOut').innerHTML.includes('102.70'),'A/B example wrong');
el('modeBase').onchange();el('view').children=Array(5).fill({focus(){}});el('view').onclick({target:{dataset:{scenario:'2'}}});
check(el('cashNote').innerHTML.includes('122.4')&&el('cashNote').innerHTML.includes('bad'),'rollover failure not shown');
set('horizon','12');check(el('planTitle').textContent.includes('12')&&!el('tables').innerHTML.includes('เดือน 21</th>'),'horizon not applied');
el('reset').onclick();el('modeRobust').onchange();
set('s3max','0');set('s2max','300');check(el('status').innerHTML.includes('ไม่มีแผน')&&el('status').innerHTML.includes('ต่ออายุไม่ได้'),'infeasible scenario not named');
el('reset').onclick();el('s0rollover').checked=false;el('inputs').oninput();check(!el('live').className&&!el('tables').innerHTML.includes('undefined'),'rollover switch failed');
el('reset').onclick();set('s0rolloverFee','0.9');check(el('live').textContent.includes('ค่าธรรมเนียมต่ออายุ')&&el('copy').disabled,'invalid rollover fee not reported');
set('s0rolloverFee','0.1');check(!el('copy').disabled&&el('cardRobust').innerHTML.includes('38.4'),'no recovery after fixing input');
el('cmpAmount').value='2000';el('choice').oninput();check(el('cmpOut').innerHTML.includes('ไม่ได้เต็มจำนวน'),'oversized comparison not flagged');
console.log('V2 HTML script DOM-stub smoke test passed: plans, refinancing, A/B, scenario view, horizon, infeasible, switches, invalid input');
