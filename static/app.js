const $ = s => document.querySelector(s);
const $$ = s => [...document.querySelectorAll(s)];
let currentConversation = null;
let profile = {name:'Student',email:'',level:'Student',language:'English'};
let sending = false;
let signedIn = false;
let sessionVersion = 0;
let attachedImageData = null;
const welcomeChatTemplate = $('.welcome-chat')?.cloneNode(true);
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
function toast(msg){const t=$('#toast');t.textContent=msg;t.classList.add('show');setTimeout(()=>t.classList.remove('show'),2600)}
async function api(url,opts={}){let r;try{r=await fetch(url,{credentials:'same-origin',...opts,headers:{'Content-Type':'application/json',...(opts.headers||{})}})}catch{throw new Error('Cannot reach HeyPoro. Start the server and open http://127.0.0.1:8001/')}let d;try{d=await r.json()}catch{d={detail:'Unexpected server response'}}if(!r.ok)throw new Error(d.detail||'Request failed');return d}
function initials(name){return (name||'S').trim().charAt(0).toUpperCase()||'S'}
function applyProfile(){const n=profile.name||'Student';$('#welcomeName').textContent=n.split(' ')[0];$('#sideName').textContent=n;$('#sideAvatar').textContent=initials(n);$('#topAvatar').textContent=initials(n);$('#profileAvatar').textContent=initials(n);$('#profileDisplayName').textContent=n;$('#chatLanguage').textContent=profile.language;}
function startNewChat(){currentConversation=null;const messages=$('#chatMessages');if(welcomeChatTemplate)messages.replaceChildren(welcomeChatTemplate.cloneNode(true));else messages.replaceChildren();}
function clearClientWorkspace(){startNewChat();attachedImageData=null;sending=false;$('#sendBtn').disabled=false;$('#messageInput').value='';$('#messageInput').style.height='auto';$('#imageInput').value='';$('#imagePreviewImg').removeAttribute('src');$('#imagePreview').hidden=true;}
async function loadProfile(){try{profile=await api('/api/profile');$('#profileName').value=profile.name;$('#profileEmail').value=profile.email;$('#profileLevel').value=profile.level;$('#profileLanguage').value=profile.language;$$('input[name="lang"]').forEach(x=>x.checked=x.value===profile.language);applyProfile()}catch(e){toast(e.message)}}
function navigate(page){$$('.page').forEach(p=>p.classList.toggle('active',p.id===`page-${page}`));$$('.nav-item').forEach(b=>b.classList.toggle('active',b.dataset.page===page));$('#crumbName').textContent=({dashboard:'Dashboard',chat:'AI Teacher',history:'History',profile:'Profile',language:'Language'})[page]||page;$('#sidebar').classList.remove('open');if(page==='history')loadHistory();if(page==='dashboard')loadDashboard();if(page==='chat')setTimeout(()=>$('#messageInput').focus(),100);window.scrollTo({top:0,behavior:'smooth'})}
document.addEventListener('click',e=>{if(e.target.closest('#newChatBtn'))startNewChat();const p=e.target.closest('[data-page]');if(p){navigate(p.dataset.page);return}const q=e.target.closest('[data-prompt]');if(q){startNewChat();navigate('chat');setTimeout(()=>{const input=$('#messageInput');input.value=q.dataset.prompt;input.focus();input.style.height='auto';input.style.height=input.scrollHeight+'px'},100)}});
$('#mobileMenu').addEventListener('click',()=>$('#sidebar').classList.toggle('open'));
function timeLabel(date){try{return new Date(date).toLocaleString([], {month:'short',day:'numeric',hour:'numeric',minute:'2-digit'})}catch{return ''}}
async function loadHistory(){try{const items=await api('/api/history');$('#historyCount').textContent=`${items.length} saved conversation${items.length===1?'':'s'}`;$('#historyList').innerHTML=items.length?items.map(x=>`<div class="history-item" data-open="${esc(x.id)}"><div class="history-icon">✳</div><div class="history-info"><b>${esc(x.title)}</b><small>Updated ${esc(timeLabel(x.updated_at))}</small></div><span class="history-date">${esc(timeLabel(x.created_at))}</span><button class="delete-btn" data-delete="${esc(x.id)}" title="Delete conversation">×</button></div>`).join(''):'<div class="empty-small">No conversations yet. Start by asking HeyPoro something!</div>';$('#historyList').querySelectorAll('[data-open]').forEach(el=>el.addEventListener('click',e=>{if(e.target.closest('[data-delete]'))return;openConversation(el.dataset.open)}));$('#historyList').querySelectorAll('[data-delete]').forEach(b=>b.addEventListener('click',async e=>{e.stopPropagation();if(confirm('Delete this conversation?')){try{const deletedId=b.dataset.delete;await api('/api/history/'+deletedId,{method:'DELETE'});if(currentConversation===deletedId)startNewChat();await loadHistory();await loadDashboard();toast('Conversation deleted')}catch(err){toast(err.message)}}}));}catch(e){toast(e.message)}}
async function loadDashboard(){try{const items=await api('/api/history');const total=items.length;let count=0;for(const x of items){try{const d=await api('/api/history/'+x.id);count+=d.messages.filter(m=>m.role==='user').length}catch{}}$('#questionCount').textContent=count;$('#sessionCount').textContent=total;$('#activityCount').textContent=total;$('#recentList').innerHTML=items.length?items.slice(0,4).map(x=>`<div class="recent-item" data-recent="${esc(x.id)}"><div class="recent-symbol">✳</div><div class="recent-info"><b>${esc(x.title)}</b><small>${esc(timeLabel(x.updated_at))}</small></div><span class="recent-arrow">↗</span></div>`).join(''):'<div class="empty-small">Your recent conversations will appear here.</div>';$$('[data-recent]').forEach(el=>el.addEventListener('click',()=>openConversation(el.dataset.recent)))}catch(e){console.error(e)}}
function addMessage(role,content,imageData=null){const welcome=$('.welcome-chat');if(welcome)welcome.remove();const row=document.createElement('div');row.className=`message-row ${role}`;row.innerHTML=`<div class="message-avatar">${role==='user'?'S':'✳'}</div><div class="message-bubble"></div>`;const bubble=row.querySelector('.message-bubble');bubble.textContent=content;if(imageData){const image=document.createElement('img');image.className='message-image';image.src=imageData;image.alt='Attached question photo';bubble.appendChild(image)}$('#chatMessages').appendChild(row);$('#chatMessages').scrollTop=$('#chatMessages').scrollHeight;return row}
async function openConversation(id){try{const d=await api('/api/history/'+id);currentConversation=id;$('#chatMessages').innerHTML='';d.messages.forEach(m=>addMessage(m.role,m.content));navigate('chat')}catch(e){toast(e.message)}}
async function sendMessage(text,imageData=null){
  if(sending||!signedIn||(!text.trim()&&!imageData))return;
  const version=sessionVersion;
  sending=true;$('#sendBtn').disabled=true;
  addMessage('user',text||'Please answer the question in this photo.',imageData);
  const typing=document.createElement('div');typing.className='typing';typing.textContent='HeyPoro is thinking…';$('#chatMessages').appendChild(typing);$('#chatMessages').scrollTop=$('#chatMessages').scrollHeight;
  try{
    const d=await api('/api/chat',{method:'POST',body:JSON.stringify({message:text,image_data:imageData,conversation_id:currentConversation,language:profile.language||'English',level:profile.level||'Student'})});
    if(!signedIn||version!==sessionVersion)return;
    currentConversation=d.conversation_id;typing.remove();addMessage('assistant',d.answer);
    if(imageData){attachedImageData=null;$('#imagePreview').hidden=true;$('#imagePreviewImg').removeAttribute('src')}
    loadDashboard();
  }catch(e){
    if(!signedIn||version!==sessionVersion)return;
    typing.remove();addMessage('assistant','Sorry — '+e.message);if(e.message.includes('API key'))toast('Add your Gemini API key in the .env file');
  }finally{
    if(version===sessionVersion){sending=false;$('#sendBtn').disabled=false;if(signedIn)$('#messageInput').focus()}
  }
}
$('#chatForm').addEventListener('submit',e=>{e.preventDefault();const input=$('#messageInput');const text=input.value.trim();if(!text&&!attachedImageData)return;const imageData=attachedImageData;input.value='';input.style.height='auto';sendMessage(text,imageData)});
$('#messageInput').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();$('#chatForm').requestSubmit()}});
$('#messageInput').addEventListener('input',e=>{e.target.style.height='auto';e.target.style.height=Math.min(e.target.scrollHeight,120)+'px'});
$('#profileForm').addEventListener('submit',async e=>{e.preventDefault();const data={name:$('#profileName').value.trim()||'Student',email:$('#profileEmail').value.trim(),level:$('#profileLevel').value,language:$('#profileLanguage').value};try{profile=await api('/api/profile',{method:'PUT',body:JSON.stringify(data)});$('#profileEmail').value=profile.email;applyProfile();$('#profileStatus').textContent='Saved successfully';toast('Profile updated')}catch(err){$('#profileStatus').textContent=err.message}});
$('#saveLanguage').addEventListener('click',async()=>{const lang=$('input[name="lang"]:checked')?.value||'English';try{profile=await api('/api/profile',{method:'PUT',body:JSON.stringify({...profile,language:lang})});$('#languageStatus').textContent='Language preference saved';applyProfile();toast('Language updated')}catch(e){$('#languageStatus').textContent=e.message}});
const authScreen = $('#authScreen');
const appShell = $('#appShell');
const authError = $('#authError');

function showAuth(mode='signin', message=''){
  signedIn=false;
  authScreen.hidden=false;
  appShell.hidden=true;
  $('#signInForm').hidden=mode!=='signin';
  $('#signUpForm').hidden=mode!=='signup';
  $('#resetForm').hidden=mode!=='reset';
  authError.textContent=message;
  $$('.auth-tabs [data-auth-mode]').forEach(button=>button.classList.toggle('active',button.dataset.authMode===mode));
}

function enterApp(){
  signedIn=true;
  sessionVersion++;
  authError.textContent='';
  authScreen.hidden=true;
  appShell.hidden=false;
  void loadProfile();
  void loadDashboard();
  void api('/api/health').then(h=>{if(!h.gemini_configured)toast('Add your Gemini API key to activate AI chat')}).catch(()=>{});
}

document.addEventListener('click',e=>{
  const modeButton=e.target.closest('[data-auth-mode]');
  if(modeButton)showAuth(modeButton.dataset.authMode);
});

$('#signInForm').addEventListener('submit',async e=>{
  e.preventDefault();
  authError.textContent='';
  const submitButton=$('#signInForm .auth-submit');
  const originalLabel=submitButton.textContent;
  submitButton.disabled=true;
  submitButton.textContent='Signing in…';
  try{
    await api('/api/auth/login',{method:'POST',body:JSON.stringify({email:$('#signInEmail').value,password:$('#signInPassword').value})});
    $('#signInPassword').value='';
    const session=await api('/api/auth/me');
    if(!session.authenticated)throw new Error('Sign-in worked, but the session was not saved. Reload this page and try again.');
    await enterApp();
  }catch(error){authError.textContent=error.message}
  finally{submitButton.disabled=false;submitButton.textContent=originalLabel}
});

$('#signUpForm').addEventListener('submit',async e=>{
  e.preventDefault();
  authError.textContent='';
  try{
    await api('/api/auth/signup',{method:'POST',body:JSON.stringify({name:$('#signUpName').value.trim(),email:$('#signUpEmail').value,password:$('#signUpPassword').value})});
    $('#signUpPassword').value='';
    await enterApp();
  }catch(error){authError.textContent=error.message}
});

$('#resetForm').addEventListener('submit',async e=>{
  e.preventDefault();
  authError.textContent='';
  try{
    const email=$('#resetEmail').value.trim();
    await api('/api/auth/reset-password',{method:'POST',body:JSON.stringify({email,password:$('#resetPassword').value})});
    $('#signInEmail').value=email;
    $('#resetPassword').value='';
    showAuth('signin','Password reset. Sign in with your new password.');
  }catch(error){authError.textContent=error.message}
});

$('#logoutBtn').addEventListener('click',async()=>{
  signedIn=false;
  sessionVersion++;
  clearClientWorkspace();
  try{await api('/api/auth/logout',{method:'POST'})}catch{}
  showAuth('signin');
});

async function init(){
  try{
    const session=await api('/api/auth/me');
    if(session.authenticated)await enterApp();
    else showAuth('signin');
  }catch{showAuth('signin')}
}
init();

const voiceButton = $('#voiceBtn');
const voiceHint = $('.composer-hint');
const defaultVoiceHint = voiceHint?.textContent || '';
const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;

if (voiceButton) {
  if (!SpeechRecognition) {
    voiceButton.addEventListener('click', () => toast('Voice input is not supported in this browser. Try Chrome or Edge.'));
  } else {
    const recognition = new SpeechRecognition();
    const input = $('#messageInput');
    let listening = false;
    let startingText = '';

    recognition.continuous = true;
    recognition.interimResults = true;

    recognition.onstart = () => {
      listening = true;
      voiceButton.classList.add('listening');
      voiceButton.setAttribute('aria-pressed', 'true');
      voiceButton.setAttribute('aria-label', 'Stop voice input');
      voiceButton.title = 'Stop voice input';
      voiceButton.querySelector('span').textContent = 'Stop';
      if (voiceHint) voiceHint.textContent = 'Listening… tap microphone to stop';
    };

    recognition.onresult = event => {
      const spokenText = Array.from(event.results, result => result[0].transcript).join(' ').trim();
      input.value = [startingText, spokenText].filter(Boolean).join(startingText ? ' ' : '');
      input.style.height = 'auto';
      input.style.height = `${Math.min(input.scrollHeight, 120)}px`;
    };

    recognition.onerror = event => {
      const messages = {
        'not-allowed': 'Allow microphone access in your browser, then try again.',
        'audio-capture': 'No microphone was found.',
        'language-not-supported': 'Speech recognition does not support the selected language here.',
        network: 'Voice recognition could not connect. Check your internet and try again.'
      };
      if (event.error !== 'no-speech') toast(messages[event.error] || 'Voice input failed. Please try again.');
    };

    recognition.onend = () => {
      listening = false;
      voiceButton.classList.remove('listening');
      voiceButton.setAttribute('aria-pressed', 'false');
      voiceButton.setAttribute('aria-label', 'Start voice input');
      voiceButton.title = 'Start voice input';
      voiceButton.querySelector('span').textContent = 'Voice';
      if (voiceHint) voiceHint.textContent = defaultVoiceHint;
    };

    voiceButton.addEventListener('click', () => {
      if (listening) {
        recognition.stop();
        return;
      }
      startingText = input.value.trim();
      recognition.lang = profile.language === 'English' ? 'en-US' : 'bn-BD';
      try {
        recognition.start();
      } catch {
        toast('Voice input is already starting. Try again in a moment.');
      }
    });
  }
}

const imageButton = $('#imageBtn');
const imageInput = $('#imageInput');
const imagePreview = $('#imagePreview');
const imagePreviewImg = $('#imagePreviewImg');

imageButton.addEventListener('click', () => imageInput.click());
imageInput.addEventListener('change', () => {
  const file = imageInput.files?.[0];
  imageInput.value = '';
  if (!file) return;
  const allowedTypes = new Set(['image/jpeg', 'image/png', 'image/webp', 'image/gif']);
  if (!allowedTypes.has(file.type)) {
    toast('Choose a JPG, PNG, WebP, or GIF image.');
    return;
  }
  if (file.size > 8 * 1024 * 1024) {
    toast('The image must be 8 MB or smaller.');
    return;
  }
  const reader = new FileReader();
  reader.onload = () => {
    if (typeof reader.result !== 'string') return;
    attachedImageData = reader.result;
    imagePreviewImg.src = attachedImageData;
    imagePreview.hidden = false;
  };
  reader.onerror = () => toast('Could not read that image. Please try another one.');
  reader.readAsDataURL(file);
});

$('#removeImage').addEventListener('click', () => {
  attachedImageData = null;
  imageInput.value = '';
  imagePreviewImg.removeAttribute('src');
  imagePreview.hidden = true;
});
