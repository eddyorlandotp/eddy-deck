'use strict';
// Solo se carga en el acceso web. Debe ejecutarse antes que app.js.
(()=>{
  // El panel espera un token de vinculación para arrancar. Aquí la identidad va en la cookie
  // de sesión (que JavaScript no puede leer), así que este valor es solo un marcador.
  sessionStorage.setItem('eddy-token','web');
  const original=window.fetch.bind(window);
  // Si la sesión venció o se quitó el acceso, se vuelve a la pantalla de entrada.
  window.fetch=async(input,init)=>{
    const response=await original(input,init);
    if(response.status===401){
      const url=new URL(typeof input==='string'?input:input.url,location.href);
      if(url.pathname.startsWith('/api/'))location.replace('/login');
    }
    return response;
  };
  // Lo que cada acceso no puede usar se oculta (web.css); el servidor lo rechaza de todos modos.
  original('/web/me').then(r=>r.ok?r.json():null).then(me=>{
    if(!me)return;
    document.documentElement.classList.toggle('web-guest',me.role!=='owner');
    document.documentElement.classList.toggle('web-no-power',!me.power);
  }).catch(()=>{});
  document.addEventListener('DOMContentLoaded',()=>{
    const bar=document.querySelector('.topbar');const settings=document.getElementById('settings-button');
    if(!bar||!settings)return;
    const link=document.createElement('a');
    link.href='/accesos';link.className='icon-button web-people';link.title='Accesos y sesión';
    link.setAttribute('aria-label','Accesos y sesión');
    link.innerHTML='<svg viewBox="0 0 24 24" aria-hidden="true"><circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/></svg>';
    bar.insertBefore(link,settings);
  });
})();
