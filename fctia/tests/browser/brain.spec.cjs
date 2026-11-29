const {test,expect}=require('@playwright/test');
const http=require('node:http');
const fs=require('node:fs');
const path=require('node:path');
const assets=path.resolve(__dirname,'../../web/institutional');
const unit='11111111-1111-4111-8111-111111111111';
const id='22222222-2222-4222-8222-222222222222';
const context={unit,name:'Unidade fictícia',role:'direcao',scope:'documental'};
const dashboard={current:1,pending:0,retired:0,shared:0,indexed:1,model:'fixture',coverage:1};
const metrics={precision:1,recall:1,mrr:1,ndcg:1,unjudged:0,latency_ms:1};
const methods={lexical:metrics,semantic:metrics,hybrid:metrics};
let server,base,role,history,requests;
test.beforeEach(async()=>{
 role='direcao';history=[];requests=[];
 server=http.createServer(async(req,res)=>{
  const files={'/brain':['brain.html','text/html'],'/brain.js':['brain.js','application/javascript'],'/admin.css':['admin.css','text/css']};
  if(files[req.url]){
   const [file,mime]=files[req.url];res.writeHead(200,{'Content-Type':mime+'; charset=utf-8'});return res.end(fs.readFileSync(path.join(assets,file)));
  }
  function reply(status,data){res.writeHead(status,{'Content-Type':'application/json'});res.end(JSON.stringify(data));}
  if(req.headers.authorization!=='Bearer fixture')return reply(403,{error:'Denied'});
  if(req.url==='/api/contexts')return reply(200,[{...context,role}]);
  let raw='';for await(const chunk of req)raw+=chunk;
  let body;try{body=JSON.parse(raw);}catch{return reply(400,{error:'Invalid'});}
  requests.push({url:req.url,body});
  if(body.unit!==unit||body.role!==role||body.scope!=='documental')return reply(403,{error:'Denied'});
  switch(req.url){
   case '/api/brain/dashboard':return reply(200,dashboard);
   case '/api/unit/knowledge':case '/api/brain/semantic':return reply(200,[{id,content:'Referência fictícia de ofício',owner_unit:unit,owner_scope:'documental'}]);
   case '/api/brain/experiments':return reply(200,history);
   case '/api/brain/experiment-summary':return reply(200,{window:history.length,groups:history.length?[{model:'fixture',k:5,runs:history.length,methods}]:[]});
   case '/api/brain/benchmark-queries':return reply(200,{version:'1.0.0',queries:[{id:'Q03',intent:'minuta_oficio',query:'Quais informações constam de um ofício?'}]});
   case '/api/brain/evaluate':
    if(role!=='direcao')return reply(403,{error:'Denied'});
    const result={id:'experiment-1',model:'fixture',k:body.k,judged:1,methods,created_at:'2026-11-29'};
    history.push(result);return reply(200,result);
   default:return reply(404,{error:'Unknown'});
  }
 });
 await new Promise(resolve=>server.listen(0,'127.0.0.1',resolve));
 base='http://127.0.0.1:'+server.address().port;
});
test.afterEach(async()=>{await new Promise(resolve=>server.close(resolve));});
async function connect(page){
 await page.goto(base+'/brain');
 await page.locator('#brain-token').fill('fixture');
 await page.locator('#brain-connect').click();
 await expect(page.locator('#brain-context')).toBeEnabled();
 await page.locator('#brain-open').click();
 await expect(page.locator('#brain-workspace')).toBeVisible();
}
test('login, search, context and logout',async({page})=>{
 await connect(page);
 await expect(page.getByRole('heading',{name:'Visão geral'})).toBeVisible();
 await expect(page.locator('#brain-token')).toHaveValue('');
 await page.getByRole('button',{name:'Explorador e pesquisa'}).click();
 await expect(page.getByText('Referência fictícia de ofício')).toBeVisible();
 await page.getByLabel('Consulta',{exact:true}).fill('ofício');
 await page.getByRole('button',{name:'Pesquisa semântica'}).click();
 await expect.poll(()=>requests.some(r=>r.url==='/api/brain/semantic'&&r.body.query==='ofício')).toBeTruthy();
 await page.locator('#brain-disconnect').click();
 await expect(page.locator('#brain-workspace')).toBeHidden();
 await expect(page.locator('#brain-status')).toHaveText('Sessão encerrada.');
});
test('experimental query, relevance and persisted history presentation',async({page})=>{
 await connect(page);
 await page.getByRole('button',{name:'Avaliação',exact:true}).click();
 await page.getByLabel('Biblioteca experimental v1.0.0').selectOption('Q03');
 await expect(page.getByLabel('Consulta experimental (dados fictícios)')).toHaveValue('Quais informações constam de um ofício?');
 await page.getByRole('button',{name:'Executar comparação'}).click();
 await expect(page.locator('#brain-status')).toContainText('Julgue pelo menos');
 await page.locator('summary').filter({hasText:'Referência fictícia de ofício'}).click();
 await page.getByLabel('Grau de relevância').selectOption('3');
 await page.getByRole('button',{name:'Executar comparação'}).click();
 await expect(page.getByRole('heading',{name:'Resultado experimental'})).toBeVisible();
 await expect(page.getByText('2026-11-29 · fixture · K=5')).toBeVisible();
 expect(requests.find(r=>r.url==='/api/brain/evaluate').body.relevance).toEqual({[id]:3});
});
test('non-direction role cannot execute experiment in UI',async({page})=>{
 role='agente';await connect(page);
 await page.getByRole('button',{name:'Avaliação',exact:true}).click();
 await expect(page.getByText('A execução de avaliações é reservada à direção autorizada.')).toBeVisible();
 await expect(page.getByRole('button',{name:'Executar comparação'})).toHaveCount(0);
});
test('invalid credential keeps workspace closed',async({page})=>{
 await page.goto(base+'/brain');await page.locator('#brain-token').fill('invalid');
 await page.locator('#brain-connect').click();
 await expect(page.locator('#brain-status')).toContainText('Não foi possível validar');
 await expect(page.locator('#brain-workspace')).toBeHidden();
});
