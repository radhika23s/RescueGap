import fs from 'node:fs';
import {build} from 'esbuild';
import {pilotSamples} from './src/explain.mjs';

const read = p=>fs.readFileSync(p,'utf8');
const data = name=>JSON.parse(read('../examples/'+name));
const ids=data('areas.json');
const closures=data('closures.json');
const results=data('results.json');
const louisiana=pilotSamples(results, data('phase3/comparison.json'));
const areas=ids.map(id=>{
  const d=data(id+'.geojson');
  if(d.id!==id) throw new Error('Invalid area ID');
  for(const mode of ['predicted','reference']) d.rankings[mode].closures=closures[id][mode];
  d.photos=['before','after'].map(when=>'data:image/webp;base64,'+
     fs.readFileSync('../examples/'+id+'-'+when+'.webp').toString('base64'));
  return d;
});
fs.mkdirSync('dist',{recursive:true});
const bundle=await build({
  entryPoints:['src/app.jsx'], bundle:true, minify:true, write:false, outfile:'dist/main.js',
  define:{__RESEARCH__:JSON.stringify({areas,results,louisiana})},
  loader:{'.woff2':'dataurl','.png':'dataurl'},legalComments:'inline',target:'es2020'
});
const [js,css]=['js','css'].map(ext=>bundle.outputFiles.find(f=>f.path.endsWith('.'+ext)).text);
const licenses=['react','react-dom','scheduler','lucide-react','leaflet',
   '@fontsource-variable/manrope','@fontsource-variable/ibm-plex-sans']
  .map(name=>name+'\n'+read('node_modules/'+name+'/LICENSE')).join('\n\n');
const html=read('src/index.html').replace('/*CSS*/',()=>css)
  .replace('/*APP*/',()=>js.replaceAll('</script','<\\/script'))
  .replace('<!--LICENSES-->',()=>'<!--\n'+licenses.replaceAll('--','–')+'\n-->');
fs.writeFileSync('dist/index.html',html);
console.log('Built a standalone interactive map with',areas.length,'areas');
