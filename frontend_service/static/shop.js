const $ = s => document.querySelector(s);
const paths = {
 search:'M20 20l-5-5 M17 10a7 7 0 1 1-14 0 7 7 0 0 1 14 0',
 user:'M4 21v-2a6 6 0 0 1 6-6h4a6 6 0 0 1 6 6v2M16 6a4 4 0 1 1-8 0 4 4 0 0 1 8 0',
 heart:'M12 21 3 12C-3 4 7-1 12 6c5-7 15-2 9 6Z',
 cart:'M2 3h3l3 13h11l3-10H6M10 20a1 1 0 1 1-2 0 1 1 0 1 1 2 0m10 0a1 1 0 1 1-2 0 1 1 0 1 1 2 0',
 arrow:'M3 12h18m-7-7 7 7-7 7',down:'m6 9 6 6 6-6',
 wave:'M2 11v2m4-6v10m4-14v18m4-15v12m4-9v6m4-5v4',
 sort:'M6 20V4l-4 4m4-4 4 4m8-4v16l-4-4m4 4 4-4',
 close:'M5 5l14 14M5 19 19 5',box:'m12 2 10 5v10l-10 5-10-5V7zM2 7l10 5 10-5M12 12v10M7 4.5l10 5',
 Усі:'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
 Аудіо:'M3 16v-4a9 9 0 1 1 18 0v4m-18-3h4v8H5q-2 0-2-2zm18 0h-4v8h2q2 0 2-2z',
 Ноутбуки:'M4 17V5h16v12M2 17h20v2H2z',
 Периферія:'M5 10a7 7 0 0 1 14 0v5a7 7 0 1 1-14 0zM12 6v4',
 Монітори:'M2 4h20v13H2zM12 17v4m-5 0h10',
 Гаджети:'M7 7h10q2 0 2 2v6q0 2-2 2H7q-2 0-2-2V9q0-2 2-2zM7 7l1-5h8l1 5M7 17l1 5h8l1-5'
};
const icon = k => '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="'+(Object.hasOwn(paths,k)?paths[k]:paths.box)+'"/></svg>';
document.querySelectorAll('[data-icon]').forEach(el=>el.innerHTML=icon(el.dataset.icon));
const esc = s => String(s).replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;').replaceAll('"','&quot;');
const money = n => n.toLocaleString('uk-UA',{maximumFractionDigits:2})+' ₴';
const modal=$('dialog'), toast=$('#toast');
let products=[], cart=[], users=[], uid=Number(localStorage.uid)||1, filter='', saved=false, timer, busy=false;
const favorites=()=>JSON.parse(localStorage['likes'+uid]||'[]');
const find=id=>products.find(p=>p.id===id);
function notify(message) {
 clearTimeout(timer);
 (modal.open?modal:document.body).append(toast);
 toast.textContent=message;
 timer=setTimeout(()=>toast.textContent='',3200);
}
function openPanel(title,html) {
 toast.textContent='';
 $('#modalTitle').textContent=title;
 $('#content').innerHTML=html;
 if (!modal.open) modal.showModal();
 modal.scrollTop=0;
}
async function api(url,method='GET',data) {
 const r=await fetch('/api/'+url,{method,headers:{'Content-Type':'application/json'},body:JSON.stringify(data)});
 const result=await r.json();
 if(!r.ok) throw Error(typeof result.detail==='string'?result.detail:'Перевірте введені дані');
 return result;
}
async function sync(){
 let [list,stock,profiles]=await Promise.all(['products','inventory','users'].map(url=>api(url)));
 users=profiles;
 if(!users.some(u=>u.id===uid)) uid=1;
 products=list.map(p=>({...p,stock:stock.find(x=>x.product_id===p.id)?.quantity||0}));
 cart=await api('cart/'+uid);
 render();
}
function art(p) {
 if(!p?.image) return '<span class="art fallback">'+icon('box')+'</span>';
 const n=p.image-1;
 return `<span class="art" style="--pos:${n%3*50}% ${Math.floor(n/3)*50}%"></span>`;
}
function render(){
 const query=$('#search').value.trim().toLowerCase(), likes=favorites();
 $('#count').textContent=cart.reduce((s,i)=>s+i.quantity,0);
 $('#hero').hidden=!!query||saved;
 $('#hero').style.display=$('#hero').hidden?'none':'flex';
 $('#title').textContent=saved?'Обране':query?'Пошук':'Каталог';
 $('[data-do="saved"]').classList.toggle('on',saved);
 $('[data-do="profile"]').title='Профіль · '+(users.find(u=>u.id===uid)?.name||'');
 const categories=['',...new Set(products.map(p=>p.category))];
 $('#filters').innerHTML=categories.map((c,i)=>`<button class="${filter===c?'on':''}" data-do="filter" data-id="${i}">${icon(c||'Усі')}${esc(c||'Усі товари')}</button>`).join('');
 const list=products.filter(p=>(!filter||p.category===filter)&&(!saved||likes.includes(p.id))&&
  [p.name,p.category,p.description].join(' ').toLowerCase().includes(query));
 const order=$('#sort').value;
 if(order!=='default') list.sort((a,b)=>order==='new'?b.id-a.id:order==='low'?a.price-b.price:b.price-a.price);
 $('#grid').innerHTML=list.map(p=>`<article>
  ${p.id===1||p.id===5?'<span class="tag new">NEW</span>':p.id===2||p.id===4?'<span class="tag">ХІТ</span>':''}
  <button class="heart ${likes.includes(p.id)?'on':''}" aria-label="Обране · ${esc(p.name)}" aria-pressed="${likes.includes(p.id)}" data-do="like" data-id="${p.id}">${icon('heart')}</button>
  <button class="pic" data-do="view" data-id="${p.id}" aria-label="Переглянути ${esc(p.name)}">${art(p)}</button>
  <div class="category">${esc(p.category)}</div>
  <button class="name" data-do="view" data-id="${p.id}">${esc(p.name)}</button>
  <p class="desc">${esc(p.description)}</p>
  <div class="row bottom"><span class="price">${money(p.price)}</span>
  <button class="buy" data-do="add" data-id="${p.id}" aria-label="У кошик · ${esc(p.name)}" ${p.stock?'':'disabled'}>${p.stock?icon('cart'):'Немає'}</button></div>
 </article>`).join('')||empty(saved&&!likes.length?'Ви ще не додали товарів до обраного':'Товарів не знайдено');
}
function empty(text){return `<div class="empty">${text}<button data-do="home">До каталогу ${icon('arrow')}</button></div>`}
function details(p){
 openPanel(p.name,`${art(p)}<div class="category">${esc(p.category)}</div><p>${esc(p.description)}</p>
 <div class="row"><span class="price">${money(p.price)}</span><span class="${p.stock?'good':'bad'}">${p.stock?'На складі · '+p.stock+' шт.':'Немає в наявності'}</span></div>
 <button class="primary" data-do="add" data-id="${p.id}" ${p.stock?'':'disabled'}>${icon('cart')} Додати в кошик</button>`);
}
function basket(){
 const total=cart.reduce((s,i)=>s+i.subtotal,0);
 openPanel('Кошик',!cart.length?empty('Ваш кошик порожній'):cart.map(i=>`
 <div class="line row">${art(i.product)}<div>
 <div class="row"><b>${esc(i.product.name)}</b><button data-do="delete" aria-label="Видалити" data-id="${i.id}">${icon('close')}</button></div>
 <div class="row"><div class="steps"><button data-do="less" data-id="${i.id}" ${i.quantity===1?'disabled':''}>−</button>${i.quantity}<button data-do="more" data-id="${i.id}">+</button></div>
 <strong>${money(i.subtotal)}</strong></div>
 <small class="${i.quantity>find(i.product_id).stock?'bad':''}">На складі · ${find(i.product_id).stock} шт.</small></div></div>`).join('')+`
 <div class="row"><button data-do="clear">Очистити</button><span class="price">${money(total)}</span></div>
 <small>Навчальна оплата без списання коштів. Профіль · ${esc(users.find(u=>u.id===uid).name)}</small>
 <button class="primary" data-do="checkout">Оформити замовлення ${icon('arrow')}</button>`);
}
function receipt(o){
 return `<div class="receipt"><div class="row"><h3>Замовлення №${o.id}</h3><span class="good">Оплачено</span></div>
 <small>${new Date(o.created_at).toLocaleString('uk-UA')}</small>
 ${o.items.map(i=>`<p class="row"><span>${esc(i.product_name)} × ${i.quantity}</span><b>${money(i.subtotal)}</b></p>`).join('')}
 <div class="row"><b>Разом</b><span class="price">${money(o.total)}</span></div>
 <small>Тестовий платіж · ${o.payment.payment_id}</small></div>`;
}
function profile(){
 openPanel('Профіль',`<label>Виберіть користувача<select id="user">${users.map(u=>`<option value="${u.id}" ${u.id===uid?'selected':''}>${esc(u.name)} · ${esc(u.email)}</option>`).join('')}</select></label>
 <button data-do="orders">Мої замовлення ${icon('arrow')}</button>
 <form id="register"><h3>Новий користувач</h3><label>Ім’я<input name="name" maxlength="60" required></label>
 <label>Електронна пошта<input name="email" type="email" maxlength="140" required></label><button class="primary">Створити профіль</button></form>`);
}
function manage(){
 openPanel('Керування магазином',`<form id="stock"><h3>Залишок на складі</h3>
 <select name="product_id" aria-label="Товар">${products.map(p=>`<option value="${p.id}">${esc(p.name)} · ${p.stock} шт.</option>`).join('')}</select>
 <label>Нова кількість<input name="quantity" type="number" min="0" max="1000000" required></label>
 <button>Оновити залишок</button></form>
 <form id="create"><h3>Новий товар</h3>
 <label>Назва<input name="name" maxlength="90" required></label><label>Категорія<input name="category" maxlength="40" value="Інше" required></label>
 <label>Опис<input name="description" maxlength="400"></label>
 <label>Ціна, ₴<input name="price" type="number" min="0.01" step="0.01" max="10000000" required></label>
 <label>Кількість<input name="quantity" type="number" min="0" max="1000000" required></label>
 <button class="primary">Додати товар</button></form>`);
}
async function run(task){
 if(busy)return;
 busy=true;
 try {await task()} catch(err){notify(err.message)} finally {busy=false}
}
document.addEventListener('submit',event=>{
 event.preventDefault();
 const fields=Object.fromEntries(new FormData(event.target));
 run(async()=>{
  if(event.target.id==='register'){
   uid=(await api('users','POST',fields)).id;
   localStorage.uid=uid; await sync(); modal.close(); notify('Профіль створено'); return;
  }
  let {quantity,product_id,...p}=fields;
  if(!product_id) product_id=(await api('products','POST',p)).id;
  await api('inventory','POST',{product_id,quantity}); await sync(); modal.close();
  filter=''; saved=false; $('#search').value=''; $('#sort').value='new'; render(); notify('Каталог оновлено');
 });
});
document.addEventListener('click',event=>{
 const btn=event.target.closest('[data-do]');
 if(!btn)return;
 const action=btn.dataset.do, id=Number(btn.dataset.id);
 run(async()=>{
  switch(action){
   case 'home': modal.close(); filter=''; saved=false; $('#search').value=''; render(); $('#catalog').scrollIntoView({behavior:'smooth'});break;
   case 'close': modal.close();break;
   case 'view': details(find(id));break;
   case 'profile': await sync();profile();break;
   case 'manage': await sync();manage();break;
   case 'filter': filter=['',...new Set(products.map(p=>p.category))][id]; render();break;
   case 'saved': saved=!saved; filter=''; $('#search').value=''; render();break;
   case 'like': {
    const arr=favorites();localStorage['likes'+uid]=JSON.stringify(arr.includes(id)?arr.filter(x=>x!==id):[...arr,id]);render();break;
   }
   case 'cart': await sync();basket();break;
   case 'add': await api('cart/items','POST',{user_id:uid,product_id:id,quantity:1});await sync();basket();break;
   case 'more':case 'less':case 'delete':{
    const quantity=cart.find(i=>i.id===id).quantity+(action==='more'?1:-1);
    await api('cart/items/'+id,action==='delete'?'DELETE':'PATCH',action==='delete'?undefined:{quantity});
    await sync();basket();break;
   }
   case 'clear':await api('cart/'+uid,'DELETE');await sync();basket();break;
   case 'checkout':{
    btn.disabled=true;btn.textContent='Оформлюємо…';
    try{
     const order=await api('orders','POST',{user_id:uid});
     await sync().catch(()=>{cart=[];render()});
     openPanel('Покупку завершено',receipt(order)+'<button class="primary" data-do="home">До каталогу</button>');
    }catch(e){await sync();basket();throw e}
    break;
   }
   case 'orders':{
    const orders=await api('users/'+uid+'/orders');
    openPanel('Мої замовлення',orders.map(receipt).join('')||empty('Замовлень ще немає'));break;
   }
  }
 });
});
document.addEventListener('change',e=>{
 if(e.target.id==='user')run(async()=>{uid=Number(e.target.value);localStorage.uid=uid;await sync();modal.close();notify('Профіль змінено')});
});
$('#search').oninput=render;
$('#sort').onchange=render;
document.onkeydown=e=>{if(e.key==='/'&&!modal.open&&e.target!==$('#search')){e.preventDefault();$('#search').focus()}};
modal.onclick=e=>{if(e.target!==modal)return;const r=modal.getBoundingClientRect();if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)modal.close()};
sync().catch(()=>$('#grid').innerHTML='<div class="empty">Не вдалося завантажити каталог. <a class="good" href="/">Повторити</a></div>');
