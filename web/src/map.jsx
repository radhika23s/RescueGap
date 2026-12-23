import React,{useEffect,useRef,useState} from 'react';
import L from 'leaflet';
import 'leaflet/dist/leaflet.css';
import {Plus,Minus,Maximize,Layers,EyeOff,X,ChevronsLeftRight,LocateFixed} from 'lucide-react';

const colors={open:'#5af5de',lost:'#ff8160',road:'#ffbe48',back:'#b9ff44',unknown:'#d3d8e0',missed:'#d4a4ff'};
const point=([x,y])=>[y,x];
const keyOf=(f)=>f.properties.id;
const isLost=(p,mode)=>mode==='predicted'?p.isolated:p.reference_isolated;
const words=(p,mode)=>{
 if(p.kind==='roads')return (p[mode]?'Assumed blocked':'Assumed open')+' · '+Math.round(p.length_m)+' m';
 if(p.kind==='exits')return 'Tile boundary exit';
 return !p.eligible?'Access unknown':isLost(p,mode)?'Cut off in this simulation':'Connected to the map edge';
};
export default function MapView({data,mode,selection,highlight,onInspect,errors}){
 const accent=selection?.closure?'#ec91ff':colors.back;
 const host=useRef(), map=useRef(), photos=useRef(), home=useRef(), layer=useRef();
 const [base,setBase]=useState('After'), [show,setShow]=useState(true), [divide,setDivide]=useState(50);

 useEffect(()=>{
   const [west,south,east,north]=data.bounds;
   const bounds=L.latLngBounds([south,west],[north,east]);
   const m=L.map(host.current,{attributionControl:false,zoomControl:false,zoomSnap:0,zoomDelta:.5,
     zoomAnimation:false,fadeAnimation:false, maxZoom:21,minZoom:14,maxBounds:bounds.pad(.045),maxBoundsViscosity:1});
   map.current=m;
   home.current=(fit=false)=>{
     m.invalidateSize();
     const z=m.getBoundsZoom(bounds,false), fill=m.getBoundsZoom(bounds,true);
     m.setMinZoom(z-.3);
     m.setView(bounds.getCenter(),fit?z-.05:Math.min(fill+.005,z+.69),{animate:false});
   };
   home.current();
   photos.current=data.photos.map((photo,i)=>L.imageOverlay(photo,bounds,{className:'photo',zIndex:i+1}).addTo(m));
   layer.current=L.layerGroup().addTo(m);
   L.control.scale({imperial:false,position:'bottomright'}).addTo(m);
   const observer=new ResizeObserver(()=>home.current());
   observer.observe(host.current);
   return ()=>{observer.disconnect();m.remove()};
 },[data]);
 useEffect(()=>{
    const [before,after]=photos.current;
    before.setOpacity(base==='After'?0:1);
    after.setOpacity(base==='Before'?0:1);
    const updateSplit=()=>{
      const frame=host.current.getBoundingClientRect(), rect=after.getElement().getBoundingClientRect();
      const edge=frame.left+frame.width*divide/100-rect.left;
      after.getElement().style.clipPath=base==='Compare'?'inset(0 0 0 '+Math.max(0,edge)+'px)':'none';
    };
    updateSplit();
    const m=map.current;
    m.on('move zoom resize',updateSplit);
    return ()=>m.off('move zoom resize',updateSplit);
 },[base,divide,data]);
 useEffect(()=>{
    const g=layer.current.clearLayers();
    if(!show)return;
    const selected=new Set(selection?.roads||[]),reconnected=new Set(selection?.buildings||[]);
    const paths={};
    for(const f of data.features){
      const p=f.properties,id=p.id,coords=f.geometry.coordinates;
      const isRoad=p.kind==='roads',isBuilding=p.kind==='buildings',active=highlight===id||selected.has(id);
      let obj;
      if(isRoad){
        const blocked=p[mode];
        const path=coords.map(point);
        const stroke=active?6:blocked?4:2.3;
        L.polyline(path,{weight:stroke+2.5,color:'#0f1924',opacity:.75,interactive:false}).addTo(g);
        obj=L.polyline(path,{weight:stroke,color:active?accent:blocked?colors.road:'#e3ebf1',
           opacity:active||blocked?1:.76,dashArray:blocked&&!active?'9 5':null});
      }else if(isBuilding){
        const lost=isLost(p,mode);
        let color=p.eligible?(lost?colors.lost:colors.open):colors.unknown;
        if(errors&&!p.eligible)color='#52616a';
        if(errors&&p.eligible)color=p.isolated===p.reference_isolated?'#91a6b0':p.isolated?colors.lost:colors.missed;
        if(reconnected.has(id))color=accent;
        obj=L.polygon(coords.map(r=>r.map(point)),{color:active?'white':color,weight:active?3:1.5,
          fillColor:color,fillOpacity:reconnected.has(id)?.93:!p.eligible?.13:lost?.70:.36});
      }else{
        obj=L.circleMarker(point(coords),{radius:5,weight:2,color:'#fff',fillColor:'#1e3342',fillOpacity:1});
      }
      obj.bindTooltip(id+' · '+words(p,mode),{sticky:true,direction:'top',opacity:1});
      obj.on('click',()=>{onInspect(id)});
      obj.addTo(g);
      paths[id]=obj;
    }
    for(const id of selected)paths[id]?.bringToFront();
    if(highlight)paths[highlight]?.bringToFront();
    const selectedPaths=[...selected].map(id=>paths[id]).filter(Boolean);
    if(selection&&selectedPaths.length){
      const group=L.featureGroup([...selectedPaths,...selection.buildings.map(id=>paths[id])]);
      if(!map.current.getBounds().pad(-.1).contains(group.getBounds()))
        map.current.fitBounds(group.getBounds(),{padding:[65,85],maxZoom:18.6,animate:false});
    }
 },[show,selection,mode,data,highlight,errors]);
 useEffect(()=>{setShow(true);if(!selection)home.current()},[selection,mode,errors]);
 const inspected=data.features.find(f=>keyOf(f)===highlight)?.properties;
 const legend=errors?[[colors.missed,'Missed'],[colors.lost,'False alarm'],['#91a6b0','Agreement']]:
   [[colors.lost,'Cut off'],[colors.open,'Connected'],[colors.unknown,'Unknown']];
 return <section className="mapArea" aria-label="Interactive satellite map">
  <div ref={host} className="leaf"/>
  <div className="mapTop">
   <div className="lightSwitch floating">{['Before','After','Compare'].map(label=>
    <button key={label} aria-pressed={label===base} onClick={()=>setBase(label)}>{label}</button>)}</div>
   <button className="floating iconButton" title={show?'Hide overlays':'Show overlays'} aria-label={show?'Hide overlays':'Show overlays'} onClick={()=>setShow(!show)}>{show?<Layers/>:<EyeOff/>}</button>
  </div>
  {base==='Compare'&&<div className="divider" style={{left:divide+'%'}}/>}
  {base==='Compare'&&<div className="wipe floating"><ChevronsLeftRight/><input aria-label="Before and after split" type="range" min="0" max="100" value={divide} onChange={e=>setDivide(+e.target.value)}/></div>}
  <div className="tools floating">
   <button title="Zoom in" aria-label="Zoom in" onClick={()=>map.current.zoomIn(.5)}><Plus/></button>
   <button title="Zoom out" aria-label="Zoom out" onClick={()=>map.current.zoomOut(.5)}><Minus/></button>
   <button title="Fit full tile" aria-label="Fit full tile" onClick={()=>home.current(true)}><Maximize/></button>
   <button title="Reset view" aria-label="Reset view" onClick={()=>home.current()}><LocateFixed/></button>
  </div>
  {show&&<div className="legend floating">
    {legend.map(([color,txt])=><span key={txt}><i style={{background:color}}/>{txt}</span>)}
    <span><b/>Blocked</span>{selection&&<span><i style={{background:accent}}/>{selection.closure?'New loss':'Reopening'}</span>}
  </div>}
  {inspected&&show&&<div className="inspect floating"><div><strong>{inspected.id}</strong> · {words(inspected,mode)}
    {inspected.kind!=='exits'&&<small>AI estimate {inspected.predicted?'flooded':'dry'} (score {inspected.score.toFixed(2)}) · Marked {inspected.reference?'flooded':'dry'}</small>}
    {inspected.kind==='buildings'&&<small>Nearest road {inspected.frontage||'unknown'} · {inspected.eligible?(inspected.reference_isolated===inspected.isolated?'Both maps agree on access':'Maps disagree on access'):'Access unknown'}</small>}
   </div><button title="Close details" aria-label="Close details" onClick={()=>{onInspect(null)}}><X/></button></div>}
  <div className="credit">SpaceNet 8 · Maxar · © OpenStreetMap contributors · <a href="https://creativecommons.org/licenses/by-sa/4.0/" target="_blank" rel="noreferrer">CC BY-SA 4.0</a></div>
 </section>
}
