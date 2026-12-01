/* Stage 3: statement-derived fundamental analysis. Provider data is unverified. */
(function(){
 const N=v=>v==null||!Number.isFinite(Number(v))?null:Number(v), D=(a,b)=>a==null||b==null||b===0?null:a/b;
 const M=a=>{a=a.map(N).filter(v=>v!=null);return a.length?a.reduce((x,y)=>x+y,0)/a.length:null};
 const MED=a=>{a=a.map(N).filter(v=>v!=null).sort((x,y)=>x-y);if(!a.length)return null;let m=Math.floor(a.length/2);return a.length%2?a[m]:(a[m-1]+a[m])/2};
 const F=(v,d)=>v==null?'—':Number(v).toLocaleString('id-ID',{minimumFractionDigits:d??1,maximumFractionDigits:d??1});
 const P=v=>v==null?'—':F(v,1)+'%';
 const E=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const CASH=v=>{if(v==null)return '—';let a=Math.abs(v),z=a>=1e12?a/1e12:a>=1e9?a/1e9:a>=1e6?a/1e6:a;return (v<0?'-':'')+F(z,a>=1e6?2:0)+(a>=1e12?' T':a>=1e9?' M':a>=1e6?' Jt':'')};
 const FIN=s=>/bank|financial|finance|insurance|asuransi|multifinance|sekuritas|pembiayaan/i.test(s||'');
 function rows(s){
  let r=s.reports?.annual||{},a=r.income||[],b=r.balance||[],c=r.cashflow||[];
  let ys=[...new Set([...a,...b,...c].map(x=>Number(x.fiscal_year||String(x.period_end||'').slice(0,4))).filter(Boolean))].sort((x,y)=>x-y);
  return ys.map(y=>{
   let get=z=>z.filter(x=>Number(x.fiscal_year||String(x.period_end||'').slice(0,4))===y).sort((x,y)=>String(y.period_end).localeCompare(String(x.period_end)))[0]?.metrics||{};
   let i=get(a),q=get(b),f=get(c),rev=N(i.revenue),ni=N(i.net_income),cfo=N(f.operating_cash_flow),cap=N(f.capital_expenditure),debt=N(q.total_debt),cash=N(q.cash),eq=N(q.equity),assets=N(q.total_assets),fcf=cfo==null||cap==null?null:cfo+(cap<0?cap:-cap);
   return {year:y,revenue:rev,ni:ni,gross:D(N(i.gross_profit),rev)==null?null:D(N(i.gross_profit),rev)*100,op:D(N(i.operating_income),rev)==null?null:D(N(i.operating_income),rev)*100,npm:D(ni,rev)==null?null:D(ni,rev)*100,cfo:cfo,fcf:fcf,fcfm:D(fcf,rev)*100,conversion:ni>0&&cfo!=null?cfo/ni*100:null,accrual:ni!=null&&cfo!=null&&assets?(ni-cfo)/assets*100:null,receivables:N(q.receivables),inventory:N(q.inventory),debt:debt,cash:cash,equity:eq,netdebt:debt==null||cash==null?null:debt-cash,ndeq:debt==null||cash==null||!eq?null:(debt-cash)/eq,current:D(N(q.current_assets),N(q.current_liabilities)),coverage:N(i.ebit??i.operating_income)!=null&&N(i.interest_expense)!=null&&N(i.interest_expense)!==0?N(i.ebit??i.operating_income)/Math.abs(N(i.interest_expense)):null};
  });
 }
 function card(label,v,b,unit,lower){
  if(v==null||b==null)return '<div class="fa-card"><small>'+label+'</small><strong>—</strong><p>Data historis belum cukup</p></div>';
  let g=v-b,ok=lower?g<0:g>0,col=Math.abs(g)<.01?'var(--gold)':ok?'var(--green)':'var(--red)';
  return '<div class="fa-card"><small>'+label+'</small><strong style="color:'+col+'">'+(unit==='x'?F(v,2)+'x':P(v))+'</strong><p>'+ (g>0?'+':'')+F(g,2)+(unit==='x'?'x':' pp')+' vs baseline '+(unit==='x'?F(b,2)+'x':P(b))+'</p><div class="fa-track"><i style="width:'+Math.min(100,Math.abs(g)/(Math.abs(b)||1)*100)+'%;background:'+col+'"></i></div></div>';
 }
 function row(label,v,b,unit,lower){
  if(v==null)return '<div class="fa-row"><span>'+label+'</span><i>Data n/a</i><b>—</b></div>';
  let ok=b==null?null:(lower?v<=b:v>=b),col=ok==null?'var(--blue)':ok?'var(--green)':'var(--red)';
  return '<div class="fa-row"><span>'+label+'</span><div><i style="width:'+Math.max(3,Math.min(100,Math.abs(v)/(Math.max(Math.abs(v),Math.abs(b||0),1))*100))+'%;background:'+col+'"></i></div><b>'+(unit==='x'?F(v,2)+'x':P(v))+'</b></div>';
 }
 function render(){
  let host=document.getElementById('fundamentalAnalysis'),all=typeof statementStocks!=='undefined'?statementStocks:[],ticker=typeof selected!=='undefined'?selected:'',s=all.find(x=>x.ticker===ticker);
  if(!host)return;if(!s){host.innerHTML='<div class="fa-note">Statement data ticker ini belum tersedia.</div>';return}
  let r=rows(s),z=r[r.length-1],old=r.slice(0,-1).slice(-3),financial=FIN(s.sector);
  if(!z){host.innerHTML='<div class="fa-note">Belum ada laporan tahunan yang dapat dianalisis.</div>';return}
  let avg=k=>M(old.map(x=>x[k])),prev=r[r.length-2],growth=prev&&prev.revenue>0&&z.revenue!=null?(z.revenue/prev.revenue-1)*100:null,arGrowth=prev&&prev.receivables>0&&z.receivables!=null?(z.receivables/prev.receivables-1)*100:null,invGrowth=prev&&prev.inventory>0&&z.inventory!=null?(z.inventory/prev.inventory-1)*100:null;
  let peers=all.filter(x=>x.ticker!==s.ticker&&x.sector===s.sector).map(x=>rows(x).slice(-1)[0]).filter(Boolean),peerN=peers.length,peer=k=>peerN>=5?MED(peers.map(x=>x[k])):null;
  let warnings=[];
  if(z.conversion!=null&&z.conversion<80)warnings.push('Konversi laba ke kas operasi di bawah 80%; periksa piutang, persediaan, dan pos non-kas.');
  if(z.accrual!=null&&z.accrual>5)warnings.push('Accrual proxy positif relatif tinggi; laba akuntansi melampaui arus kas operasi. Ini sinyal pemeriksaan, bukan bukti manipulasi.');
  if(growth!=null&&arGrowth!=null&&arGrowth-growth>15)warnings.push('Piutang tumbuh jauh lebih cepat daripada revenue; periksa kualitas penagihan dan termin kredit.');
  if(growth!=null&&invGrowth!=null&&invGrowth-growth>15)warnings.push('Persediaan tumbuh lebih cepat daripada revenue; periksa perputaran dan potensi penumpukan.');
  if(z.fcf!=null&&z.fcf<0)warnings.push('Free cash flow negatif; telaah apakah karena ekspansi atau tekanan kas operasional.');
  if(!warnings.length)warnings.push('Belum ada anomali yang dapat disimpulkan dari metrik tersedia. Tetap periksa catatan laporan dan kebutuhan modal kerja.');
  let currency=s.currency?.financial_statement||'mata uang tidak diketahui',status=s.source_status==='provider_data_unverified'?'Provider data · belum divalidasi ke filing':(s.source_status||'status sumber tidak diketahui');
  host.innerHTML='<div class="fa-meta"><span>'+E(s.ticker)+' · '+E(s.sector||'Sektor tidak tersedia')+'</span><span>'+r.length+' tahun · '+E(currency)+' · '+E(status)+'</span></div>'+
   '<div class="fa-grid">'+card('Gross margin',z.gross,avg('gross'),'pp')+card('Operating margin',z.op,avg('op'),'pp')+card('Net profit margin',z.npm,avg('npm'),'pp')+card('Cash conversion · CFO / NI',z.conversion,avg('conversion'),'pp')+'</div>'+
   '<div class="fa-columns"><div class="fa-panel"><h3>Earnings quality & cash conversion</h3>'+[['Net income',CASH(z.ni)],['Operating cash flow',CASH(z.cfo)],['Free cash flow',CASH(z.fcf)],['FCF margin',P(z.fcfm)],['Accrual proxy / assets',P(z.accrual)]].map(x=>'<div class="fa-stat"><span>'+x[0]+'</span><b>'+x[1]+'</b></div>').join('')+row('CFO conversion',z.conversion,peer('conversion'),'%')+row('FCF margin',z.fcfm,peer('fcfm'),'%')+'<p class="fa-note">CFO / NI dihitung hanya saat laba bersih positif. Accrual proxy = (net income − CFO) / total assets. Angka tinggi perlu ditelusuri, bukan otomatis berarti kualitas laba buruk.</p></div>'+
   '<div class="fa-panel"><h3>Balance sheet risk map</h3>'+(financial?'<p class="fa-note">Sektor keuangan terdeteksi. Current ratio, net debt/equity, dan interest coverage tidak dipakai sebagai skor umum karena struktur neraca berbeda.</p>':[['Cash',CASH(z.cash)],['Total debt',CASH(z.debt)],['Net debt',CASH(z.netdebt)],['Net debt / equity',z.ndeq==null?'—':F(z.ndeq,2)+'x'],['Current ratio',z.current==null?'—':F(z.current,2)+'x'],['Interest coverage',z.coverage==null?'—':F(z.coverage,2)+'x']].map(x=>'<div class="fa-stat"><span>'+x[0]+'</span><b>'+x[1]+'</b></div>').join('')+row('Net debt / equity',z.ndeq,peer('ndeq'),'x',true)+row('Current ratio',z.current,peer('current'),'x'))+'</div></div>'+
   '<div class="fa-columns"><div class="fa-panel"><h3>Revenue vs working capital</h3>'+[['Revenue growth YoY',P(growth)],['Receivables growth YoY',P(arGrowth)],['Inventory growth YoY',P(invGrowth)]].map(x=>'<div class="fa-stat"><span>'+x[0]+'</span><b>'+x[1]+'</b></div>').join('')+'<p class="fa-note">Piutang atau persediaan yang tumbuh lebih cepat dari revenue dapat meningkatkan kebutuhan modal kerja. Konfirmasi dengan catatan laporan.</p></div>'+
   '<div class="fa-panel"><h3>Peer gap · '+E(s.sector||'Sektor')+'</h3><p class="fa-note">'+(peerN<5?'Peer sample hanya '+peerN+' emiten; median tidak digunakan.':'Median dihitung dari '+peerN+' emiten dengan annual snapshot. Minimum 5 sampel.')+'</p>'+row('Gross margin',z.gross,peer('gross'),'%')+row('Operating margin',z.op,peer('op'),'%')+row('Net margin',z.npm,peer('npm'),'%')+(financial?'':row('Net debt / equity',z.ndeq,peer('ndeq'),'x',true))+'</div></div>'+
   '<div class="fa-panel"><h3>Fundamental gap diagnosis · '+z.year+'</h3><div class="fa-grid fa-grid-3">'+card('Revenue growth',growth,old.length>1?M(old.slice(1).map((x,i)=>old[i].revenue>0?(x.revenue/old[i].revenue-1)*100:null)):null,'pp')+card('FCF margin',z.fcfm,avg('fcfm'),'pp')+(financial?card('Net margin',z.npm,avg('npm'),'pp'):card('Net debt / equity',z.ndeq,avg('ndeq'),'x',true))+'</div><div class="fa-warnings">'+warnings.map((x,i)=>'<div><b>'+String(i+1).padStart(2,'0')+'</b>'+E(x)+'</div>').join('')+'</div></div>'+
   '<p class="fa-foot">Annual periods only; no quarterly annualization. Missing values remain N/A. Nominal amounts remain in '+E(currency)+' and must not be compared across different currencies. '+(financial?'General leverage/liquidity ratios are disabled for financial issuers.':'Leverage and liquidity should be benchmarked to industry structure.')+' Source: '+E(s.source||'provider')+' · '+E(status)+'.';
 }
 function install(){
  if(document.getElementById('fundamentalAnalysis'))return;
  let st=document.createElement('style');st.textContent='.fa-meta{display:flex;justify-content:space-between;gap:10px;flex-wrap:wrap;color:var(--dim);font:10px var(--mono);margin-bottom:10px}.fa-grid{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:9px;margin:10px 0}.fa-grid-3{grid-template-columns:repeat(3,minmax(0,1fr))}.fa-card,.fa-panel{background:var(--panel);border:1px solid var(--line);border-radius:7px;padding:13px;min-width:0}.fa-card small,.fa-panel h3{font:10px var(--mono);letter-spacing:.06em;text-transform:uppercase;color:var(--muted)}.fa-card strong{display:block;font-size:21px;margin:8px 0}.fa-card p,.fa-note,.fa-foot{font-size:10px;line-height:1.65;color:var(--dim)}.fa-track,.fa-row div{height:5px;background:var(--panel2);border-radius:8px;overflow:hidden}.fa-track i,.fa-row div i{display:block;height:100%;border-radius:8px}.fa-columns{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin:10px 0}.fa-panel h3{margin:0 0 12px}.fa-stat{display:flex;justify-content:space-between;gap:10px;padding:7px 0;border-bottom:1px solid var(--line);font-size:11px;color:var(--muted)}.fa-stat b{font:500 11px var(--mono);color:var(--tx);text-align:right}.fa-row{display:grid;grid-template-columns:105px minmax(25px,1fr) 65px;gap:8px;align-items:center;margin:10px 0;font-size:10px;color:var(--muted)}.fa-row b{text-align:right;font:500 10px var(--mono);color:var(--tx)}.fa-row>i{color:var(--dim)}.fa-warnings{display:grid;grid-template-columns:1fr 1fr;gap:8px}.fa-warnings div{display:flex;gap:9px;padding:10px;background:var(--panel2);border-radius:5px;font-size:11px;color:var(--muted)}.fa-warnings b{font:11px var(--mono);color:var(--blue)}.fa-foot{margin-top:10px}@media(max-width:900px){.fa-grid{grid-template-columns:repeat(2,minmax(0,1fr))}.fa-columns{grid-template-columns:1fr}}@media(max-width:600px){.fa-grid-3,.fa-warnings{grid-template-columns:1fr}.fa-row{grid-template-columns:90px minmax(20px,1fr) 58px}}';
  document.head.appendChild(st);
  let sec=document.createElement('section');sec.className='section';sec.id='financialAnalysisSection';sec.innerHTML='<div class="sectionhead"><div><h2>Financial performance & gap analysis</h2><p>Profitabilitas, konversi kas, modal kerja, leverage, dan peer gap dari laporan tahunan</p></div></div><div id="fundamentalAnalysis"><p class="fa-note">Menunggu financial statement snapshot…</p></div>';
  let ex=document.getElementById('statementMeta')?.closest('.section');if(ex)ex.insertAdjacentElement('afterend',sec);else document.querySelector('.wrap')?.appendChild(sec);
 }
 window.renderFinancialAnalysis=render;
 if(document.readyState==='loading')document.addEventListener('DOMContentLoaded',install);else install();
})();