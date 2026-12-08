import {useState} from 'react';
import data from './research-data.json';
import {csv} from './data';
import {SegmentedControl} from './components/SegmentedControl';
const fmt=new Intl.NumberFormat('zh-CN');
const period:Record<string,string>={US_fiscal_year:'美国财年',calendar_year:'自然年',calendar_month:'逐月合计',calendar_quarter:'逐季合计'};
const units:Record<string,string>={visas:'份',applicants:'人',applications:'件',persons:'人',certificates:'份',adjudications:'件',applicants_estimated:'人（估算）'};
const scopes:Record<string,string>={ircc_trv_family:'访客签证 · 家庭封顶',ircc_trv_multiple:'访客签证 · 多次入境',ircc_trv_single_extension:'单次入境及境内延期',ircc_open_work:'开放工作许可',ircc_work:'工作许可',ircc_work_artists:'表演团体工作许可',ircc_study:'学习许可',vac_revenue:'签证与移民申请费 · 会计收入'};
type Kind='activity'|'scenario'|'income';
export function Evidence({year,name}:{year:number,name:(s:string)=>string}){
 const [kind,setKind]=useState<Kind>('activity');
 const activity=data.activity.filter(r=>r.year===year);
 const scenarios=data.scenarios.filter(r=>r.year===year);
 const incomes=data.recognized.filter(r=>r.year===year);
 const rows=kind==='activity'?activity:kind==='scenario'?scenarios:incomes;
 return <section className="research-evidence"><div className="research-title"><h2>原表与测算</h2><SegmentedControl label="证据类型" value={kind} onChange={setKind} options={[{id:'activity',label:'活动量'},{id:'scenario',label:'标准费情景'},{id:'income',label:'财政确认收入'}]}/></div>
 <p>{kind==='activity'?'按原表统计申请、签发或审理。加拿大按来源国统计，含延期；美国申请人数由收费金额反推。':kind==='scenario'?'中国大陆样本。美国按 B 类签发量乘财年内标准费，澳大利亚按境外学生主申请人递交月乘当月标准费。减免与退款尚未量化。':'按各政府决算的收入确认期列示。澳大利亚另在固定账户页列出同一收费项目的现金流入。'}</p>
 <div className="research-table"><table><thead><tr><th>政府及范围</th><th>{kind==='activity'?'原表数量':kind==='scenario'?'按标准费计算':'原币收入'}</th><th>期间与依据</th></tr></thead><tbody>
 {kind==='activity'&&activity.map(r=><tr key={r.label}><td>{name(r.receiver)}<small>{r.label}</small></td><td>{r.quantity==null?'部分已知':fmt.format(r.quantity)+' '+(units[r.unit]||r.unit)}</td><td><details><summary>{period[r.period_type]||r.period_type}</summary><p>{r.geography} · {r.periods} 个报告期 · {r.known}/{r.cells} 格有数值。原始表格位置示例 {r.locator}。</p><a href={r.url} target="_blank" rel="noreferrer">查看原表</a></details></td></tr>)}
 {kind==='scenario'&&scenarios.map(r=><tr key={r.receiver+r.visa_class}><td>{name(r.receiver)}<small>{r.receiver==='AUS'?'境外学生主申请人':r.visa_class}</small></td><td>{fmt.format(r.low)}{r.high!==r.low?' 至 '+fmt.format(r.high):''} {r.currency}</td><td><details><summary>{period[r.period_type]||r.period_type}</summary><p>{fmt.format(r.quantity)} {r.receiver==='AUS'?'人递交':'份签发'} · {r.cells} 个原表分项。{r.example}</p><a href={r.quantity_url} target="_blank" rel="noreferrer">数量原表</a>{r.fee_urls.map((u,i)=><a key={u} href={u} target="_blank" rel="noreferrer"> 费率依据 {i+1}</a>)}</details></td></tr>)}
 {kind==='income'&&incomes.map(r=><tr key={r.id}><td>{name(r.receiver)}<small>{scopes[r.scope]||r.scope}</small></td><td>{fmt.format(r.amount)} {r.currency}</td><td><details><summary>{r.start} 至 {r.end}</summary><p>{r.locator} · {r.formula}</p><a href={r.url} target="_blank" rel="noreferrer">查看决算</a></details></td></tr>)}
 </tbody></table></div>{rows.length?<button className="research-export" onClick={()=>csv(rows,'R13-'+kind+'-'+year+'.csv')}>导出本表</button>:<p>该年尚无已核实的此类记录。</p>}</section>;
}
