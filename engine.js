// Amounts in THB million. Rates and fees are percentage inputs.
function validate(d){
  const finite=(v)=>typeof v==='number'&&Number.isFinite(v);
  if(!finite(d.opening)||d.opening<0||d.opening>1e7)throw Error('Opening cash must be 0–10,000,000.');
  if(d.buffers.length!==5||d.buffers.some(v=>!finite(v)||v<0||v>1e7))throw Error('Buffers must be 0–10,000,000.');
  for(const s of d.sources){if(![s.rate,s.fee,s.min,s.max].every(finite)||s.rate<0||s.rate>100||s.fee<0||s.fee>99||s.min<0||s.max<s.min||s.max>1e7)throw Error('Invalid rate, fee or funding limits: '+s.name);}
  for(const z of d.scenarios){if(z.inflows.length!==5||z.outflows.length!==5||[...z.inflows,...z.outflows].some(v=>!finite(v)||v<0||v>1e7))throw Error('Invalid cash flow: '+z.name);}
}
function build(d){
  validate(d);
  const F=d.periods.map(t=>d.sources.map((s,i)=>
    (t===s.draw?1-s.fee/100:0)
    -(t===s.maturity?1+s.rate/100*(s.maturity-s.draw)/12:0)
    -(i===2&&t===12?s.rate/100:0)));
  const C=F.map((r,i)=>r.map((_,j)=>F.slice(0,i+1).reduce((a,b)=>a+b[j],0)));
  const base=d.scenarios.map(z=>d.periods.map((t,i)=>d.opening+z.inflows.slice(0,i+1).reduce((a,v,k)=>a+v-z.outflows[k],0)));
  const cost=d.sources.map(s=>s.fee/100+s.rate/100*(Math.min(12,s.maturity)-s.draw)/12);
  return {F,C,base,cost};
}
const dot=(a,b)=>a.reduce((s,v,i)=>s+v*b[i],0);
function solve4(A,b){
  const m=A.map((a,i)=>[...a,b[i]]);
  for(let j=0;j<4;j++){
    let k=j;for(let i=j+1;i<4;i++)if(Math.abs(m[i][j])>Math.abs(m[k][j]))k=i;
    if(Math.abs(m[k][j])<1e-10)return null;
    [m[j],m[k]]=[m[k],m[j]];
    const v=m[j][j];for(let k=j;k<5;k++)m[j][k]/=v;
    for(let i=0;i<4;i++)if(i!==j){const v=m[i][j];for(let k=j;k<5;k++)m[i][k]-=v*m[j][k];}
  }
  return m.map(r=>r[4]);
}
function evaluate(d,x,mode='robust',m=build(d)){
  const cash=m.base.map(row=>row.map((v,i)=>v+dot(m.C[i],x)));
  const headroom=cash.map(r=>r.map((v,i)=>v-d.buffers[i]));
  const fees=d.sources.map((s,i)=>x[i]*s.fee/100);
  const accrued=d.sources.map((s,i)=>x[i]*s.rate/100*(Math.min(12,s.maturity)-s.draw)/12);
  const bounds=x.every((v,i)=>v>=d.sources[i].min-1e-6&&v<=d.sources[i].max+1e-6);
  const feasible=bounds&&(mode==='base'?[headroom[0]]:headroom).flat().every(v=>v>=-1e-6);
  return {x,cash,headroom,fees,accrued,cost:dot(m.cost,x),financing:m.F.map(r=>dot(r,x)),funded:x.reduce((a,v)=>a+v,0),remaining:x.reduce((a,v,i)=>a+(d.sources[i].maturity>12?v:0),0),feasible};
}
function optimize(d,mode='robust'){
  const m=build(d),A=[],b=[];
  for(let i=0;i<4;i++){
    let e=[0,0,0,0];e[i]=1;A.push(e);b.push(d.sources[i].max);
    A.push(e.map(v=>-v));b.push(-d.sources[i].min);
  }
  for(let i=0;i<5;i++){
    A.push(m.C[i].map(v=>-v));
    b.push((mode==='base'?m.base[0][i]:Math.min(...m.base.map(r=>r[i])))-d.buffers[i]);
  }
  let best=null,vBest=Infinity;
  for(let i=0;i<A.length-3;i++)for(let j=i+1;j<A.length-2;j++)for(let k=j+1;k<A.length-1;k++)for(let l=k+1;l<A.length;l++){
    const ids=[i,j,k,l],x=solve4(ids.map(q=>A[q]),ids.map(q=>b[q]));
    if(!x||!A.every((r,i)=>dot(r,x)<=b[i]+1e-6))continue;
    const val=dot(m.cost,x);
    if(val<vBest-1e-9){best=x.map(v=>Math.abs(v)<1e-9?0:v);vBest=val;}
  }
  return best?evaluate(d,best,mode,m):null;
}
if(typeof module!=='undefined')module.exports={build,evaluate,optimize};
