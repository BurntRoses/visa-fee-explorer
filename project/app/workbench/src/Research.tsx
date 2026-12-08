import {useState} from 'react';
import Workbench from './Workbench';
import {SegmentedControl} from './components/SegmentedControl';
import {csv,money} from './data';
import type {WorkbenchIndex} from './types';
import data from './research-data.json';
import {fixedPayerPanel} from './comparison';
import './research.css';
import {Evidence} from './Evidence';

type Mode='strict'|'known'|'audit';
const modes=[{id:'strict',label:'严格可比分析'},{id:'known',label:'全部已知数据'},{id:'audit',label:'数据质量审计'}] as const;
const formats=new Intl.NumberFormat('zh-CN');
const scopeNames:Record<string,string>={
  federal_14228:'联邦签证费 · 科目 14228',mrv_retained:'国务院留用 MRV 签证费',vac_cash:'签证与移民申请费 · 现金收到',
  national_visa_receipts:'国库签证费（短期及长期）',mrv:'非移民签证 MRV（含过境卡）',
  visa_issuance_and_extension:'签证签发及延期',vote24_entry_and_reentry:'司法部入境及再入境签证费',
  vote24_visa_and_atypical_work_scheme:'签证及特殊工作计划',mea_visa_receipts:'外交部签证收入',
  '425212':'移民机关签证费 425212','425221':'驻外机关签证费 425221'};
type Account=(typeof data.accounts)[number];
const scope=(r:Account)=>scopeNames[r.scope]||r.scope;
const period=(r:Account)=>r.period_type==='calendar_year'?r.year+' 年':r.start+' 至 '+r.end;
function AccountDetails({row}:{row:Account}){
 return <details><summary>{scope(row)}</summary><p>{row.start} 至 {row.end} · {row.currency}</p><p>{row.locator}<br/>{row.formula}</p><a href={row.url} target="_blank" rel="noreferrer">查看官方原文 ↗</a></details>;
}
export default function Research({index}:{index:WorkbenchIndex}){
 const [mode,setMode]=useState<Mode>('strict');
 const [basis,setBasis]=useState('all');
 const [payer,setPayer]=useState('CHN');
 const [bilateralYear,setBilateralYear]=useState('latest');
 const [subject,setSubject]=useState<'bilateral'|'accounts'>('bilateral');
 const [country,setCountry]=useState('FRA'),[account,setAccount]=useState('national_visa_receipts');
 const [scopeYear,setScopeYear]=useState('all'),[auditYear,setAuditYear]=useState(2025),[query,setQuery]=useState('');
 const names=new Map(index.entities.map(e=>[e.code,e.name]));
 const name=(c:string)=>names.get(c)||c;
 const accounts=data.accounts.filter(r=>r.receiver===country);
 const fixed=accounts.filter(r=>r.scope===account).sort((a,b)=>a.year-b.year);
 const eligibleYears=fixed.map(r=>r.year);
 const latest=eligibleYears.at(-1);
 const activeYear=scopeYear==='latest'?latest:Number(scopeYear);
 const panel=fixed.filter(r=>scopeYear==='all'||r.year===activeYear);
 const comparable=fixedPayerPanel(data.strictBilateral,[payer],bilateralYear==='latest'?null:Number(bilateralYear),'qualifying_short_visit','ordinary_passport_eligible_short_visit','eligible_visa_free_entry');
 const header=<div className="research-header"><h1>签证费用<span>R13 研究版</span></h1><SegmentedControl label="分析口径" value={mode} options={modes} onChange={setMode}/></div>;
 if(mode==='known')return <>{header}<div className="research-legacy-note">R12 历史模型 · 含国籍代理和未分配金额，各年覆盖不同。<button onClick={()=>setMode('audit')}>查看归属明细</button></div><Workbench index={index}/></>;
 const audit=data.audit.filter(r=>r.year===auditYear);
 const visible=audit.filter(r=>(name(r.receiver)+r.receiver).toLowerCase().includes(query.trim().toLowerCase())).sort((a,b)=>b.unknown-a.unknown);
 const total=audit.reduce((s,r)=>s+r.amount,0),unk=audit.reduce((s,r)=>s+r.unknown,0);
 const table=(rows:Account[])=> <div className="research-table"><table><thead><tr><th>报告期间</th><th>账户及来源</th><th>实收金额 · 原币</th></tr></thead><tbody>{rows.map(r=><tr key={r.id}><td>{period(r)}</td><td><AccountDetails row={r}/></td><td>{r.precision.startsWith('approximate')?'约 ':''}{formats.format(r.amount)} {r.currency}</td></tr>)}</tbody></table></div>;
 return <div className="research-shell">{header}<main>
 {mode==='strict'?<>
 <div className="research-title"><h2>同口径比较</h2><SegmentedControl label="比较项目" value={subject} options={[{id:'bilateral',label:'双边费用'},{id:'accounts',label:'固定账户历年实收'}]} onChange={setSubject}/></div>
 {subject==='bilateral'?<>
 <div className="research-filters"><label>比较范围<select aria-label="比较范围" value={basis} onChange={e=>setBasis(e.target.value)}><option value="all">全球 · 全部核心签证费</option><option value="short">符合免签条件的普通护照短访</option></select></label>
 {basis==='short'&&<><label>付款国籍<select aria-label="付款国籍" value={payer} onChange={e=>setPayer(e.target.value)}>{index.entities.filter(e=>e.kind==='country_or_jurisdiction').map(e=><option key={e.code} value={e.code}>{e.name}</option>)}</select></label>
 <label>自然年<select aria-label="自然年" value={bilateralYear} onChange={e=>setBilateralYear(e.target.value)}><option value="latest">最近共同完整年份</option>{Array.from({length:15},(_,i)=>2025-i).map(y=><option key={y} value={y}>{y}</option>)}</select></label></>}</div>
 {basis==='all'?<section className="research-empty"><h3>全球双边费用暂不可比较</h3><p>2011—2025 年，尚无通过核验的共同样本能同时满足付款国籍、境外核心签证费、付费事件和完整自然年四项条件。当前无法计算全球排名、同比或净流向。</p><button onClick={()=>setSubject('accounts')}>查看可核实的财政账户 →</button></section>:comparable.rows.length?<><h3>{comparable.year} 年 · {name(payer)}普通护照短访</h3>
 <p>当前纳入 {comparable.destinations.map(name).join('、')}。金额仅覆盖符合各协定条件的短期入境。其他目的地、长期停留和工作学习均在本表范围之外。</p>
 <div className="research-table"><table><thead><tr><th>目的地</th><th>政府签证费</th><th>依据</th></tr></thead><tbody>{comparable.rows.map(r=><tr key={r.id}><td>{name(r.receiver)}</td><td>0 {r.currency}</td><td><details><summary>查看免签条件</summary><p>{r.receiver==='THA'?'单次不超过30天，每180天累计不超过90天。':'单次停留不超过30天。'}</p><a href={data.strictBilateral.find(a=>a.id===r.id)!.url} target="_blank" rel="noreferrer">官方文件 ↗</a></details></td></tr>)}</tbody></table></div><button className="research-export" onClick={()=>csv(comparable.rows,'R13-合资格短访-'+comparable.year+'.csv')}>导出当前范围</button></>:<p className="research-empty">该国籍与年份没有已核实的完整短访比较样本。</p>}
 </>:<>
 <div className="research-filters"><label>收款政府<select aria-label="收款政府" value={country} onChange={e=>{const c=e.target.value;setCountry(c);setAccount(data.accounts.find(r=>r.receiver===c)!.scope);setScopeYear('all');}}>{[...new Set(data.accounts.map(r=>r.receiver))].map(c=><option key={c} value={c}>{name(c)}</option>)}</select></label>
 <label>费用账户<select aria-label="费用账户" value={account} onChange={e=>{setAccount(e.target.value);setScopeYear('all');}}>{accounts.filter((r,i)=>accounts.findIndex(v=>v.scope===r.scope)===i).map(r=><option key={r.scope} value={r.scope}>{scope(r)}</option>)}</select></label>
 <label>年份<select aria-label="年份" value={scopeYear} onChange={e=>setScopeYear(e.target.value)}><option value="all">全部核实年份</option><option value="latest">最近完整报告期</option>{Array.from({length:15},(_,i)=>2025-i).map(y=><option key={y} value={y}>{y}</option>)}</select></label></div>
 {panel.length?<><div className="research-stat"><span>{name(country)} · {scope(panel[0])}</span><strong>{formats.format(panel.at(-1)!.amount)} <small>{panel[0].currency}</small></strong><span>{period(panel.at(-1)!)}{panel.at(-1)!.precision.startsWith('approximate')?' · 原文约数':''} · 付款国籍未分</span></div>
 {table(panel)}<button className="research-export" onClick={()=>csv(panel,'R13-固定账户.csv')}>导出当前账户明细</button></>:<p className="research-empty">该年没有通过核验的同口径金额。</p>}
 </>}</>:<>
 <div className="research-title"><h2>付款国籍归属</h2><label>报告年份 <select aria-label="报告年份" value={auditYear} onChange={e=>setAuditYear(Number(e.target.value))}>{Array.from({length:15},(_,i)=>2025-i).map(y=><option key={y}>{y}</option>)}</select></label></div>
 <div className="research-totals"><div><span>已建模金额</span><strong>{money(total)}</strong></div><div><span>未分配付款国籍</span><strong>{money(unk)}</strong></div><div><span>占当年模型总额</span><strong>{(unk/total*100).toFixed(1)}%</strong></div></div>
 <p>分母含全部 R12 费用分项。部分已分配金额采用领馆所在地或上年国籍结构，仍需单独核实。</p>
 <div className="research-filters"><label>收款政府<input placeholder="国家、地区或代码" value={query} onChange={e=>setQuery(e.target.value)}/></label><button onClick={()=>csv(visible,'R12-国籍归属-'+auditYear+'.csv')}>导出筛选结果</button></div>
 <div className="research-table"><table><thead><tr><th>收款政府</th><th>模型金额</th><th>未分配</th><th>未分配比例</th></tr></thead><tbody>{visible.map(r=><tr key={r.receiver}><td>{name(r.receiver)}</td><td>{money(r.amount)}</td><td>{money(r.unknown)}</td><td>{r.amount?(100*r.unknown/r.amount).toFixed(1)+'%':'无分母'}</td></tr>)}</tbody></table>{!visible.length&&<p>所选年份没有匹配的金额记录。</p>}</div>
 <Evidence year={auditYear} name={name}/>
 </>}</main></div>;
}

