const fs=require('fs');const html=fs.readFileSync(process.argv[2]||require('path').join(__dirname,'..','index.html'),'utf8');
const js=html.match(/<script>\n(\{[\s\S]*?)<\/script>\s*<\/body>/)[1];globalThis.__HEADLESS=true;eval(js);
const IF=globalThis.__IF;const P=(f)=>({faction:f,ai:true,diff:'normal'});
for(const mi of [0,2,3]){
  const def=IF.MAPS[mi],m=IF.buildMap(def,7),n=m.ter.length,S=def.size||64;
  const d={name:'Copy '+def.name,desc:'t',size:S,sym:1,ter:m.ter,elev:m.elev,ramp:m.ramp,road:m.road,ore:m.oreMax,forest:m.forest,starts:m.starts};
  const md=JSON.parse(JSON.stringify(IF.encodeMapData(d)));const bytes=JSON.stringify(md).length;
  const i=IF.registerMap(md);const m2=IF.buildMap(IF.MAPS[i],7);let diff=0;for(let k=0;k<n;k++)if(m2.ter[k]!==m.ter[k]||m2.elev[k]!==m.elev[k]||m2.ramp[k]!==m.ramp[k]||Math.abs(m2.oreMax[k]-m.oreMax[k])>25)diff++;
  IF.setRnd(IF.rng(3));const players=m.starts.slice(0,Math.min(4,m.starts.length)).map((_,k)=>P(['accord','union','syndicate'][k%3]));
  IF.newGame({map:i,mode:'skirmish',players,credits:5000,seed:7,human:-1,events:'normal'});const G=IF.getG();
  while(!G.over&&G.time<2400)IF.update(1/30);
  console.log(def.name,'json',bytes,'bytes; layer diffs',diff,'; players',players.length,'; min',(G.time/60).toFixed(1),'alive',G.players.filter(p=>p.alive&&!p.neutral).map(p=>p.fac).join(','));
}
