'use strict';
const $=s=>document.querySelector(s);

async function call(path,body){
  const options=body===undefined?{}:{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)};
  const response=await fetch(path,options);
  if(response.status===401&&path!=='/web/password'){location.replace('/login');throw new Error('Inicia sesión.');}
  let data={};
  try{data=await response.json();}catch{/* respuesta sin cuerpo */}
  if(!response.ok)throw new Error(data.error||'No se pudo completar. Intenta de nuevo.');
  return data;
}

// Todo texto que viene del servidor se escribe con textContent, nunca como HTML.
function el(tag,className,text){const node=document.createElement(tag);if(className)node.className=className;if(text!==undefined)node.textContent=text;return node;}

function row(title,detail,buttonText,onClick){
  const box=el('div','web-row');const info=el('div');
  info.append(el('strong','',title),el('small','',detail));box.append(info);
  if(buttonText){const button=el('button','secondary',buttonText);button.type='button';button.addEventListener('click',()=>onClick(button));box.append(button);}
  return box;
}

function remaining(expires){
  const hours=Math.max(0,Math.round((expires*1000-Date.now())/3600000));
  return hours<=1?'vence en menos de una hora':`vence en ${hours} horas`;
}

async function load(){
  const data=await call('/web/users');const me=data.me;
  $('#who').textContent=`Entraste como ${me.display} (${me.name}).`;
  if(me.role!=='owner')return;
  $('#people-section').hidden=false;
  const people=$('#people');people.replaceChildren();
  for(const user of data.users){
    const parts=[user.name,user.role==='owner'?'administra':'invitado',user.power?'con energía':'sin energía'];
    if(!user.active)parts.push('revocado desde la PC');
    else parts.push(user.sessions===1?'1 sesión abierta':`${user.sessions} sesiones abiertas`);
    const mine=user.id===me.id;
    people.append(row(user.display+(mine?' (tú)':''),parts.join(' · '),mine?'':'Quitar',async button=>{
      if(!confirm(`¿Quitar el acceso de ${user.display}? Se cierran sus sesiones de inmediato.`))return;
      button.disabled=true;
      try{await call('/web/users/remove',{id:user.id});await load();}
      catch(error){alert(error.message);button.disabled=false;}
    }));
  }
  const invites=$('#invites');invites.replaceChildren();
  for(const invite of data.invites){
    invites.append(row('Invitación para '+invite.display,`Pendiente · ${invite.power?'con energía':'sin energía'} · ${remaining(invite.expires)}`,'Cancelar',async button=>{
      button.disabled=true;
      try{await call('/web/invites/cancel',{id:invite.id});await load();}
      catch(error){alert(error.message);button.disabled=false;}
    }));
  }
}

$('#invite-form').addEventListener('submit',async event=>{
  event.preventDefault();const button=event.target.querySelector('button[type=submit]');
  $('#invite-error').textContent='';button.disabled=true;
  try{
    const invite=await call('/web/invites/create',{display:$('#invite-display').value,power:$('#invite-power').checked});
    // El código va después de "#" para que no quede en registros de servidores intermedios.
    $('#invite-url').value=`${location.origin}/invite#code=${invite.code}`;
    $('#invite-result').hidden=false;$('#invite-note').textContent='';
    $('#invite-share').hidden=!navigator.share;
    $('#invite-display').value='';$('#invite-power').checked=false;
    await load();
  }catch(error){$('#invite-error').textContent=error.message;}
  button.disabled=false;
});

$('#invite-copy').addEventListener('click',async()=>{
  const field=$('#invite-url');
  try{await navigator.clipboard.writeText(field.value);$('#invite-note').textContent='Enlace copiado.';}
  catch{field.select();$('#invite-note').textContent='Selecciona el enlace y cópialo.';}
});

$('#invite-share').addEventListener('click',async()=>{
  try{await navigator.share({title:'Invitación a Eddy Deck',url:$('#invite-url').value});}catch{/* se canceló */}
});

$('#password-form').addEventListener('submit',async event=>{
  event.preventDefault();const button=event.target.querySelector('button[type=submit]');
  $('#password-error').textContent='';$('#password-ok').textContent='';
  const next=$('#password-new').value;
  if(next!==$('#password-repeat').value){$('#password-error').textContent='Las dos contraseñas nuevas no coinciden.';return;}
  button.disabled=true;
  try{
    await call('/web/password',{current:$('#password-current').value,new:next});
    event.target.reset();$('#password-ok').textContent='Contraseña cambiada. Tus otras sesiones se cerraron.';
  }catch(error){$('#password-error').textContent=error.message;}
  button.disabled=false;
});

$('#logout').addEventListener('click',async()=>{
  try{await call('/web/logout',{});}catch{/* aunque falle, se vuelve a la entrada */}
  location.replace('/login');
});

load().catch(error=>{$('#who').textContent=error.message;});
