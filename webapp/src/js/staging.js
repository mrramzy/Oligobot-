(() => {
'use strict';
const $ = id => document.getElementById(id);
const domains = {hematology:['هماتولوژی','خون‌شناسی، CBC و مورفولوژی'],chemistry:['بیوشیمی بالینی','متابولیت‌ها، آنزیم‌ها و الکترولیت‌ها'],urine:['آنالیز ادرار','آزمایش شیمیایی و رسوب ادرار'],micro:['میکروب‌شناسی','باکتری‌شناسی و شناسایی عوامل عفونی']};
const pages = {workspace:'میز پژوهش',history:'تاریخچه',favorites:'نشان‌شده‌ها',references:'منابع علمی',eadl:'ارزیابی تخصصی',settings:'تنظیمات نمایش',status:'وضعیت سرویس'};
const content = $('content'), initial = content.innerHTML;
let current='workspace', domain='hematology', detail='evidence';
function renderDetail(){
 const [name,desc]=domains[domain];
 const target=$('detail-panel'); target.replaceChildren();
 const el=(tag, value, cls)=>{const e=document.createElement(tag); e.textContent=value; if(cls)e.className=cls; return e;};
 const domainTitle=el('h2',name); domainTitle.id='selected-domain'; target.append(el('p','حوزه انتخابی','overline'),domainTitle,el('p',desc),document.createElement('hr'));
 target.append(el('p',detail==='evidence'?'وضعیت منابع':'وضعیت ارزیابی','overline'));
 const box=el('div','','empty-detail');box.append(el('span',detail==='evidence'?'▤':'◇','document-icon'),el('strong',detail==='evidence'?'شواهدی بازیابی نشده است':'ارزیابی تخصصی غیرفعال است'),el('p',detail==='evidence'?'موتور بازیابی علمی در این نسخه به سرویس بالینی متصل نیست.':'در این محیط هیچ پرونده‌ای برای بررسی یا داوری ارسال نمی‌شود.'));target.append(box);
 const dl=el('dl','','definition');
 const rows=detail==='evidence'?[['منابع علمی','متصل نیست'],['ارزیابی شواهد','غیرفعال']]:[['پرونده‌های ارزیابی','دردسترس نیست'],['ارسال بازخورد','غیرفعال']];
 for(const [k,v] of rows){const row=el('div','');row.append(el('dt',k),el('dd',v));dl.append(row);}target.append(dl);
}
function selectDomain(key){if(!domains[key])return;domain=key; document.querySelectorAll('[data-domain]').forEach(b=>{const active=b.dataset.domain===key;b.classList.toggle('selected',active);b.setAttribute('aria-pressed',String(active));});if($('active-domain-label'))$('active-domain-label').textContent=domains[key][0];renderDetail();}
function setDetail(key){detail=key;document.querySelectorAll('[data-tab]').forEach(b=>{const active=b.dataset.tab===key;b.setAttribute('aria-selected',String(active));b.tabIndex=active?0:-1;});$('detail-panel').setAttribute('aria-labelledby','tab-'+key);renderDetail();}
function inspector(open){$('inspector').hidden=!open;$('work-area').classList.toggle('no-inspector',!open);$('inspect').setAttribute('aria-expanded',String(open));}
function menu(open){$('rail').classList.toggle('open',open);$('menu').setAttribute('aria-expanded',String(open));}
function changeTheme(){const dark=document.documentElement.dataset.theme!=='dark';document.documentElement.dataset.theme=dark?'dark':'light';$('theme').setAttribute('aria-pressed',String(dark));if($('theme-option'))$('theme-option').textContent=dark?'پوسته روشن':'پوسته تیره';}
function plainPage(key){
 const captions={history:['تاریخچه پژوهش','تاریخچه‌ای ثبت نشده است. در این نسخه امکان ذخیره یا ارسال پرسش وجود ندارد.'],favorites:['نشان‌شده‌ها','موردی نشان نشده است.'],references:['منابع علمی','اتصال به منابع و موتور بازیابی علمی هنوز فعال نیست.'],eadl:['ارزیابی تخصصی EADL','ارتباط با سرویس بررسی کارشناسی غیرفعال است.'],settings:['تنظیمات نمایش','پوسته رابط را در همین نشست تغییر دهید.'],status:['وضعیت سرویس','نسخه آزمایشی بدون اتصال به سرویس‌های بالینی و حساب کاربری.']};
 const [title,description]=captions[key];content.replaceChildren();
 const heading=document.createElement('div');heading.className='page-heading';
 const h=document.createElement('h1');h.id='page-title';h.textContent=title;heading.append(h);content.append(heading);
 const card=document.createElement('div');card.className='page-card';const p=document.createElement('p');p.textContent=description;card.append(p);
 if(key==='settings'){const b=document.createElement('button');b.id='theme-option';b.textContent=document.documentElement.dataset.theme==='dark'?'پوسته روشن':'پوسته تیره';b.addEventListener('click',changeTheme);card.append(b);}
 if(key==='status'){const a=document.createElement('a');a.href='/api/v1/health';a.target='_blank';a.rel='noopener';a.textContent='مشاهده پاسخ سلامت سرور';card.append(a);}
 content.append(card);
}
function navigate(key){if(!pages[key])return;current=key;document.querySelectorAll('[data-page]').forEach(b=>{if(b.dataset.page===key)b.setAttribute('aria-current','page');else b.removeAttribute('aria-current');});$('crumb').textContent=pages[key];if(key==='workspace'){content.innerHTML=initial;selectDomain(domain);}else{plainPage(key);if(key==='references'){setDetail('evidence');inspector(true);}if(key==='eadl'){setDetail('eadl');inspector(true);}}menu(false);}
document.addEventListener('click',e=>{const p=e.target.closest('[data-page]');if(p)navigate(p.dataset.page);const d=e.target.closest('[data-domain]');if(d)selectDomain(d.dataset.domain);const t=e.target.closest('[data-tab]');if(t)setDetail(t.dataset.tab);});
$('inspect').addEventListener('click',()=>inspector($('inspector').hidden));$('close-inspector').addEventListener('click',()=>{inspector(false);$('inspect').focus();});
$('menu').addEventListener('click',()=>menu(!$('rail').classList.contains('open')));$('theme').addEventListener('click',changeTheme);
document.querySelector('.tabs').addEventListener('keydown',e=>{if(['ArrowLeft','ArrowRight','Home','End'].includes(e.key)){e.preventDefault();setDetail(e.key==='Home'?'evidence':e.key==='End'?'eadl':detail==='evidence'?'eadl':'evidence');$('tab-'+detail).focus();}});
document.addEventListener('keydown',e=>{if(e.key==='Escape'){if(!$('inspector').hidden){inspector(false);$('inspect').focus();}if($('rail').classList.contains('open')){menu(false);$('menu').focus();}}});
if(matchMedia('(max-width: 1020px)').matches)inspector(false);
selectDomain(domain);setDetail('evidence');
})();