// V2: multi-period funding with refinancing risk. THB million; rates, fees and market shocks are percentages.
// A plan is one list of draws per scenario: {i: source, t: month, roll: same-source rollover, amount}.
const TOL=1e-6;
function validate(d){
  const num=(v,lo,hi)=>typeof v==='number'&&Number.isFinite(v)&&v>=lo&&v<=hi,step=d.periods[1]-d.periods[0],n=d.periods.length;
  const need=(ok,msg)=>{if(!ok)throw Error(msg);};
  need(d.periods.every((t,i)=>t===i*step),'Periods must be evenly spaced from month 0.');
  need(d.periods.indexOf(d.horizon)>0,'Horizon must be one of the periods after month 0.');
  need(num(d.opening,0,1e7),'Opening cash must be 0–10,000,000.');
  need(d.buffers.length===n&&d.buffers.every(v=>num(v,0,1e7)),'Buffers must be 0–10,000,000.');
  for(const s of d.sources){
    need(num(s.rate,0,100)&&num(s.fee,0,99)&&num(s.rolloverFee,0,99)&&num(s.max,0,1e7),'Invalid rate, fee or limit: '+s.name);
    need(Number.isInteger(s.tenor/step)&&s.tenor>0,'Tenor must be a multiple of '+step+' months: '+s.name);
    need(s.coupon===0||(s.coupon>0&&Number.isInteger(s.coupon/step)&&Number.isInteger(s.tenor/s.coupon)),'Coupon interval must divide the tenor: '+s.name);
    need(num(s.drawFrom,0,1200)&&num(s.drawTo,0,1200),'Invalid draw window: '+s.name);
    // A dearer rollover would be relabelled as a new issue by any cost minimizer (the true rule is non-convex).
    need(!s.rollover||s.rolloverFee<=s.fee,'Rollover fee must not exceed the new-issue fee: '+s.name);
  }
  for(const z of d.scenarios){
    need(z.inflows.length===n&&z.outflows.length===n&&[...z.inflows,...z.outflows].every(v=>num(v,0,1e7)),'Invalid cash flow: '+z.name);
    need(num(z.from,0,1200)&&num(z.to,0,1200)&&num(z.rollover,0,100)&&num(z.availability,0,100)&&num(z.rateShift,-100,100),'Invalid market shock: '+z.name);
  }
}
const months=d=>d.periods.filter(t=>t<=d.horizon);
const market=(z,t)=>t>=z.from&&t<=z.to?{roll:z.rollover/100,avail:z.availability/100,shift:z.rateShift}:{roll:1,avail:1,shift:0};
// Largest new draw the lender allows. A lender that is cutting rollovers lends no new money either,
// so a failed rollover cannot be disguised as a new issue.
function newLimit(s,m,t){
  if(t<s.drawFrom||t>s.drawTo)return 0;
  if(s.committed)return s.max;
  return s.rollover&&m.roll<1?0:s.max*m.avail;
}
const rollShare=(s,m)=>!s.rollover?0:s.committed?1:m.roll;
// Per unit of principal: rate is fixed when drawn.
function terms(d,k,i,t,roll){
  const s=d.sources[i],rate=Math.max(0,s.rate+market(d.scenarios[k],t).shift)/100,fee=(roll?s.rolloverFee:s.fee)/100,end=t+s.tenor;
  return {rate,fee,end,interest:rate*(Math.min(d.horizon,end)-t)/12};
}
function interestPaid(s,q,t,u){
  if(u<=t||u>q.end)return 0;
  return s.coupon?((u-t)%s.coupon===0?q.rate*s.coupon/12:0):(u===q.end?q.rate*s.tenor/12:0);
}
const unitFlow=(s,q,t,u)=>(u===t?1-q.fee:0)-(u===q.end?1:0)-interestPaid(s,q,t,u);

// min c.x subject to A.x<=b, x>=0. Two-phase simplex on a condensed dense tableau; null when infeasible.
function simplex(c,A,b){
  const n=c.length,m=A.length,w=n+2,R=n+1,T=A.map((a,i)=>{const r=new Float64Array(w);r.set(a);r[n]=-1;r[R]=b[i];return r;});
  const z=new Float64Array(w),p=new Float64Array(w);z.set(c);p[n]=1;
  const N=Array.from({length:n+1},(_,j)=>j),B=A.map((_,i)=>n+1+i);
  const pivot=(r,k)=>{
    const row=T[r],v=row[k];row[k]=1;for(let j=0;j<w;j++)row[j]/=v;
    for(const q of [...T,z,p]){if(q===row)continue;const f=q[k];if(f===0)continue;q[k]=0;for(let j=0;j<w;j++)q[j]-=f*row[j];}
    for(const q of T)if(q[R]<0&&q[R]>-1e-10)q[R]=0;
    [B[r],N[k]]=[N[k],B[r]];
  };
  const run=(obj,phase1)=>{
    for(let it=0,stall=0;;it++){
      if(it>50000)throw Error('Solver did not converge.');
      const bland=stall>60;let k=-1;
      for(let j=0;j<=n;j++){
        if(obj[j]>=-1e-9||(!phase1&&N[j]===n))continue;
        if(k<0||(bland?N[j]<N[k]:obj[j]<obj[k]))k=j;
      }
      if(k<0)return;
      let r=-1,best=Infinity;
      for(let i=0;i<m;i++){
        const a=T[i][k];if(a<1e-9)continue;
        const q=T[i][R]/a;
        if(q<best-1e-10||(q<best+1e-10&&(phase1&&B[i]===n||(!(phase1&&B[r]===n)&&(bland?B[i]<B[r]:a>T[r][k]))))){best=Math.min(best,q);r=i;}
      }
      if(r<0)throw Error('Unbounded model.');
      stall=best<1e-10?stall+1:0;
      pivot(r,k);
    }
  };
  let low=-1;for(let i=0;i<m;i++)if(b[i]<0&&(low<0||b[i]<b[low]))low=i;
  if(low>=0){
    pivot(low,n);run(p,true);
    const r=B.indexOf(n);
    if(r>=0){
      if(T[r][R]>1e-7)return null;
      let k=0;for(let j=1;j<=n;j++)if(Math.abs(T[r][j])>Math.abs(T[r][k]))k=j;
      if(Math.abs(T[r][k])>1e-9)pivot(r,k);
    }
  }
  run(z,false);
  const x=Array(n).fill(0);B.forEach((v,i)=>{if(v<n)x[v]=T[i][R];});
  return x;
}

// Scenario tree: scenarios share one node (and so one decision) while everything observed so far is identical.
function tree(d,scenarios){
  const T=months(d),ids={},nodes=[],at=d.scenarios.map(()=>[]);
  for(const k of scenarios){
    let seen='';
    T.forEach((t,j)=>{
      const z=d.scenarios[k],m=market(z,t);
      seen+='|'+[z.inflows[j],z.outflows[j],m.roll,m.avail,m.shift];
      if(!(seen in ids)){ids[seen]=nodes.length;nodes.push({k,j,t});}
      at[k][j]=ids[seen];
    });
  }
  return {T,nodes,at};
}
// fixed: draws already decided on nodes of scenario 0. elastic: allow cash below buffer at a heavy penalty.
function solve(d,scenarios,{fixed=null,elastic=false}={}){
  const {T,nodes,at}=tree(d,scenarios),vars=[],byNode=nodes.map(()=>[]);
  const path=(k,j)=>at[k].slice(0,j+1).flatMap(n=>byNode[n]);
  const A=[],b=[],add=(terms,rhs)=>{A.push(terms);b.push(rhs);};
  nodes.forEach(({k,j,t},n)=>d.sources.forEach((s,i)=>{
    const m=market(d.scenarios[k],t),due=path(k,j).filter(v=>v.i===i&&v.t+s.tenor===t);
    const make=roll=>{const v={id:vars.length,i,t,roll,n,...terms(d,k,i,t,roll)};vars.push(v);byNode[n].push(v);return v;};
    const cap=newLimit(s,m,t),own=[];
    if(cap>0){const v=make(false);own.push(v);if(cap<s.max)add([[v,1]],cap);}
    if(due.length&&rollShare(s,m)>0){const v=make(true);own.push(v);add([[v,1],...due.map(q=>[q,-rollShare(s,m)])],0);}
    if(own.length)add(path(k,j).filter(v=>v.i===i&&v.end>t).map(v=>[v,1]),s.max);
  }));
  const slack=elastic?nodes.map((_,n)=>({id:vars.length+n})):[];
  nodes.forEach(({k,j},n)=>{
    const z=d.scenarios[k];let cash=d.opening;for(let q=0;q<=j;q++)cash+=z.inflows[q]-z.outflows[q];
    const row=path(k,j).map(v=>[v,-T.slice(0,j+1).reduce((a,u)=>a+unitFlow(d.sources[v.i],v,v.t,u),0)]);
    if(elastic)row.push([slack[n],-1]);
    add(row,cash-d.buffers[j]);
  });
  const worst={id:vars.length+slack.length},size=worst.id+1,costs=scenarios.map(k=>path(k,T.length-1).map(v=>[v,v.fee+v.interest]));
  const total=Array(size).fill(0);costs.forEach(r=>r.forEach(([v,c])=>total[v.id]+=c/scenarios.length));
  const known=Array(size).fill(null);
  if(fixed)vars.forEach(v=>{if(at[0].includes(v.n)){const f=fixed.find(q=>q.i===v.i&&q.t===v.t&&q.roll===v.roll);known[v.id]=f?f.amount:0;}});
  const free=known.map((v,i)=>v===null?i:-1).filter(i=>i>=0),column=Array(size).fill(-1);free.forEach((i,j)=>column[i]=j);
  const minimize=(c,extra=[])=>{
    const M=[],rhs=[];
    [...A.map((r,i)=>[r,b[i]]),...extra].forEach(([r,q])=>{
      const a=Array(free.length).fill(0);let used=false;
      for(const [v,f] of r)if(known[v.id]===null){a[column[v.id]]+=f;used=true;}else q-=f*known[v.id];
      if(used){M.push(a);rhs.push(Math.abs(q)<1e-9?0:q);}
    });
    const y=simplex(free.map(i=>c[i]),M,rhs);
    return y&&known.map((v,i)=>v===null?y[column[i]]:v);
  };
  let x;
  if(elastic){
    // 100 per unit of shortfall dwarfs any funding cost, so shortfall is minimized first and cost second.
    slack.forEach(v=>total[v.id]=100);x=minimize(total);
  }else{
    const c=Array(size).fill(0);c[worst.id]=1;
    const caps=q=>costs.map(r=>q===null?[[...r,[worst,-1]],0]:[r,q]);
    x=minimize(c,caps(null));
    // Many plans can share the lowest worst-case cost; among them take the lowest average cost.
    if(x&&scenarios.length>1)x=minimize(total,caps(x[worst.id]+1e-9))||x;
  }
  if(!x)return null;
  return d.scenarios.map((_,k)=>at[k].flatMap(n=>byNode[n]).filter(v=>x[v.id]>1e-7).map(v=>({i:v.i,t:v.t,roll:v.roll,amount:x[v.id]})));
}

// Effective annual rate that brings the borrower's cash flows to zero; null when there is no borrowing.
function effectiveAnnual(T,flows){
  const end=T[T.length-1],f=r=>flows.reduce((a,v,j)=>a+v*(1+r)**((end-T[j])/12),0);
  let lo=-0.99,hi=10;
  if(!flows.some(v=>v>TOL)||f(lo)>=0||f(hi)<=0)return null;
  for(let q=0;q<100;q++){const mid=(lo+hi)/2;if(f(mid)<0)lo=mid;else hi=mid;}
  return (lo+hi)/2;
}
// All reported numbers come from here, recomputed from the draws alone.
function evaluateScenario(d,k,draws){
  const T=months(d),z=d.scenarios[k],list=draws.map(v=>({...v,...terms(d,k,v.i,v.t,v.roll)}));
  const sum=f=>list.reduce((a,v)=>a+v.amount*f(v),0);
  const financing=T.map(u=>sum(v=>unitFlow(d.sources[v.i],v,v.t,u)));
  let run=d.opening;const cash=T.map((_,j)=>run+=z.inflows[j]-z.outflows[j]+financing[j]);
  const headroom=cash.map((v,j)=>v-d.buffers[j]);
  const drawn=T.map(u=>d.sources.map((_,i)=>sum(v=>v.t===u&&v.i===i?1:0)));
  const repaid=T.map(u=>d.sources.map((_,i)=>sum(v=>v.end===u&&v.i===i?1:0)));
  const outstanding=T.map(u=>d.sources.map((_,i)=>sum(v=>v.i===i&&v.t<=u&&v.end>u?1:0)));
  const add=a=>a.reduce((p,q)=>p+q,0);
  // Refinancing = new borrowing in the same bucket as a principal repayment.
  const refinancing=T.map((t,j)=>{
    const due=add(repaid[j]),raised=add(drawn[j]),refinanced=Math.min(due,raised);
    return {t,due,rolled:sum(v=>v.t===t&&v.roll?1:0),refinanced,fromCash:due-refinanced,fee:raised>TOL?sum(v=>v.t===t?v.fee:0)*refinanced/raised:0};
  }).filter(e=>e.due>TOL);
  const fees=sum(v=>v.fee),interest=sum(v=>v.interest),cost=fees+interest,years=sum(v=>(Math.min(d.horizon,v.end)-v.t)/12);
  const paid=sum(v=>T.reduce((a,u)=>a+interestPaid(d.sources[v.i],v,v.t,u),0));
  // At the horizon, remaining debt is valued at principal plus accrued unpaid interest for every strategy alike.
  const settled=financing.map((v,j)=>j===T.length-1?v-add(outstanding[j])-(interest-paid):v);
  const later={};
  list.forEach(v=>{if(v.end>d.horizon)for(let u=d.horizon+1;u<=v.end;u++){const i=interestPaid(d.sources[v.i],v,v.t,u),p=u===v.end?1:0;if(i||p){later[u]=later[u]||{t:u,principal:0,interest:0};later[u].principal+=v.amount*p;later[u].interest+=v.amount*i;}}});
  return {draws:list,cash,headroom,shortfall:Math.max(0,-Math.min(...headroom)),financing,drawn,repaid,outstanding,refinancing,
    funded:sum(()=>1),fees,refinancingFees:refinancing.reduce((a,e)=>a+e.fee,0),interest,cost,
    simple:years>TOL?cost/years:null,effective:effectiveAnnual(T,settled),
    remaining:add(outstanding[T.length-1]),accrued:interest-paid,obligations:Object.values(later).sort((a,b)=>a.t-b.t)};
}
function evaluate(d,plan,mode='robust'){
  validate(d);
  const scenarios=plan.map((p,k)=>evaluateScenario(d,k,p));
  const infeasible=scenarios.flatMap((s,k)=>s.shortfall>TOL?[k]:[]);
  return {mode,plan,scenarios,infeasible,worstCost:Math.max(...scenarios.map(s=>s.cost)),
    feasible:mode==='base'?!infeasible.includes(0):!infeasible.length};
}
// base: cheapest plan for scenario 0; the other scenarios then react as best they can from the point they diverge.
// robust: lowest worst-case cost with every scenario liquid. An infeasible result still carries the least-shortfall plan.
function optimize(d,mode='robust'){
  validate(d);
  const all=d.scenarios.map((_,k)=>k);
  if(mode==='base'){
    const p=solve(d,[0]);
    return evaluate(d,p?solve(d,all,{fixed:p[0],elastic:true}):solve(d,all,{elastic:true}),mode);
  }
  return evaluate(d,solve(d,all)||solve(d,all,{elastic:true}),mode);
}
// Carry out a fixed strategy: each draw is cut to what the lender allows in that scenario, with no replacement funding.
function simulate(d,strategy){
  validate(d);
  return d.scenarios.map((z,k)=>{
    const got=[];let missed=0;
    for(const v of [...strategy].sort((a,b)=>a.t-b.t)){
      const s=d.sources[v.i],m=market(z,v.t),due=got.reduce((a,q)=>a+(q.i===v.i&&q.t+s.tenor===v.t?q.amount:0),0);
      const amount=Math.min(v.amount,v.roll?due*rollShare(s,m):newLimit(s,m,v.t));
      missed+=v.amount-amount;if(amount>0)got.push({...v,amount});
    }
    return {...evaluateScenario(d,k,got),missed};
  });
}
// A: long-term funding now. B: short-term funding now, replaced by the long-term source when it matures.
const refinancingChoice=(d,amount,short,long)=>({
  A:simulate(d,[{i:long,t:0,roll:false,amount}]),
  B:simulate(d,[{i:short,t:0,roll:false,amount},...(d.sources[short].tenor<=d.horizon?[{i:long,t:d.sources[short].tenor,roll:false,amount}]:[])])
});
// One paste block for Funding_Optimization_Verifier_V2.xlsx, sheet Web, cell A1. Row positions are fixed: the workbook formulas depend on them.
function excelRows(d,r){
  const yes=v=>v?1:0,rows=[];
  rows.push(['Horizon',d.horizon],['Opening cash',d.opening],['Mode',r.mode],['Unit','THB million'],['Month',...d.periods],['Buffer',...d.buffers],[]);
  rows.push(['Source','Tenor','Rate %','Fee %','Rollover','Rollover fee %','Coupon months','Committed','Draw from','Draw to','Limit']);
  d.sources.forEach(s=>rows.push([s.name,s.tenor,s.rate,s.fee,yes(s.rollover),s.rolloverFee,s.coupon,yes(s.committed),s.drawFrom,s.drawTo,s.max]));
  rows.push([],['Scenario','Shock from','Shock to','Rollover %','Availability %','Rate shift %']);
  d.scenarios.forEach(z=>rows.push([z.name,z.from,z.to,z.rollover,z.availability,z.rateShift]));
  rows.push([],['Business cash flow',...d.periods]);
  d.scenarios.forEach(z=>rows.push([z.name+' in',...z.inflows],[z.name+' out',...z.outflows]));
  rows.push([],['Source no.','Rollover','Month',...d.scenarios.map(z=>z.name)]);
  d.sources.forEach((_,i)=>[false,true].forEach(roll=>d.periods.forEach(t=>rows.push([i+1,yes(roll),t,...r.plan.map(p=>{const v=p.find(q=>q.i===i&&q.roll===roll&&q.t===t);return v?v.amount:0;})]))));
  rows.push([],['Web App result','Horizon cost','Minimum headroom','Simple annualized','Effective annual','Principal at horizon']);
  d.scenarios.forEach((z,k)=>{const s=r.scenarios[k];rows.push([z.name,s.cost,Math.min(...s.headroom),s.simple===null?'':s.simple,s.effective===null?'':s.effective,s.remaining]);});
  return rows;
}
if(typeof module!=='undefined')module.exports={validate,excelRows,optimize,evaluate,simulate,refinancingChoice,effectiveAnnual,simplex,tree};
