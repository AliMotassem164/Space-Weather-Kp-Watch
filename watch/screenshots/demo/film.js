data => {
 const {obs, counts:c, windows:w, topic, day, parsed, replay, offsets, records}=data;
 const iconList=[...document.querySelectorAll('.track button svg')].map(x=>x.outerHTML);
 const orbit=document.querySelector('header strong svg').outerHTML;
 const slide=document.createElement("div");
 slide.id="film";
 document.body.append(slide);
 const style=document.createElement("style");
 style.textContent=`
 #film {position:fixed;inset:0;pointer-events:none;z-index:30;font:500 34px "Inter Variable",sans-serif;
 font-variant-numeric:tabular-nums;color:#f0f7ff;letter-spacing:-.6px;--teal:#68f4d0;--cyan:#60dffc}
 #film * {box-sizing:border-box}
 #film .titlebar, #film .lineup, #film .brand, #film .label {display:flex; align-items:center}
 #film .titlebar,#film .lineup {justify-content:space-between}
 #film .brand {gap:22px;font-weight:710;font-size:33px}
 #film .brand svg {height:54px;width:54px;color:var(--cyan)}
 #film .ey {font-weight:660;font-size:25px;letter-spacing:3px;text-transform:uppercase;color:var(--cyan)}
 #film .stamp {font:25px Consolas,monospace;letter-spacing:0;color:#9db5cf}
 #film .intro {position:absolute;inset:auto 0 0;height:179px;background:linear-gradient(120deg,#0a2136,#060f22);padding:0 76px;
 display:flex;align-items:center;justify-content:space-between;border-top:2px solid #287499}
 #film .intro .brand {font-size:60px;letter-spacing:-2px}
 #film .intro svg {width:76px;height:76px}
 #film .scene {position:absolute;inset:0;padding:62px 92px;
 background:radial-gradient(ellipse at 80% 0%,#0d3048 0%,transparent 53%),linear-gradient(133deg,#09162b,#030814 80%)}
 #film .titlebar {border-bottom:1px solid #2e4c65;padding-bottom:32px}
 #film .titlebar .label {gap:25px}
 #film h1 {margin:46px 0 36px;font-size:76px;line-height:1.13;font-weight:675;letter-spacing:-3.3px;color:white}
 #film .foot {position:absolute;bottom:52px;left:92px;right:92px;border-top:1px solid #304860;padding-top:26px}
 #film .grid {display:grid;grid-template-columns:1fr 1.32fr;gap:76px;align-items:center;margin-top:45px}
 #film table {width:100%;border-collapse:collapse;text-align:right;font-size:39px}
 #film td,#film th {padding:14px 26px;border-bottom:1px solid #27405a}
 #film th {color:#b4cce4;font-size:29px;font-weight:545}
 #film td:first-child,#film th:first-child {text-align:left}
 #film td:nth-child(2) {color:var(--cyan);font-weight:690}
 #film tr:last-child td {border:none}
 #film .pane {border:1px solid #274660;border-radius:24px;background:#0a1c31b0;overflow:hidden}
 #film .pair {display:flex;align-items:center;gap:28px;margin:30px 0}
 #film .num {font-size:100px;font-weight:630;letter-spacing:-5px;color:var(--cyan)}
 #film .hint {font-size:29px;color:#aac0db;line-height:1.5;letter-spacing:0}
 #film .route {display:grid;grid-template-columns:repeat(5,1fr);gap:36px;margin-top:42px}
 #film .stage {border:2px solid #2a4661;position:relative;background:#09192d;border-radius:24px;height:255px;
 padding:32px 24px;}
 #film .stage:not(:last-child)::after {content:'→';position:absolute;right:-36px;top:95px;color:#7cbad7;font-size:34px}
 #film .stage svg {width:42px;height:42px;color:var(--tint)}
 #film .stage b {font-size:36px;display:block;margin:19px 0 9px;letter-spacing:-1px}
 #film .stage .value {color:var(--tint);font-size:31px;letter-spacing:-.65px}
 #film .stage.active {border-color:var(--tint);background:linear-gradient(155deg,color-mix(in srgb,var(--tint) 18%,#071629),#091629);box-shadow:0 0 40px #068dc32d}
 #film .stage.active::before {content:'';position:absolute;height:5px;bottom:0;left:8%;width:84%;background:var(--tint);border-radius:4px}
 #film .readout {position:absolute;left:92px;right:92px;top:654px}
 #film .receipt {padding:40px 46px;line-height:1.6;border-left:6px solid #ae93ff}
 #film .receipt .mono {font:37px Consolas,monospace;letter-spacing:0;margin-top:21px}
 #film .audit {display:grid;grid-template-columns:repeat(5,1fr);gap:36px}
 #film .audit>div {border-top:3px solid var(--tint);padding:18px 0;font-size:30px;color:#c2d7ec}
 #film .audit b {font-size:76px;display:block;color:var(--tint);letter-spacing:-3px}
 #film .results {margin-top:46px}
 #film .results td {font-size:51px;padding:36px}
 #film .results th {font-size:32px;padding:24px 36px;background:#10263e}
 #film .results td:last-child {color:var(--teal);font-weight:675}
 #film .finale {position:absolute;inset:0;padding:62px 80px;background:linear-gradient(#020712dd,transparent 21%,transparent 74%,#020713ed 93%)}
 #film .finale .lineup {position:absolute;bottom:42px;left:80px;right:80px;flex-direction:column-reverse;gap:12px}
 #film .finale .brand {font-size:37px}
 #film .slogan {font-size:65px;font-weight:660;letter-spacing:-2px;white-space:nowrap}
 #film .badge {border:1px solid #507389;padding:12px 22px;border-radius:40px; color:var(--teal);font-size:26px}
 #film .endcap {position:absolute;top:68px;right:80px}
 #film .time {position:absolute;bottom:0;left:0;height:5px;background:#5ae4fc}
 body.end main .sky {position:fixed;inset:0;width:100vw;height:100vh}
 body.end header,body.end footer,body.end .controls,body.end .sky>.tag,
 body.end .sky>.tools,body.end .sky>.caption,body.end .sky>.note {visibility:hidden}
 `;
 document.head.append(style);
 const start=`<div class="intro"><div class="brand">${orbit} SPACE WEATHER KP WATCH <span style="color:var(--cyan)">v2.0</span></div><div class="ey">Offline pipeline demo</div></div>`;
 const table=(head,rows)=>'<div class="pane"><table><thead><tr>'+head.map(t=>'<th>'+t+'</th>').join('')+'</tr></thead><tbody>'+
   rows.map(r=>'<tr>'+r.map(t=>'<td>'+t+'</td>').join('')+'</tr>').join('')+'</tbody></table></div>';
 const page=(heading,inner,foot)=>`<div class="scene">
   <div class="titlebar"><div class="brand">${orbit} Space Weather Kp Watch <span style="color:#74dbff">v2.0</span></div>
   <div class="label"><div class="ey">Offline test replay</div> · ${day} UTC</div></div>
   <h1>${heading}</h1>${inner}
   <div class="foot lineup"><div class="ey">${foot}</div><div class="stamp">${topic}</div></div></div>`;
 const input=page("Offline observations",`<div class="grid"><div><div class="ey">NiFi &nbsp; / &nbsp; GetFile</div>
   <div class="pair"><div class="num">${obs.length}</div><div>sample readings<div class="hint">One observation per minute</div></div></div>
   <div class="pair"><div class="num" style="color:#ffc16e">+${replay}</div><div>control records<div class="hint">${obs.length} repeats and 1 invalid Kp</div></div></div>
   <div class="stamp">sample_kp_data.json</div></div>
   ${table(['Time UTC','Kp','Estimated Kp'],obs.map(r=>[r.time_tag.slice(11),r.kp_index,r.estimated_kp.toFixed(2)]))}</div>`,"Test data  /  2 file reads");
 const palette=['#75beff','#61ead4','#bb9aff','#ffb568','#76efb3'];
 const names=['Test Data','NiFi','Kafka','Spark','Results'];
 const values=[c.received+' received',c.unique+' unique',c.published+' published',parsed+' processed',w.length+' groups'];
 const route='<div class="route">'+names.map((n,i)=>`<div class="stage" style="--tint:${palette[i]}">${iconList[i]}<b>${n}</b><div class="value">${values[i]}</div></div>`).join('')+'</div>';
 const msg=records[0];
 const receipt=`<div class="pane receipt"><div class="lineup"><div class="ey" style="color:#c5abff">Kafka &nbsp; / &nbsp; committed message</div>
 <div class="stamp">Partition 0 &nbsp; · &nbsp; Offset ${msg.offset}</div></div><div class="mono">${JSON.stringify(msg.payload).replaceAll('":','": ').replaceAll(',',', ')}</div></div>`;
 const metrics=[[c.valid,'Valid'],[c.invalid,'Invalid'],[c.duplicates,'Duplicates'],[c.quiet,'Kp &lt; 4 excluded'],[c.published,'Kp ≥ 4 sent']];
 const audit='<div class="audit">'+metrics.map(([n,t],i)=>`<div style="--tint:${['#65e9d3','#ff9194','#e0abff','#ffbf73','#76efb3'][i]}"><b>${n}</b>${t}</div>`).join('')+'</div>';
 const pipeline=page("From test data to Spark",route+'<div class="readout">'+receipt+'</div>',"Isolated Kafka topic");
 const processing=page("Validation and filtering",route+'<div class="readout">'+audit+'</div>',"NiFi counts  /  sample + replay");
 const results=page("Spark window averages",'<div class="results">'+table(['5-minute window · UTC','Kp','Readings','Mean estimated Kp'],
 w.map(r=>[r[0].slice(11,16)+' – '+r[1].slice(11,16),r[2],r[3],Number(r[4]).toFixed(3)]))+'</div>',
 'Spark query committed  /  batch '+data.batch);
 const end=`<div class="finale"><div class="brand">${orbit} Space Weather Kp Watch</div>
 <div class="endcap badge">3D simulation &nbsp; · &nbsp; Kp 9</div>
 <div class="lineup"><div class="slogan">From Space Weather Data to <span style="color:#63deff">3D Intelligence</span></div>
 <div class="ey">Aurora &nbsp; / &nbsp; CME &nbsp; / &nbsp; Bow shock &nbsp; / &nbsp; Magnetotail</div></div></div>`;
 const cuts=[0,60,120,210,300,360];
 let previous=-1;
 window.present=f=>{
    const i=cuts.findLastIndex(t=>t<=f);
    if(i!==previous){
       slide.innerHTML=[start,input,pipeline,processing,results,end][i]+'<div class="time"></div>';
       previous=i;
    }
    if(i===2||i===3)slide.querySelectorAll('.stage').forEach((el,j)=>el.classList.toggle('active',i===3||j===Math.floor((f-120)/18)));
    const scene=slide.firstElementChild, e=Math.min(1,(f-cuts[i])/9);
    if(i===5) document.querySelector('.sky canvas').style.transform='scale('+(1.04-.04*Math.sin(Math.PI*(f-360)/178))+')';
    scene.style.transform='translateY('+((1-e)**3*22)+'px)';
    slide.lastElementChild.style.width=(f+1)/450*100+'%';
 };
 window.present(0);
}
