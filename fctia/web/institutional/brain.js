"use strict";
const $=id=>document.getElementById(id);
let session=null, credentials="", contexts=[], busy=false, view="dashboard";
const root=$("brain-view"), status=$("brain-status");
function el(tag,text,parent=root){const e=document.createElement(tag);if(text!==undefined)e.textContent=text;parent.append(e);return e;}
function field(parent,label,kind="input"){const l=el("label",label,parent);return el(kind,undefined,l);}
function button(parent,label,fn){const b=el("button",label,parent);b.addEventListener("click",()=>act(fn));return b;}
async function act(fn){if(busy)return;busy=true;document.querySelectorAll("button").forEach(b=>b.disabled=true);status.textContent="";try{await fn();}catch(e){status.textContent=e.message;}finally{busy=false;document.querySelectorAll("button").forEach(b=>b.disabled=false);}}
async function api(path,data={}){if(!session)throw Error("Sessão necessária");const response=await fetch(path,{method:"POST",headers:{Authorization:"Bearer "+session.token,"Content-Type":"application/json"},body:JSON.stringify({...data,unit:session.unit,role:session.role,scope:session.scope}),cache:"no-store"});const result=await response.json();if(!response.ok)throw Error(result.error||"Operação não autorizada");return result;}
function record(parent,r){const c=el("article",undefined,parent);el("h3",r.id||r.knowledge_id||"Registro",c);if(r.content)el("p",r.content,c);for(const key of ["owner_unit","owner_scope","source","reviewer","reviewed_at","task_id","author","content_sha256","model","similarity","supersedes","state","retired_at","retired_by","target_unit","target_scope","granted_by","granted_at","revoked_by","revoked_at"]){if(r[key]!==undefined&&r[key]!==null)el("p",key+": "+String(r[key]),c);}return c;}
function list(parent,rows){parent.replaceChildren();if(!rows.length)el("p","Nenhum registro autorizado.",parent);for(const r of rows)record(parent,r);}
function memoryList(parent,rows,ctx,filter){
parent.replaceChildren();
const groups=[["individual","Memória própria do perfil"],["setorial","Memória compartilhada na unidade"],["institucional","Memória compartilhada entre unidades"]];
for(const [key,label] of groups){
if(filter!=="all"&&filter!==key)continue;
const items=rows.filter(r=>(r.owner_unit===ctx.unit?(r.owner_scope===ctx.scope?"individual":"setorial"):"institucional")===key);
const group=el("details",undefined,parent);group.open=true;el("summary",label+" ("+items.length+")",group);
if(!items.length)el("p","Nenhum resultado neste grupo.",group);
for(const r of items)record(group,r);
}}
function provenance(parent,rows){
const byId=new Map(rows.map(r=>[r.id,r]));
const area=el("article",undefined,parent);el("h3","Relações de proveniência",area);
el("p","Selecione um registro para inspecionar seus vínculos autorizados.",area);
const picker=field(area,"Conhecimento","select");
for(const r of rows){const o=el("option",(r.retired_at?"Substituído":r.state)+" · "+r.id,picker);o.value=r.id;}
const graph=el("div",undefined,area);
function draw(){graph.replaceChildren();const r=byId.get(picker.value);if(!r)return;
const nodes=[["Unidade e perfil",r.owner_unit+" · "+r.owner_scope],["Conhecimento",r.id],["Fonte",r.source],["Tarefa de origem",r.task_id],["Autor da curadoria",r.author],["Revisor",r.reviewer],["Versão anterior",r.supersedes],["Hash SHA-256",r.content_sha256]];
for(const [label,value] of nodes){if(!value)continue;const node=el("p",undefined,graph);el("strong",label+": ",node);el("span",value,node);if(label==="Versão anterior"&&byId.has(value)){const b=el("button","Inspecionar versão anterior",node);b.addEventListener("click",()=>{picker.value=value;draw();});}}
}
picker.addEventListener("change",draw);draw();}
function requireText(v){if(!v.trim())throw Error("Preencha o campo obrigatório.");return v;}
function confirmAction(message){if(!window.confirm(message))throw Error("Operação cancelada.");}
async function render(){root.replaceChildren();const ctx=session;if(!ctx)return;
el("p","Unidade: "+ctx.name+" · "+ctx.scope+" · "+ctx.role);
if(view==="dashboard"){el("h2","Visão geral");const d=await api("/api/brain/dashboard");const g=el("div");g.className="grid";for(const [k,label] of [["current","Vigentes"],["pending","Pendentes"],["retired","Substituídos"],["shared","Compartilhados recebidos"],["indexed","Indexados"]]){const c=el("article",undefined,g);el("small",label,c);el("h2",String(d[k]),c);}el("p","Modelo: "+(d.model||"Não configurado"));el("p","Cobertura: "+(d.coverage===null?"Indisponível":(100*d.coverage).toFixed(1)+"%"));}
if(view==="search"){el("h2","Explorador das memórias");el("p","Conhecimentos próprios e recebidos por concessão setorial ou institucional. O escopo é verificado pelo servidor.");const q=field(root,"Consulta");const filter=field(root,"Origem da memória","select");for(const [v,t] of [["all","Todas"],["individual","Própria"],["setorial","Mesma unidade"],["institucional","Entre unidades"]]){const o=el("option",t,filter);o.value=v;}const controls=el("div");const results=el("div");let rows=await api("/api/unit/knowledge");const show=()=>memoryList(results,rows,ctx,filter.value);filter.addEventListener("change",show);button(controls,"Pesquisa lexical",async()=>{rows=await api("/api/unit/knowledge",{query:q.value});show();});button(controls,"Pesquisa semântica",async()=>{rows=await api("/api/brain/semantic",{query:requireText(q.value),limit:10});show();});show();}
if(view==="curation"){el("h2","Curadoria e aprovação");if(ctx.role==="secretaria"||ctx.role==="servicos"){const a=el("article");const content=field(a,"Conteúdo sintético","textarea");const task=field(a,"UUID da tarefa aprovada (opcional)");button(a,"Propor conhecimento",async()=>{confirmAction("Confirmar proposta de conteúdo fictício?");const r=await api(task.value?"/api/brain/learn":"/api/unit/propose",{id:task.value,content:requireText(content.value),synthetic:true});status.textContent="Proposta registrada: "+r.id;content.value="";});}
if(ctx.role==="direcao"){for(const r of await api("/api/brain/pending")){const c=record(root,r);button(c,"Aprovar conhecimento",async()=>{confirmAction("Aprovar este conteúdo e substituir a versão anterior, se houver?");await api("/api/unit/approve",{id:r.id});await render();});}}else el("p","A aprovação é reservada à direção autorizada.");}
if(view==="shares"){el("h2","Gestão de compartilhamentos");const a=el("article");const id=field(a,"UUID do conhecimento"),unit=field(a,"UUID da unidade destinatária"),scope=field(a,"Perfil destinatário","select");for(const s of ["coordenador","executivo","documental","operacional"])el("option",s,scope);for(const [operation,label] of [["grant","Conceder acesso"],["revoke","Revogar acesso"]])button(a,label,async()=>{confirmAction(label+" para a unidade e perfil informados?");await api("/api/brain/share",{id:id.value,target_unit:unit.value,target_scope:scope.value,operation});await render();});for(const r of await api("/api/brain/shares"))record(root,r);}
if(view==="history"){el("h2","Versões e proveniência");if(ctx.role==="secretaria"||ctx.role==="servicos"){const a=el("article"),id=field(a,"UUID da versão vigente"),content=field(a,"Novo conteúdo fictício","textarea");button(a,"Propor revisão",async()=>{confirmAction("Criar revisão pendente?");const r=await api("/api/brain/revise",{id:id.value,content:requireText(content.value),synthetic:true});status.textContent="Revisão registrada: "+r.id;});}else{const rows=await api("/api/brain/history");provenance(root,rows);for(const r of rows)record(root,r);}}
if(view==="index"){el("h2","Monitoramento da indexação");const d=await api("/api/brain/dashboard");el("p","Modelo: "+(d.model||"Não configurado"));el("p",d.indexed+" de "+d.current+" conhecimentos próprios vigentes indexados.");if(ctx.role==="direcao")button(root,"Indexar lote",async()=>{const r=await api("/api/brain/index",{limit:10});await render();status.textContent=r.indexed+" conhecimentos indexados neste lote.";});}
if(view==="quality"){
el("h2","Central de avaliação experimental");
const d=await api("/api/brain/dashboard");
el("p","Modelo: "+(d.model||"Não configurado"));
el("p","Cobertura de indexação: "+(d.coverage===null?"indisponível":(100*d.coverage).toFixed(1)+"%"));
if(ctx.role!=="direcao"){el("p","A execução de avaliações é reservada à direção autorizada.");return;}
const history=el("article");el("h3","Histórico de experimentos",history);
const historyRows=el("div",undefined,history);
async function refreshExperiments(){historyRows.replaceChildren();const rows=await api("/api/brain/experiments");if(!rows.length)el("p","Nenhum experimento registrado.",historyRows);for(const r of rows){const detail=el("details",undefined,historyRows);el("summary",r.created_at+" · "+r.model+" · K="+r.k,detail);el("p","Identificador: "+r.id+" · julgamentos: "+r.judged,detail);const table=el("table",undefined,detail);const h=el("tr",undefined,table);for(const label of ["Método","Precision","Recall","MRR","NDCG","Latência (ms)"])el("th",label,h);for(const [name,m] of Object.entries(r.methods)){const tr=el("tr",undefined,table);el("th",name,tr);for(const key of ["precision","recall","mrr","ndcg","latency_ms"])el("td",Number(m[key]).toFixed(3),tr);}}}
await refreshExperiments();
const summary=await api("/api/brain/experiment-summary");
const overview=el("article");el("h3","Consolidação dos experimentos",overview);
el("p",summary.window+" execuções recentes. Médias descritivas; corpus e julgamentos podem variar.",overview);
for(const group of summary.groups){const section=el("details",undefined,overview);el("summary",group.model+" · K="+group.k+" · "+group.runs+" execuções",section);
const table=el("table",undefined,section);const head=el("tr",undefined,table);for(const label of ["Método","Precision","Recall","MRR","NDCG","Latência (ms)"])el("th",label,head);
for(const [name,m] of Object.entries(group.methods)){const tr=el("tr",undefined,table);el("th",name,tr);for(const key of ["precision","recall","mrr","ndcg","latency_ms"])el("td",Number(m[key]).toFixed(3),tr);}}
if(!d.model){el("p","Configure o modelo local antes de executar comparações.");return;}
const a=el("article");const q=field(a,"Consulta experimental (dados fictícios)");
q.maxLength=1000;
const catalog=await api("/api/brain/benchmark-queries");
const catalogPicker=field(a,"Biblioteca experimental v"+catalog.version,"select");
const blank=el("option","Consulta livre",catalogPicker);blank.value="";
for(const item of catalog.queries){const option=el("option",item.id+" — "+item.intent,catalogPicker);option.value=item.id;}
catalogPicker.addEventListener("change",()=>{const item=catalog.queries.find(x=>x.id===catalogPicker.value);if(item)q.value=item.query;});
const cutoff=field(a,"K","select");
for(const n of [1,3,5,10,20,25]){const o=el("option",String(n),cutoff);o.value=String(n);}cutoff.value="5";
el("p","Classifique cada conhecimento: 0 = irrelevante; 1 = pouco relevante; 2 = relevante; 3 = altamente relevante. Deixe sem julgamento quando não souber. Julgamentos parciais limitam a interpretação das métricas.",a);
const candidates=await api("/api/unit/knowledge");const grades=new Map();
el("p","Corpus de julgamento: até 100 conhecimentos autorizados e vigentes.",a);
for(const r of candidates){const row=el("details",undefined,a);el("summary",r.content.slice(0,140),row);el("p",r.content,row);el("small",r.id,row);const select=field(row,"Grau de relevância","select");for(const [v,t] of [["","Não julgado"],["0","0 — Irrelevante"],["1","1 — Pouco relevante"],["2","2 — Relevante"],["3","3 — Altamente relevante"]]){const o=el("option",t,select);o.value=v;}grades.set(r.id,select);}
const results=el("article");button(a,"Executar comparação",async()=>{
const relevance={};for(const [id,s] of grades){if(s.value!=="")relevance[id]=Number(s.value);}
if(!Object.values(relevance).some(v=>v>0))throw Error("Julgue pelo menos um conhecimento como relevante.");
const r=await api("/api/brain/evaluate",{query:requireText(q.value),k:Number(cutoff.value),relevance});
results.replaceChildren();el("h3","Resultado experimental",results);el("p","Modelo: "+r.model+" · K="+r.k+" · julgamentos="+r.judged,results);
const table=el("table",undefined,results);const head=el("thead",undefined,table);const hr=el("tr",undefined,head);for(const label of ["Método","Precision","Recall","MRR","NDCG","Não julgados","Latência (ms)"])el("th",label,hr);
const body=el("tbody",undefined,table);for(const [method,m] of Object.entries(r.methods)){const tr=el("tr",undefined,body);el("th",method,tr);for(const key of ["precision","recall","mrr","ndcg","unjudged","latency_ms"])el("td",Number(m[key]).toFixed(key==="unjudged"?0:3),tr);}
el("p","Recall calculado sobre os julgamentos informados; itens não julgados tratados como não relevantes. Experimento registrado no histórico.",results);await refreshExperiments();
});
}}
$("brain-connect").addEventListener("click",()=>act(async()=>{
session=null;credentials="";contexts=[];root.replaceChildren();$("brain-workspace").hidden=true;
const picker=$("brain-context");picker.replaceChildren();picker.disabled=true;
const token=$("brain-token").value.trim();$("brain-token").value="";
const response=await fetch("/api/contexts",{headers:{Authorization:"Bearer "+token},cache:"no-store"});
if(!response.ok)throw Error("Não foi possível validar a identidade.");
contexts=await response.json();
if(!contexts.length)throw Error("Nenhum contexto autorizado.");
credentials=token;
contexts.forEach((c,i)=>{const option=el("option",c.name+" · "+c.role+" · "+c.scope,picker);option.value=String(i);});
picker.disabled=false;status.textContent="Selecione um contexto autorizado.";
}));
$("brain-open").addEventListener("click",()=>act(async()=>{
session=null;root.replaceChildren();$("brain-workspace").hidden=true;
const selected=contexts[Number($("brain-context").value)];
if(!credentials||!selected)throw Error("Conecte-se e selecione um contexto.");
session={token:credentials,...selected};
try{view="dashboard";await render();$("brain-workspace").hidden=false;}catch(e){session=null;root.replaceChildren();throw e;}
}));
$("brain-disconnect").addEventListener("click",()=>{session=null;credentials="";contexts=[];$("brain-context").replaceChildren();$("brain-context").disabled=true;root.replaceChildren();$("brain-workspace").hidden=true;$("brain-token").value="";status.textContent="Sessão encerrada.";});
$("brain-nav").addEventListener("click",e=>{if(e.target.dataset.view)act(async()=>{view=e.target.dataset.view;await render();});});
