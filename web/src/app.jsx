import React,{useState,useRef} from 'react';
import {createRoot} from 'react-dom/client';
import {ChartNoAxesCombined,Map as MapIcon,BookOpen,Download,MapPin,ChevronDown,
  TriangleAlert,Route,Building2,GitCompare,RotateCcw,X,Check,History} from 'lucide-react';
import MapView,{isLost} from './map.jsx';
import './style.css';

const {areas,results}=__RESEARCH__;
const percent=n=>n===null?'—':(n*100).toFixed(1)+'%';
const region=d=>d.split==='test'?'Louisiana, US':'Ahr Valley, Germany';
const get=(data,kind)=>data.features.map(f=>f.properties).filter(p=>p.kind===kind);
function BenchmarkNote(){
 const {isolation,flood_only}=results.test.metrics;
 return <section className="benchmark" aria-label="Benchmark limits">
  <p><b>Louisiana test</b> · Recall {percent(isolation.recall)} · Road graph F1 {percent(isolation.f1)} · Building-flood baseline F1 {percent(flood_only.f1)}{flood_only.f1>isolation.f1?' (higher)':''}</p>
  <p>“Cut off” means losing every road path to the tile edge. Hospital routes are outside this test.</p>
 </section>
}
function FloodError({buildings}){
 const cutOff=buildings.filter(b=>b.isolated);
 const falseDry=cutOff.filter(b=>!b.predicted&&b.reference).length;
 if(!falseDry)return null;
 const dry=buildings.filter(b=>!b.reference).length;
 const labelledLoss=buildings.filter(b=>b.reference_isolated).length;
 return <p className="floodError"><b>Model error.</b> Of the {cutOff.length} buildings it flagged as cut off, the model wrongly called {falseDry} dry. SpaceNet marks {buildings.length-dry} of {buildings.length} eligible buildings as flooded ({dry} dry). With the road labels, {labelledLoss} lose access.</p>
}
function download(data){
 const {photos,...geo}=data;
 const url=URL.createObjectURL(new Blob([JSON.stringify(geo)],{type:'application/geo+json'}));
 const el=document.createElement('a');el.href=url;el.download='rescuegap-'+data.id+'.geojson';el.click();
 setTimeout(()=>URL.revokeObjectURL(url),1000);
}
function Method({dialog}){
 return <dialog ref={dialog} onClick={e=>{if(e.target===dialog.current)dialog.current.close()}}>
 <article><div className="between"><div className="eyebrow">Methodology</div><button aria-label="Close methodology" onClick={()=>dialog.current.close()}><X/></button></div>
 <h2>How access is estimated</h2>
 <p>RescueGap asks how a flood detection error changes which buildings appear to lose road access. Each map shows one archived tile from a 2021 flood.</p>
 <h3>1. Estimate flooding</h3><p>A shared ResNet-34 encoder compares aligned images. A U-Net decoder scores mapped roads and buildings. A score of {results.thresholds.roads} or higher flags a road. Scores are uncalibrated. Visible water alone cannot establish passability.</p>
 <h3>2. Test access</h3><p>Each building connects to its nearest mapped road if it is within 60 metres. That road must stay open and lead to a tile edge along open roads. White rings mark exits. Only buildings with pre-flood access can lose it. The graph does not check routes to hospitals or travel beyond the tile.</p>
 <h3>3. Compare scenarios</h3><p>Model uses the network’s flood scores. Labels uses SpaceNet flood annotations. Both treat flooded segments as blocked. The image switch changes the photograph only. Select a road or pair to preview the buildings regained in that scenario. Closures tests one assumed-open road at a time and lists those whose loss would isolate more buildings.</p>
 <p>Historical research prototype. Field verification is essential. Do not use for navigation, dispatch or safety decisions.</p>
 <footer>Adapted from <a href="https://spacenet.ai/sn8-challenge/" target="_blank" rel="noreferrer">SpaceNet 8</a> by SpaceNet Partners, Maxar and OpenStreetMap contributors under <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer">CC BY-SA 4.0</a>. Imagery resampled, overlays and estimates added. <a href="https://github.com/radhika23s/RescueGap" target="_blank" rel="noreferrer">Source on GitHub</a></footer>
 </article></dialog>
}
function Evaluation(){
 const [split,set]=useState('test');
 const {metrics:m,sample:s,top5}=results[split],a=m.isolation;
 return <main className="evaluation">
 <div className="between evalhead"><div><div className="eyebrow">Spatial holdout · 2021 floods</div>
 <h1>Where did the model lose track?</h1></div>
 <div className="switch"><button aria-pressed={split==='test'} onClick={()=>set('test')}>Louisiana test</button><button aria-pressed={split==='validation'} onClick={()=>set('validation')}>Germany validation</button></div></div>
 <p>The model disagreed with the label-based access simulation for <b>{a.fp+a.fn} of {s.eligible.toLocaleString('en-US')}</b> eligible buildings across {s.tiles} tiles. Both simulations use the same road network.</p>
 <section className="metrics">
 {[[percent(m.disagreement),'Access disagreement'],[percent(a.precision),'Isolation precision'],[percent(a.recall),'Isolation recall'],[percent(a.f1),'Isolation F1']].map(([v,l])=><div key={l}><span>{l}</span><strong>{v}</strong></div>)}
 </section>
 <section className="evalgrid">
 <article><h2>Buildings that lost access</h2><p>Of {a.tp+a.fn} isolated in the label simulation, the model detected {a.tp} and missed {a.fn}.</p>
 <div className="bar"><div style={{width:percent(a.recall)}}/></div>
 <div className="between"><span>{a.tp} detected</span><span>{a.fn} missed</span></div>
 <p>It also raised {a.fp} false alarms. {s.dry_lost} buildings classified as dry by SpaceNet lost access in the label simulation.</p></article>
 <article><h2>Reopening up to five roads per tile</h2><p>Unique buildings reconnected in the label simulation across all {s.tiles} tiles.</p>
 {Object.entries({ranked:'By access gain',longest:'By road length',random:'Random mean'}).map(([k,l])=><div key={k} className="comparebar"><span>{l}</span><div><b style={{width:percent(top5[k]/Math.max(...Object.values(top5)))}}/></div><b>{top5[k]}</b></div>)}
 <small>Same predicted candidates. Random mean over 100 trials per tile.</small></article>
 </section>
 <article><h2>Detection metrics</h2><table><thead><tr><th>Task</th><th>Precision</th><th>Recall</th><th>F1</th></tr></thead>
 <tbody>{Object.entries({isolation:'Access loss',flood_only:'Building flood as access proxy',roads:'Flooded roads',buildings:'Flooded buildings',pixels_roads:'Road pixels',pixels_buildings:'Building pixels'}).map(([k,l])=><tr key={k}><td>{l}</td>{['precision','recall','f1'].map(v=><td key={v}>{percent(m[k][v])}</td>)}</tr>)}</tbody></table>
 <p>Trained on 65 German tiles. Thresholds and the checkpoint were selected on 19 separate German tiles. The 64 Louisiana tiles were held out for testing. Pixel metrics cover mapped infrastructure only.</p></article>
 <footer>Reference access is simulated from flood labels. No independent road closure or rescue records were used.</footer>
 </main>
}
function Explorer({data}){
 const [mode,setMode]=useState('predicted'), [kind,setKind]=useState('singles');
 const [selection,setSelection]=useState(null), [highlight,inspect]=useState(null),[errors,setErrors]=useState(false);
 const bs=get(data,'buildings').filter(p=>p.eligible), rs=get(data,'roads');
 const closing=kind==='closures';
 const lost=bs.filter(p=>isLost(p,mode)), ranking=data.rankings[mode][kind];
 const delta=bs.filter(p=>p.isolated!==p.reference_isolated).length;
 const choose=item=>{inspect(null);setSelection(item===selection?null:item);setErrors(false)};
 const clear=()=>{choose(null);setErrors(false)};
 const issue=bs.filter(p=>!p.isolated&&p.reference_isolated).length;
 return <main className="explorer">
  <MapView {...{data,mode,selection,highlight,errors}} onInspect={id=>{inspect(id);setSelection(null)}}/>
  <aside>
   <section className="summary">
    <div className="between"><h2>Access impact</h2>
    <div className="switch"><button aria-pressed={mode==='predicted'} onClick={()=>{clear();setMode('predicted')}}>Model</button>
    <button aria-pressed={mode==='reference'} onClick={()=>{clear();setMode('reference')}}>Labels</button></div></div>
    <div className="impact"><strong>{lost.length}</strong><span>of {bs.length} eligible buildings<br/>cut off in this simulation</span></div>
    <div className="bar"><div style={{width:percent(lost.length/bs.length)}}/></div>
    <div className="between bartext"><span>{percent(lost.length/bs.length)} isolated</span><span>{bs.length-lost.length} connected</span></div>
    <div className="statrow"><Route/>Assumed blocked segments<b>{rs.filter(r=>r[mode]).length}</b></div>
    <div className="statrow"><Building2/>{mode==='predicted'?'Predicted dry and isolated':'Labelled dry and isolated'}<b>{lost.filter(b=>!b[mode]).length}</b></div>
    {data.id==='2-18-60'&&<FloodError buildings={bs}/>}
    <button className="compare" aria-pressed={errors} onClick={()=>{setSelection(null);inspect(null);setErrors(!errors)}}>
    <GitCompare/>{errors?'Hide differences':'Show access differences'}<strong>{delta}</strong></button>
    {errors&&<p className="detail">{issue} missed buildings and {delta-issue} false alarms compared with the label simulation.</p>}
   </section>
   <section className="ranking"><div className="between"><h2>Road simulator</h2><Route/></div>
    <p>{closing?'What if an open road is actually blocked? Select a road to see who loses access.':'Select a blocked road or pair to preview which buildings could regain access.'}</p>
    <div className="switch wide">{[['singles','Single roads'],['pairs','Road pairs'],['closures','Closures']].map(([k,l])=><button key={k} aria-pressed={kind===k} onClick={()=>{clear();setKind(k)}}>{l}</button>)}</div>
    {selection&&<div className={closing?'scenario closing':'scenario'}><div className="between"><strong>{selection.count} {closing?'newly isolated':'reconnected'}</strong><button className="reset" onClick={clear}><RotateCcw/>Reset</button></div>
     <small>{lost.length+(closing?1:-1)*selection.count} isolated after this change. {kind==='pairs'?selection.extra+' require both roads.':''}</small></div>}
    {ranking.length>0?<><div className="between tablehead"><span>Road ID</span><span>{closing?'Additional isolated buildings':'Buildings regained'}</span></div>
    <div className="rows">{ranking.map((item,index)=><button key={item.roads.join()} aria-pressed={item===selection} onClick={()=>choose(item)}>
        <span className="idx">{selection===item?<Check/>:String(index+1).padStart(2,'0')}</span>
        <b>{item.roads.join(' + ')}</b><i><i style={{width:percent(item.count/Math.max(1,ranking[0].count))}}/></i>
        <strong style={{color:closing?'#8d3bb5':'var(--green)'}}>+{item.count}</strong></button>)}</div></>:<p className="empty">{closing?'No additional buildings lose access when one open road closes.':kind==='pairs'?'No pair restores more buildings than the combined individual gains.':'No segments flagged in this scenario.'}</p>}
    <footer>Only buildings with pre-flood access count. Each scenario starts from the same flooded network.</footer>
   </section>
  </aside>
 </main>
}
function App(){
 const [area,setArea]=useState(0),[tab,setTab]=useState('map'),dialog=useRef();
 const data=areas[area];
 return <>
  <header><div className="brand"><svg width="38" height="38" viewBox="0 0 40 40" aria-hidden="true">
  <path d="M4 23 19 7 36 23M4 31 19 16 36 31" stroke="#5be1ca" strokeWidth="4" fill="none" strokeLinejoin="round" strokeLinecap="round"/>
  <circle cx="20" cy="29" r="4" fill="#ff8767"/></svg>Rescue<span>Gap</span></div>
  <nav><button aria-pressed={tab==='map'} onClick={()=>setTab('map')}><MapIcon/>Map explorer</button>
  <button aria-pressed={tab==='eval'} onClick={()=>setTab('eval')}><ChartNoAxesCombined/>Evaluation</button></nav>
  <button className="method" onClick={()=>dialog.current.showModal()}><BookOpen/>Methodology</button></header>
  <BenchmarkNote/>
  {tab==='map'?<>
   <div className="toolbar"><label className="select"><MapPin/><select aria-label="Study area" value={area} onChange={e=>setArea(+e.target.value)}>
   {areas.map((a,i)=><option key={a.id} value={i}>{region(a)} · {a.id}</option>)}</select><ChevronDown/></label>
   <span className="tag">{data.split==='test'?'Test tile':'Validation tile'}</span>
   <span className="historical"><History/>{data.split==='test'?'Hurricane Ida · 2021':'Ahr floods · 2021'}</span>
   <button className="export" aria-label="Export GeoJSON" onClick={()=>download(data)}><Download/><span>Export GeoJSON</span></button></div>
   <Explorer key={data.id} data={data}/>
   <div className="notice"><TriangleAlert/>Historical simulation · Verify road conditions in the field. Do not use for navigation.</div>
  </>:<Evaluation/>}
  <Method dialog={dialog}/>
 </>
}
createRoot(document.getElementById('root')).render(<App/>)
