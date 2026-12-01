const fs=require('fs');
const html=fs.readFileSync(process.argv[2]||require('path').join(__dirname,'..','index.html'),'utf8');
const js=html.match(/<script>([\s\S]*?)<\/script>\s*<\/body>/)[1];
globalThis.__HEADLESS=true;
eval(js);
const IF=globalThis.__IF;
function play(map,f1,f2,seed,maxT=2400){
  IF.setRnd(IF.rng(seed));
  IF.newGame({map,players:[{faction:f1,ai:true,diff:'normal'},{faction:f2,ai:true,diff:'normal'}],credits:5000,seed:7,human:-1});
  const G=IF.getG();
  while(!G.over&&G.time<maxT)IF.update(1/30);
  const alive=G.players.filter(p=>p.alive);
  let w=alive.length===1?alive[0].id:-1;
  if(w<0){const val=p=>G.ents.filter(e=>e.owner===p.id).reduce((s,e)=>s+(e.kind==='unit'?e.st.cost:e.d.cost+500),0);w=val(G.players[0])>val(G.players[1])?0:1;}
  return {w,t:G.time,timeout:alive.length!==1,st:G.players.map(p=>({...p.stats,b:Object.values(p.bcount).reduce((a,b)=>a+b,0)}))};
}
module.exports={play,IF};
if(require.main===module){
  const t0=Date.now();const r=play(+process.argv[3]||0,process.argv[4]||'accord',process.argv[5]||'union',+process.argv[6]||1);
  console.log(JSON.stringify(r),'ms',Date.now()-t0);
}
