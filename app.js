const $=id=>document.getElementById(id);
const api=()=>window.pywebview.api;
const T={
en:{signin:"Sign in",notin:"Click to sign in",signed:"Signed in",authno:"Microsoft: not signed in",authok:"Microsoft: connected",play:"Play",instances:"Instances",modb:"Mod Browser",skins:"Skins",settings:"Settings",change:"Change image",reset:"Reset",instance:"Instance",playtime:"Playtime",skin:"Your skin",create:"Create",soon:"Coming soon.",memory:"Memory",java:"Java path",auto:"Automatic",language:"Language",colors:"Colors",accent:"Accent",glow:"Glow",window:"Window size",paste:"Sign in using your browser, then paste the complete address from the address bar here:",cancel:"Cancel",ready:"Ready to play",running:"Minecraft is running",update:"Downloading update…",install:"Installing…",name:"Instance name",task:"New task…",noserver:"No saved servers yet. Add one in Minecraft under Multiplayer.",offline:"offline",none:"No instance yet. Create one under Instances.",mods:"Mods folder",remove:"Remove",ask:"Remove this instance from the list? Worlds and mods stay on disk.",upd:v=>`Version ${v} is available. Update now?`},
de:{signin:"Anmelden",notin:"Zum Anmelden klicken",signed:"Angemeldet",authno:"Microsoft: nicht angemeldet",authok:"Microsoft: verbunden",play:"Spielen",instances:"Instanzen",modb:"Mod Browser",skins:"Skins",settings:"Einstellungen",change:"Bild ändern",reset:"Zurücksetzen",instance:"Instanz",playtime:"Spielzeit",skin:"Dein Skin",create:"Erstellen",soon:"Kommt bald.",memory:"Arbeitsspeicher",java:"Java-Pfad",auto:"Automatisch",language:"Sprache",colors:"Farben",accent:"Akzent",glow:"Leuchten",window:"Fenstergröße",paste:"Melde dich im Browser an und füge danach die komplette Adresse aus der Adresszeile hier ein:",cancel:"Abbrechen",ready:"Bereit zum Spielen",running:"Minecraft läuft",update:"Lade Update…",install:"Installiere…",name:"Name der Instanz",task:"Neue Aufgabe…",noserver:"Noch keine gespeicherten Server. Füge in Minecraft unter Mehrspieler einen hinzu.",offline:"offline",none:"Noch keine Instanz. Erstelle eine unter Instanzen.",mods:"Mods-Ordner",remove:"Entfernen",ask:"Instanz aus der Liste entfernen? Welten und Mods bleiben gespeichert.",upd:v=>`Version ${v} ist da. Jetzt aktualisieren?`}};
let S={lang:"en",todos:[],ram:4},list=[],servers=null,cur="",user=null,busy=false,status="ready",tab=0,skinData=null;
const t=k=>T[S.lang][k];
const el=(tag,cls,text)=>{const e=document.createElement(tag);if(cls)e.className=cls;if(text!=null)e.textContent=text;return e};
const set=(k,v)=>{S[k]=v;api().set_setting(k,v)};
const current=()=>list.find(x=>x.id===cur);

// Navigation
const icons=['<path d="M7 4l13 8-13 8z"/>','<path d="M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z"/>','<circle cx="11" cy="11" r="7"/><path d="M20 20l-4-4"/>','<circle cx="12" cy="8" r="4"/><path d="M4 21c1-5 15-5 16 0"/>','<path d="M4 7h16M4 17h16"/><circle cx="9" cy="7" r="2.5"/><circle cx="15" cy="17" r="2.5"/>'];
const names=["play","instances","modb","skins","settings"];
function drawNav(){$("nav").replaceChildren(...names.map((n,i)=>{const b=el("button",i===tab?"on":"");b.innerHTML=`<svg viewBox="0 0 24 24">${icons[i]}</svg>`;b.append(t(n));b.onclick=()=>open_(i);return b}))}
function open_(i){if(i===4){$("over").hidden=false;return}tab=i;$("playtab").hidden=i!==0;$("instpage").hidden=i!==1;$("soon").hidden=i<2;$("soontitle").textContent=t(names[i]);drawNav();if(i<2)api().refresh()}

// Instanzen
function scenery(i){const c=[["#ff9a76","#6b4e9b","#2f6b4f","#1d4234"],["#5ec8ff","#1c2f6b","#475569","#1e293b"],["#9bdcff","#3b82c4","#4f9d45","#2e6b2e"],["#ffc2dc","#8b6fd0","#d9739f","#7a3d63"]][i%4];
 let s="";[[c[2],170,.7],[c[3],215,1]].forEach(([col,base,o],k)=>{for(let x=0;x<25;x++){const y=base+Math.round(Math.sin(x*.7+k*2)*2+Math.sin(x*.3))*16;s+=`<rect x="${x*32}" y="${y}" width="33" height="${320-y}" fill="${col}" opacity="${o}"/>`}});
 $("scene").style.background=`linear-gradient(${c[1]},${c[0]})`;$("scene").innerHTML=`<svg viewBox="0 0 800 300" preserveAspectRatio="xMidYMid slice">${s}</svg>`}
const hours=s=>s<3600?Math.floor(s/60)+" min":(s/3600).toFixed(1)+" h";
function show(){const x=current(),i=list.indexOf(x);
 $("name").textContent=x?x.name:"Cute Launcher";["ver","loader","modbadge"].forEach(id=>$(id).hidden=!x);
 if(x){$("ver").textContent=x.version;$("loader").textContent=x.loader;$("modbadge").textContent="Mods: "+x.mods;$("pick").value=x.id}
 $("time").textContent=x?hours(x.playtime):"–";$("mods").textContent=x?x.mods:"–";$("bgreset").hidden=!(x&&x.image);
 if(x&&x.image){const im=new Image();im.src=x.image;$("scene").replaceChildren(im)}else scenery(Math.max(i,0));
 $("play").disabled=busy||!x;$("pick").disabled=busy;drawStatus()}
function drawStatus(){$("msg").textContent=status==="ready"&&!current()?t("none"):(T[S.lang][status]||status)}
function select(id){cur=id;set("last",id);show()}
function drawList(){$("ilist").replaceChildren(...list.map(x=>{const c=el("div","card row2"),info=el("div");
 info.append(el("b",null,x.name),el("br"),el("small",null,`${x.version} · ${x.loader} · Mods: ${x.mods}`));info.style.cursor="pointer";info.onclick=()=>{select(x.id);open_(0)};
 const m=el("button",null,t("mods"));m.onclick=()=>api().open_mods(x.id);c.append(info,m);
 if(x.own){const r=el("button",null,t("remove"));r.onclick=()=>{if(confirm(t("ask")))api().remove_instance(x.id)};c.append(r)}return c}))}
$("pick").onchange=e=>select(e.target.value);
$("play").onclick=()=>current()&&api().play(cur,null);
$("create").onsubmit=e=>{e.preventDefault();api().create_instance($("iname").value,$("iver").value,$("iloader").value);$("iname").value=""};

// Hintergrundbild (verkleinert gespeichert)
$("bg").onchange=e=>{const f=e.target.files[0],id=cur;e.target.value="";if(!f||!current())return;const u=URL.createObjectURL(f),im=new Image();
 im.onload=()=>{const k=Math.min(1,1280/im.width),c=el("canvas");c.width=im.width*k;c.height=im.height*k;c.getContext("2d").drawImage(im,0,0,c.width,c.height);URL.revokeObjectURL(u);api().set_background(id,c.toDataURL("image/jpeg",.85))};im.src=u};
$("bgreset").onclick=()=>api().set_background(cur,null);

// Server
function drawServers(){if(!servers)return;
 if(!servers.length){$("servers").replaceChildren(el("div","card mut",t("noserver")));return}
 $("servers").replaceChildren(...servers.map(s=>{const d=el("div","card srv"),dot=el("span","online"),info=el("div"),j=el("button","join","Join");
  if(s.players==null)dot.style.background="#666";info.append(el("b",null,s.name),el("br"),el("small",null,s.address));
  j.disabled=busy||!current();j.onclick=()=>{document.querySelector("main").scrollTop=0;api().play(cur,s.address)};
  d.append(dot,info,el("small",null,s.players==null?t("offline"):"👥 "+s.players.toLocaleString(S.lang)),j);return d}))}

// To-do
const saveTodos=()=>set("todos",S.todos);
function drawTodos(){$("todos").replaceChildren(...S.todos.map((x,i)=>{const r=el("div","todo"+(x.d?" done":"")),c=el("input"),s=el("span",null,x.t),del=el("button",null,"✕");
 c.type="checkbox";c.checked=x.d;c.onchange=()=>{x.d=c.checked;saveTodos();drawTodos()};
 s.contentEditable=true;s.oninput=()=>{x.t=s.textContent};s.onblur=saveTodos;s.onkeydown=e=>{if(e.key==="Enter"){e.preventDefault();s.blur()}};
 del.onclick=()=>{S.todos.splice(i,1);saveTodos();drawTodos()};r.append(c,s,del);return r}))}
$("add").onsubmit=e=>{e.preventDefault();const v=$("newtodo").value.trim();if(v){S.todos.push({t:v,d:false});$("newtodo").value="";saveTodos();drawTodos()}};

// Einstellungen
const themes={Emerald:["#10b981","#0f766e","#5b3fc4"],Sakura:["#ec4899","#be185d","#7c3aed"],Ocean:["#0ea5e9","#1d4ed8","#0d9488"],Lava:["#f97316","#b91c1c","#a16207"]};
const pickers=[...document.querySelectorAll("input[type=color]")];
function paint(){pickers.forEach((p,i)=>{p.value=S.colors[i];document.documentElement.style.setProperty(p.dataset.v,S.colors[i])});
 [...$("themes").children].forEach(b=>b.className=""+themes[b.textContent]===""+S.colors?"on":"")}
Object.keys(themes).forEach(n=>{const b=el("button",null,n);b.onclick=()=>{set("colors",[...themes[n]]);paint()};$("themes").append(b)});
pickers.forEach((p,i)=>{p.oninput=()=>{S.colors[i]=p.value;paint()};p.onchange=()=>set("colors",S.colors)});
const drawRam=()=>$("ramv").textContent=$("ramstat").textContent=$("ram").value+" GB";
$("ram").oninput=drawRam;$("ram").onchange=e=>set("ram",+e.target.value);
$("java").onchange=e=>set("java",e.target.value.trim());
$("browse").onclick=async()=>{S.java=await api().choose_java();$("java").value=S.java};
const drawRes=()=>[...$("res").children].forEach(b=>b.className=b.textContent===S.resolution?"on":"");
[...$("res").children].forEach(b=>b.onclick=()=>{set("resolution",b.textContent);drawRes()});
$("lang").onchange=e=>{set("lang",e.target.value);language()};
$("close").onclick=()=>$("over").hidden=true;

function language(){document.documentElement.lang=S.lang;document.querySelectorAll("[data-t]").forEach(e=>e.textContent=t(e.dataset.t));
 $("iname").placeholder=t("name");$("newtodo").placeholder=t("task");$("java").placeholder=t("auto");
 $("user").textContent=user||t("signin");$("account").textContent=t(user?"signed":"notin");$("auth").textContent=t(user?"authok":"authno");$("authdot").style.background=user?"var(--green)":"#f5b942";
 drawNav();drawList();drawServers();show()}

// Anmeldung
async function login(){if(user)return;await api().login();$("url").value="";$("modal").hidden=false}
$("profile").onclick=login;
$("cancel").onclick=()=>$("modal").hidden=true;
$("ok").onclick=()=>{$("modal").hidden=true;api().finish_login($("url").value)};

// 3D-Skin: Würfel mit Ausschnitten aus der 64x64-Skin-Textur
const U=5;
function crop(img,x,y,w,h,over){const c=el("canvas");c.width=w;c.height=h;const g=c.getContext("2d");g.drawImage(img,x,y,w,h,0,0,w,h);if(over)g.drawImage(img,over[0],over[1],w,h,0,0,w,h);return c.toDataURL()}
function cube(img,w,h,d,x,y,[u,v],over){const c=el("div","cube");c.style.transform=`translate3d(${x*U}px,${y*U}px,0)`;
 // Breite, Höhe, Lage, u, v
 [[w,h,`translateZ(${d*U/2}px)`,d,d],[w,h,`rotateY(180deg) translateZ(${d*U/2}px)`,2*d+w,d],[d,h,`rotateY(-90deg) translateZ(${w*U/2}px)`,0,d],[d,h,`rotateY(90deg) translateZ(${w*U/2}px)`,d+w,d],[w,d,`rotateX(90deg) translateZ(${h*U/2}px)`,d,0],[w,d,`rotateX(-90deg) translateZ(${h*U/2}px)`,d+w,0]]
 .forEach(([a,b,tr,fu,fv])=>{const f=el("i");Object.assign(f.style,{width:a*U+"px",height:b*U+"px",margin:`${-b*U/2}px 0 0 ${-a*U/2}px`,transform:tr,backgroundImage:`url(${crop(img,u+fu,v+fv,a,b,over&&[over[0]+fu,over[1]+fv])})`});c.append(f)});$("player").append(c)}
function drawSkin(img,slim){const old=img.height===32,arm=slim?3:4,x=(8+arm)/2;$("player").replaceChildren();
 cube(img,8,8,8,0,-10,[0,0],[32,0]);cube(img,8,12,4,0,0,[16,16],old?null:[16,32]);
 cube(img,arm,12,4,-x,0,[40,16],old?null:[40,32]);cube(img,arm,12,4,x,0,old?[40,16]:[32,48],old?null:[48,48]);
 cube(img,4,12,4,-2,12,[0,16],old?null:[0,32]);cube(img,4,12,4,2,12,old?[0,16]:[16,48],old?null:[0,48]);
 const g=$("head").getContext("2d");g.clearRect(0,0,8,8);g.drawImage(img,8,8,8,8,0,0,8,8);g.drawImage(img,40,8,8,8,0,0,8,8)}
function placeholder(){const c=el("canvas");c.width=c.height=64;const g=c.getContext("2d"),r=(col,x,y,w,h)=>{g.fillStyle=col;g.fillRect(x,y,w,h)};
 r("#f3c7a6",0,0,32,16);r("#e8f1ff",0,0,32,11);r("#f3c7a6",9,11,6,5);r("#4b6cb7",9,11,1,1);r("#4b6cb7",14,11,1,1);r("#d9738f",11,14,2,1);
 r("#10b981",16,16,24,16);r("#10b981",40,16,16,16);r("#10b981",32,48,16,16);r("#f3c7a6",40,25,16,7);r("#f3c7a6",32,57,16,7);
 r("#3b4a6b",0,16,16,16);r("#3b4a6b",16,48,16,16);const im=new Image();im.onload=()=>drawSkin(im,false);im.src=c.toDataURL()}

// Wird von Python aufgerufen
const ui={
 settings(s){S=s;$("ram").value=s.ram;drawRam();$("java").value=s.java;$("lang").value=s.lang;cur=s.last;paint();drawRes();drawTodos();language()},
 instances(v){list=v;if(!current())cur=v[0]?v[0].id:"";$("pick").replaceChildren(...v.map(x=>new Option(x.name,x.id)));drawList();drawServers();show()},
 select(id){cur=id},
 versions(v){$("iver").replaceChildren(...v.map(x=>new Option(x)))},
 servers(v){servers=v;drawServers()},
 user(n){user=n;language()},
 skin(url,slim){const im=new Image();im.onload=()=>drawSkin(im,slim);im.src=url},
 needLogin(){login()},
 busy(v){busy=v;if(v)status="install";else{status="ready";$("fill").style.width=0}drawServers();show()},
 status(s){status=s;drawStatus()},
 progress(p){$("fill").style.width=p+"%"},
 error(m){status="ready";drawStatus();alert(m)},
 update(v){if(confirm(t("upd")(v)))api().update()}
};
placeholder();
window.addEventListener("pywebviewready",()=>api().start());
