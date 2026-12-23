import React,{useState,useRef} from 'react';
import {createRoot} from 'react-dom/client';
import {ChartNoAxesCombined,Map as MapIcon,BookOpen,Download,MapPin,ChevronDown,
  TriangleAlert,Route,Building2,GitCompare,RotateCcw,X,Check,History,Info} from 'lucide-react';
import MapView from './map.jsx';
import {testSummary, tileSummary, floodError} from './explain.mjs';
import './style.css';

const {areas,results,louisiana}=__RESEARCH__;
const percent=n=>n===null?'—':(n*100).toFixed(1)+'%';
const region=d=>d.split==='test'?'Louisiana, US':'Ahr Valley, Germany';
const get=(data,kind)=>data.features.map(f=>f.properties).filter(p=>p.kind===kind);
function BenchmarkNote({onScores}){
 return <section className="benchmark" aria-label="Louisiana test results">
  <Info/><p>{testSummary(louisiana)}</p>
  <button onClick={onScores}>See scores</button>
 </section>
}
function Warning(){
 return <div className="notice"><TriangleAlert/><span><b>Research demo only.</b> Do not use for rescue or navigation.</span></div>
}
function download(data){
 const {photos,...geo}=data;
 const url=URL.createObjectURL(new Blob([JSON.stringify(geo)],{type:'application/geo+json'}));
 const el=document.createElement('a');el.href=url;el.download='rescuegap-'+data.id+'.geojson';el.click();
 setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function Method({dialog}){
 return <dialog ref={dialog} onClick={e=>{if(e.target===dialog.current)dialog.current.close()}}>
 <article><div className="between"><h2>How it works</h2><button aria-label="Close explanation" onClick={()=>dialog.current.close()}><X/></button></div>
 <ol className="steps">
  <li><b>Compare the photos.</b> The AI compares satellite photos from before and after a flood to spot flooded roads and buildings. Switching photos only changes the picture.</li>
  <li><b>Try both maps.</b> Choose <b>AI estimate</b> for the AI’s predictions or <b>Human-marked answer</b> for what people marked as flooded. Both maps treat flooded roads as blocked.</li>
  <li><b>Follow the roads.</b> We start at each building’s nearest road within 60 metres. A building is cut off if it could reach the map edge before the flood and now has no open road there. White rings mark exits.</li>
  <li><b>Check what changes.</b> Pick a road to see who could regain access if it reopened. Try a pair, or use Closures to see what happens if another road closes.</li>
 </ol>
 <p>People marked flooding. The app works out access from those markings. It cannot confirm safe travel or a route to a hospital.</p>
 <Warning/>
 <footer>Adapted from <a href="https://spacenet.ai/sn8-challenge/" target="_blank" rel="noreferrer">SpaceNet 8</a> by SpaceNet Partners, Maxar and OpenStreetMap contributors under <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer">CC BY-SA 4.0</a>. Imagery resampled, overlays and estimates added. <a href="https://github.com/radhika23s/RescueGap" target="_blank" rel="noreferrer">Source on GitHub</a></footer>
 </article></dialog>
}
function LouisianaComparison(){
 return <article className="scoreNote">
  <h2>Which method scored higher?</h2>
  <p>We used the original AI on two groups of tiles from the same Louisiana flood. The road method checks for an open route to the map edge. The simpler method assumes every building the AI marks as flooded is cut off.</p>
  <table aria-label="Original model F1 by Louisiana sample">
   <thead><tr><th scope="col">Louisiana tiles</th><th scope="col">Road F1</th><th scope="col">Simpler F1</th></tr></thead>
   <tbody>{louisiana.map(({tiles,isolation,flood_only},i)=>
    <tr key={i}><th scope="row">{i===0?'Original':'Previously unused'} {tiles}</th>
     {[isolation.f1,flood_only.f1].map((score,j)=>
      <td key={j}>{score===Math.max(isolation.f1,flood_only.f1)?<strong>{percent(score)}</strong>:percent(score)}</td>)}
    </tr>)}</tbody>
  </table>
  <p>Higher F1 means a better balance between finding cut-off buildings and avoiding false alarms. On the previously unused tiles, the road method raised {louisiana[1].isolation.fp} false alarms, compared with {louisiana[1].flood_only.fp} for the simpler method.</p>
 </article>
}
function Evaluation(){
 const [split,set]=useState('test');
 const {metrics:m,sample:s,top5}=results[split],a=m.isolation;
 return <main className="evaluation">
 <div className="between evalhead"><div><div className="eyebrow">Evaluation · 2021 floods</div>
 <h1>How well did the AI spot lost access?</h1></div>
 <div className="switch"><button aria-pressed={split==='test'} onClick={()=>set('test')}>Louisiana</button><button aria-pressed={split==='validation'} onClick={()=>set('validation')}>Germany validation</button></div></div>
 {split==='test'&&<><LouisianaComparison/><h2 className="originalTitle">Original {s.tiles} Louisiana tiles</h2></>}
 <p>The AI found <b>{a.tp} of {a.tp+a.fn}</b> buildings cut off in the simulation based on human markings. That’s <b>{percent(a.recall)} recall</b>. The two maps disagree about {a.fp+a.fn} of {s.eligible.toLocaleString('en-US')} buildings with a route before the flood.</p>
 {split==='validation'&&<article className="scoreNote">
  <h2>How did the simpler method compare?</h2>
  <p>It counts a building as cut off whenever the AI thinks the building flooded. The road method checks whether a route to the map edge is still open.</p>
  <p>F1 balances missed cases and false alarms. Higher is better. The simpler method scored <b>{percent(m.flood_only.f1)}</b> and the road method scored <b>{percent(a.f1)}</b>.</p>
 </article>}
 <section className="metrics">
 {[[percent(m.disagreement),'Access disagreement'],[percent(a.precision),'Isolation precision'],[percent(a.recall),'Isolation recall'],[percent(a.f1),'Isolation F1']].map(([v,l])=><div key={l}><span>{l}</span><strong>{v}</strong></div>)}
 </section>
 <section className="evalgrid">
 <article><h2>Buildings that lost access</h2><p>Of {a.tp+a.fn} isolated in the label simulation, the AI detected {a.tp} and missed {a.fn}.</p>
 <div className="bar"><div style={{width:percent(a.recall)}}/></div>
 <div className="between"><span>{a.tp} detected</span><span>{a.fn} missed</span></div>
 <p>It also raised {a.fp} false alarms. {s.dry_lost} buildings classified as dry by SpaceNet lost access in the label simulation.</p></article>
 <article><h2>Reopening up to five roads per tile</h2><p>Unique buildings reconnected in the label simulation across all {s.tiles} tiles.</p>
 {Object.entries({ranked:'By access gain',longest:'By road length',random:'Random mean'}).map(([k,l])=><div key={k} className="comparebar"><span>{l}</span><div><b style={{width:percent(top5[k]/Math.max(...Object.values(top5)))}}/></div><b>{top5[k]}</b></div>)}
 <small>Same predicted candidates. Random mean over 100 trials per tile.</small></article>
 </section>
 <article><h2>Detection metrics</h2><table><thead><tr><th>Task</th><th>Precision</th><th>Recall</th><th>F1</th></tr></thead>
 <tbody>{Object.entries({isolation:'Road method',flood_only:'Simpler method (building flood)',roads:'Flooded roads',buildings:'Flooded buildings',pixels_roads:'Road pixels',pixels_buildings:'Building pixels'}).map(([k,l])=><tr key={k}><td>{l}</td>{['precision','recall','f1'].map(v=><td key={v}>{percent(m[k][v])}</td>)}</tr>)}</tbody></table>
 <p>Trained on 65 German tiles. We used 19 separate German tiles to select the checkpoint and thresholds. Both Louisiana groups were used only for evaluation. Pixel metrics cover mapped infrastructure only.</p></article>
 <footer>These scores compare two simulations. People marked flooding. The app used those markings to check road access to the map edge. We did not verify hospital routes or real road closures.</footer>
 </main>
}
function Explorer({data}){
 const [mode,setMode]=useState('predicted'), [kind,setKind]=useState('singles');
 const [selection,setSelection]=useState(null), [highlight,inspect]=useState(null),[errors,setErrors]=useState(false);
 const buildings=get(data,'buildings'), rs=get(data,'roads');
 const closing=kind==='closures', predicted=mode==='predicted';
 const {total,lost,dryLost,missed,falseAlarms}=tileSummary(buildings,mode);
 const ranking=data.rankings[mode][kind], delta=missed+falseAlarms;
 const error=data.id==='2-18-60' && floodError(buildings);
 const fraction=total ? lost/total : 0;
 const choose=item=>{inspect(null);setSelection(item===selection?null:item);setErrors(false)};
 const clear=()=>{choose(null);setErrors(false)};
 return <main className="explorer">
  <MapView {...{data,mode,selection,highlight,errors}} onInspect={id=>{inspect(id);setSelection(null)}}/>
  <aside>
   <section className="summary">
    <h2>Which buildings are cut off?</h2>
    <div className="switch sources" role="group" aria-label="Source of flood information">
     <button aria-pressed={predicted} onClick={()=>{clear();setMode('predicted')}}>AI estimate</button>
     <button aria-pressed={!predicted} onClick={()=>{clear();setMode('reference')}}>Human-marked answer</button>
    </div>
    <div aria-live="polite" aria-atomic="true">
     <p className="impact"><span><strong>{lost}</strong> of {total} buildings</span> would lose road access to the map edge.</p>
     <div className="bar"><div style={{width:percent(fraction)}}/></div>
     <div className="between bartext"><span>{lost} cut off</span><span>{total-lost} still connected</span></div>
    </div>
    {error&&<div className="floodError"><b>The AI missed flooding.</b> {error}</div>}
   </section>
   <section className="details">
    <p className="scope">We count buildings that had a road out before the flood. We don’t check routes to hospitals.</p>
    <div className="statrow"><Route/>Road sections treated as blocked<b>{rs.filter(r=>r[mode]).length}</b></div>
    <div className="statrow"><Building2/>{predicted?'AI says dry and cut off':'Marked dry and cut off'}<b>{dryLost}</b></div>
    <button className="compare" aria-pressed={errors} onClick={()=>{setSelection(null);inspect(null);setErrors(!errors)}}>
    <GitCompare/>{errors?'Hide differences':'Show access differences'}<strong>{delta}</strong></button>
    {errors&&<p className="detail">Compared with the human-marked answer, the AI missed {missed} buildings and raised {falseAlarms} false alarms.</p>}
   </section>
   <section className="ranking"><div className="between"><h2>Road simulator</h2><Route/></div>
    <p>{closing?'What if an open road is actually blocked? Select a road to see who loses access.':'Select a blocked road or pair to preview which buildings could regain access.'}</p>
    <div className="switch wide">{[['singles','Single roads'],['pairs','Road pairs'],['closures','Closures']].map(([k,l])=><button key={k} aria-pressed={kind===k} onClick={()=>{clear();setKind(k)}}>{l}</button>)}</div>
    {selection&&<div className={closing?'scenario closing':'scenario'}><div className="between"><strong>{selection.count} {closing?'newly cut off':'reconnected'}</strong><button className="reset" onClick={clear}><RotateCcw/>Reset</button></div>
     <small>{lost+(closing?1:-1)*selection.count} cut off after this change. {kind==='pairs'?selection.extra+' require both roads.':''}</small></div>}
    {ranking.length>0?<><div className="between tablehead"><span>Road ID</span><span>{closing?'More buildings cut off':'Buildings reconnected'}</span></div>
    <div className="rows">{ranking.map((item,index)=><button key={item.roads.join()} aria-pressed={item===selection} onClick={()=>choose(item)}>
        <span className="idx">{selection===item?<Check/>:String(index+1).padStart(2,'0')}</span>
        <b>{item.roads.join(' + ')}</b><i><i style={{width:percent(item.count/Math.max(1,ranking[0].count))}}/></i>
        <strong style={{color:closing?'#8d3bb5':'var(--green)'}}>+{item.count}</strong></button>)}</div></>:<p className="empty">{closing?'No additional buildings lose access when one open road closes.':kind==='pairs'?'No pair restores more buildings than the combined individual gains.':'No segments flagged in this scenario.'}</p>}
    <footer>Each change starts from the same flooded roads.</footer>
   </section>
  </aside>
 </main>
}
function App(){
 const [area,setArea]=useState(0),[tab,setTab]=useState('map'),dialog=useRef();
 const data=areas[area];
 const navigate=next=>{setTab(next);window.scrollTo(0,0)};
 return <>
  <header><div className="brand"><svg width="38" height="38" viewBox="0 0 40 40" aria-hidden="true">
  <path d="M4 23 19 7 36 23M4 31 19 16 36 31" stroke="#5be1ca" strokeWidth="4" fill="none" strokeLinejoin="round" strokeLinecap="round"/>
  <circle cx="20" cy="29" r="4" fill="#ff8767"/></svg>Rescue<span>Gap</span></div>
  <nav><button aria-pressed={tab==='map'} onClick={()=>navigate('map')}><MapIcon/>Map explorer</button>
  <button aria-pressed={tab==='eval'} onClick={()=>navigate('eval')}><ChartNoAxesCombined/>Evaluation</button></nav>
  <button className="method" onClick={()=>dialog.current.showModal()}><BookOpen/>How it works</button></header>
  {tab==='map'?<>
   <BenchmarkNote onScores={()=>navigate('eval')}/>
   <div className="toolbar"><label className="select"><MapPin/><select aria-label="Study area" value={area} onChange={e=>setArea(+e.target.value)}>
   {areas.map((a,i)=><option key={a.id} value={i}>{region(a)} · {a.id}</option>)}</select><ChevronDown/></label>
   <span className="tag">{data.split==='test'?'Test tile':'Validation tile'}</span>
   <span className="historical"><History/>{data.split==='test'?'Hurricane Ida · 2021':'Ahr floods · 2021'}</span>
   <button className="export" aria-label="Export GeoJSON" onClick={()=>download(data)}><Download/><span>Export GeoJSON</span></button></div>
   <Explorer key={data.id} data={data}/>
  </>:<Evaluation/>}
  <Warning/>
  <Method dialog={dialog}/>
 </>
}
createRoot(document.getElementById('root')).render(<App/>)
