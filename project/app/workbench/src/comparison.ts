export interface Cell {
 payer:string; receiver:string; year:number; category:string; scope:string; event:string;
 period_type:string; method:string; amount:number; currency:string; id:string;
}
/** The exempt fee has an exact zero value in every currency. Other mixed currencies require conversion. */
export function fixedPayerPanel(rows:Cell[], payers:string[], requestedYear:number|null, group:string, scope:string, event:string) {
 const input=rows.filter(r=>r.period_type==='calendar_year'&&r.category===group&&r.scope===scope&&r.event===event&&payers.includes(r.payer));
 const candidates=requestedYear===null?[...new Set(input.map(r=>r.year))].sort((a,b)=>b-a):[requestedYear];
 for(const year of candidates){
  const annual=input.filter(r=>r.year===year);
  const destinations=[...new Set(annual.map(r=>r.receiver))].filter(c=>payers.every(p=>annual.filter(r=>r.receiver===c&&r.payer===p).length===1));
  const panel=annual.filter(r=>destinations.includes(r.receiver));
  if(!payers.length||!panel.length) continue;
  if(new Set(panel.map(r=>r.method)).size!==1)continue;
  if(new Set(panel.map(r=>r.currency)).size>1&&!panel.every(r=>r.method==='statutory_zero'&&r.amount===0))continue;
  return {year,rows:panel,destinations};
 }
 return {year:null,rows:[] as Cell[],destinations:[] as string[]};
}

