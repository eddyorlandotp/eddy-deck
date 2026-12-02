'use strict';
const $=s=>document.querySelector(s);

async function post(path,body){
  const response=await fetch(path,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)});
  let data={};
  try{data=await response.json();}catch{/* respuesta sin cuerpo */}
  if(!response.ok)throw new Error(data.error||'No se pudo completar. Intenta de nuevo.');
  return data;
}

function wire(form,errorBox,send){
  form.addEventListener('submit',async event=>{
    event.preventDefault();
    const button=form.querySelector('button[type=submit]');
    errorBox.textContent='';button.disabled=true;
    try{await send();location.replace('/');}
    catch(error){errorBox.textContent=error.message||'No se pudo conectar. Revisa tu internet.';button.disabled=false;}
  });
}

// El código de invitación viaja después de "#": el navegador no lo envía al pedir la página.
const code=new URLSearchParams(location.hash.slice(1)).get('code')||'';

if(location.pathname==='/invite'&&code){
  $('#login-form').hidden=true;$('#invite-form').hidden=false;
  document.title='Eddy Deck · Crea tu acceso';
  wire($('#invite-form'),$('#invite-error'),async()=>{
    const password=$('#invite-password').value;
    if(password!==$('#invite-repeat').value)throw new Error('Las dos contraseñas no coinciden.');
    await post('/web/invites/accept',{code,name:$('#invite-name').value,password});
  });
  $('#invite-name').focus();
}else{
  wire($('#login-form'),$('#login-error'),()=>post('/web/login',{name:$('#login-name').value,password:$('#login-password').value}));
  $('#login-name').focus();
}
