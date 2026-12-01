const fs=require('fs');const html=fs.readFileSync(process.argv[2]||require('path').join(__dirname,'..','index.html'),'utf8');const js=html.match(/<script>\n(\{[\s\S]*?)<\/script>\s*<\/body>/)[1];globalThis.__HEADLESS=true;
eval(js.replace('globalThis.__IF={','globalThis.__IF={findPath,'));const IF=globalThis.__IF;
for(let mi=0;mi<IF.MAPS.length;mi++){const d=IF.MAPS[mi];const n=Math.min(d.players,2);IF.setRnd(IF.rng(1));
  IF.newGame({map:mi,mode:d.modes.includes('royale')?'royale':'skirmish',players:[...Array(d.players===10?10:2)].map((_,i)=>({faction:'accord',ai:true,diff:'normal'})),credits:5000,seed:7,human:-1,events:'off'});
  const G=IF.getG();const ps=G.players.filter(p=>!p.neutral);const a=ps[0].start,b=ps[ps.length-1].start;
  const p=IF.findPath(a.x+1,a.y+4,b.x+1,b.y+4);const last=p&&p[p.length-1];console.log(mi,d.name,'path',p?p.length:null,'end',last!==undefined?[last%G.ter.length**0?0:0, last%(d.size||64),Math.floor(last/(d.size||64))]:null,'goal',[b.x+1,b.y+4]);}
