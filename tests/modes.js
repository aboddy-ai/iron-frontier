const fs=require('fs');const html=fs.readFileSync(process.argv[2]||require('path').join(__dirname,'..','index.html'),'utf8');
const js=html.match(/<script>\n(\{[\s\S]*?)<\/script>\s*<\/body>/)[1];globalThis.__HEADLESS=true;eval(js);
const IF=globalThis.__IF;
function run(name,cfg,maxT=2400){IF.setRnd(IF.rng(cfg.seed2||3));const t0=Date.now();IF.newGame(cfg);const G=IF.getG();const evs={};let lastEv=null;
  while(!G.over&&G.time<maxT){IF.update(1/30);if(G.ev.last&&G.ev.last!==lastEv){lastEv=G.ev.last;evs[lastEv]=(evs[lastEv]||0)+1;}}
  const alive=G.players.filter(p=>p.alive&&!p.neutral).map(p=>p.fac+p.id);
  const conv=G.ents.filter(e=>e.type==='convoy').length, depots=G.ents.filter(e=>e.type==='depot').length,hqs=G.ents.filter(e=>e.type==='hq').length,raid=G.ents.filter(e=>e.owner===G.neutral).length;
  console.log(name.padEnd(10),'min',(G.time/60).toFixed(1),'alive',alive.join(','),'| conv',conv,'depots',depots,'hqs',hqs,'raiders',raid,'| events',JSON.stringify(evs),'|',((Date.now()-t0)/1000).toFixed(1)+'s');
  return G;}
const P=(f,o={})=>Object.assign({faction:f,ai:true,diff:'normal'},o);
run('skirmish',{map:0,players:[P('accord'),P('union')],credits:5000,seed:7,human:-1,events:'off'});
run('events',{map:1,players:[P('accord'),P('syndicate')],credits:5000,seed:7,human:-1,events:'frequent'});
run('glacier',{map:5,players:[P('union'),P('syndicate')],credits:5000,seed:7,human:-1,events:'frequent'});
run('supply',{map:4,mode:'supply',players:[P('accord'),P('union')],credits:5000,seed:7,human:-1,events:'normal'});
const R1=[{type:'rifle',fac:'union'},{type:'rocket',fac:'syndicate'},{type:'tank',fac:'accord'},{type:'special',fac:'union'},{type:'scout',fac:'syndicate'}];
const R2=[{type:'rifle',fac:'syndicate'},{type:'rocket',fac:'accord'},{type:'tank',fac:'union'},{type:'special',fac:'accord'},{type:'arty',fac:'syndicate'}];
run('draft',{map:2,mode:'draft',players:[P('accord',{roster:R1}),P('union',{roster:R2})],credits:5000,seed:7,human:-1,events:'normal'});
const fl=['accord','union','syndicate'];
run('royale',{map:6,mode:'royale',players:[...Array(10)].map((_,i)=>P(fl[i%3])),credits:4000,seed:7,human:-1,events:'frequent'},3000);
