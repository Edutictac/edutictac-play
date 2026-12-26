<script setup>
import {ref,onMounted,onBeforeUnmount} from 'vue';
import {optimizeImage,rasterizeSvg} from './model.js';
const props=defineProps({base:{type:String,required:true},t:{type:Function,required:true},language:{type:String,default:'es'},mode:{type:String,default:'image'},rebost:{type:Boolean,default:true},banks:{type:Boolean,default:false}});
const emit=defineEmits(['close','select']);
const dialog=ref(),closeButton=ref();
const sound=props.mode==='sound';
const source=ref(props.rebost?'rebost':'banks');
const collection=ref(sound?'effects':'catalog');
const providers=ref([]),provider=ref(''),bankEnvelope=ref(null),bankReady=ref(false);
const term=ref(''),items=ref([]),cursor=ref(''),loading=ref(false),error=ref(''),busyId=ref('');
const player=ref(),playingId=ref('');
const LIMIT=24,WAIT=20000;
function contentUrl(id){return props.base+'/api/rebost/items/'+id+'/content';}
function credit(item){return [item.attribution,item.license].filter(Boolean).join(' · ');}
function duration(value){return value?Math.max(1,Math.round(Number(value)/1000))+' s':'';}
function providerInfo(){return providers.value.find((entry)=>entry.id===provider.value)||{};}
// Cada consulta anul·la l'anterior: una resposta lenta d'un banc no pot
// aparéixer quan ja se n'ha triat un altre. Si no arriba res, s'avisa.
let request=0,controller=null,retry=()=>{};
async function query(path,failure,receive){
  const token=++request;controller?.abort();
  const own=controller=new AbortController();let expired=false;
  const timer=setTimeout(()=>{expired=true;own.abort();},WAIT);
  loading.value=true;error.value='';
  try{
    const response=await fetch(props.base+path,{cache:'no-store',signal:own.signal});
    const data=await response.json();
    if(!response.ok)throw Object.assign(new Error('bank'),{status:response.status});
    if(token===request)receive(data);
  }catch(problem){
    if(token===request)error.value=props.t(expired||problem.status===504?'banks.timeout':problem.status===429?'banks.rateLimited':failure);
  }finally{clearTimeout(timer);if(token===request)loading.value=false;}
  return token===request&&!error.value;
}
async function load(more=false){
  const params=new URLSearchParams({collection:collection.value,limit:String(LIMIT)});
  if(sound)params.set('type','sound');
  if(term.value.trim())params.set('q',term.value.trim());
  if(more&&cursor.value)params.set('cursor',cursor.value);
  retry=()=>load(more);
  await query('/api/rebost/items?'+params,'rebost.error',data=>{
    items.value=more?[...items.value,...data.items]:data.items;
    cursor.value=data.next_cursor||'';
  });
}
async function ensureProviders(){
  if(bankReady.value)return true;
  retry=loadBanks;
  return await query('/api/banks','banks.error',data=>{
    providers.value=data.providers||[];
    if(!provider.value)provider.value=providers.value[0]?.id||'';
    bankReady.value=true;
  });
}
async function loadBanks(){
  if(!await ensureProviders()||!provider.value)return;
  if(!term.value.trim()){items.value=[];bankEnvelope.value=null;return;}
  const params=new URLSearchParams({q:term.value.trim(),language:props.language==='va'?'ca':props.language||'es'});
  retry=loadBanks;
  await query('/api/banks/'+provider.value+'/search?'+params,'banks.error',data=>{
    items.value=data.items||[];
    bankEnvelope.value=data;
  });
}
function reset(){++request;controller?.abort();loading.value=false;cursor.value='';items.value=[];error.value='';bankEnvelope.value=null;}
async function changeSource(next){
  if(source.value===next)return;
  reset();source.value=next;
  if(next==='banks')await loadBanks();
  else await load();
}
function search(){reset();if(source.value==='banks')void loadBanks();else void load();}
function changeCollection(value){if(collection.value===value)return;collection.value=value;search();}
function changeProvider(){search();}
function playSound(item){
  if(!player.value)return;
  if(playingId.value===item.id){player.value.pause();playingId.value='';return;}
  player.value.src=contentUrl(item.id);playingId.value=item.id;
  player.value.play().catch(()=>{playingId.value='';});
}
function readAudio(blob){
  if(!['audio/ogg','audio/mpeg','audio/wav'].includes(blob.type)||blob.size>256*1024)return Promise.reject(new Error('audio'));
  return new Promise((resolve,reject)=>{const reader=new FileReader();reader.onload=()=>resolve(reader.result);reader.onerror=reject;reader.readAsDataURL(blob);});
}
async function choose(item){
  if(busyId.value)return;
  busyId.value=item.id;error.value='';
  const own=new AbortController(),timer=setTimeout(()=>own.abort(),WAIT);
  retry=()=>choose(item);
  try{
    const address=source.value==='banks'?item.content_url:contentUrl(item.id);
    const response=await fetch(address,{signal:own.signal});
    if(!response.ok)throw new Error('content');
    let blob=await response.blob();
    // Mulberry arriba com a SVG sanejat; les activitats només guarden imatges rasteritzades.
    if(!sound&&blob.type.split(';')[0]==='image/svg+xml')blob=await rasterizeSvg(blob);
    let data;
    if(sound)data=await readAudio(blob);
    else data=await optimizeImage(new File([blob],item.name||item.title||'rebost',{type:blob.type}));
    emit('select',{data,credit:source.value==='banks'?item.credit:credit(item),name:item.title||item.name||'',id:item.id});
  }catch{error.value=props.t(sound?'rebost.audioError':(source.value==='banks'?'banks.imageError':'rebost.imageError'));}
  finally{clearTimeout(timer);busyId.value='';}
}
function close(){if(dialog.value?.open)dialog.value.close();emit('close');}
function backdrop(event){if(event.target===dialog.value)close();}
onMounted(()=>{dialog.value?.showModal();closeButton.value?.focus();if(source.value==='banks')void loadBanks();else void load();});
onBeforeUnmount(()=>{++request;controller?.abort();if(dialog.value?.open)dialog.value.close();if(player.value)player.value.pause();});
</script>
<template>
 <dialog ref="dialog" class="rebost-dialog" aria-labelledby="rebostTitle" @cancel.prevent="close" @click="backdrop">
  <div class="rebost-head">
   <div>
    <p class="eyebrow">{{t('rebost.eyebrow')}}</p>
    <h2 id="rebostTitle">{{t(sound?'rebost.titleSounds':(source==='banks'?'banks.title':'rebost.titleImages'))}}</h2>
    <p class="muted">{{t(sound?'rebost.helpSounds':(source==='banks'?'banks.help':'rebost.helpImages'))}}</p>
   </div>
   <button ref="closeButton" type="button" class="button secondary" @click="close">{{t('rebost.close')}}</button>
  </div>
  <div v-if="!sound" class="rebost-sources">
   <button v-if="rebost" type="button" class="button secondary" :aria-pressed="source==='rebost'" @click="changeSource('rebost')">{{t('rebost.sourceRebost')}}</button>
   <button v-if="banks" type="button" class="button secondary" :aria-pressed="source==='banks'" @click="changeSource('banks')">{{t('banks.source')}}</button>
  </div>
  <form class="rebost-filters" @submit.prevent="search">
   <input v-model="term" type="search" :placeholder="t('rebost.searchPlaceholder')" :aria-label="t('rebost.search')">
   <button class="button secondary" type="submit">{{t('rebost.search')}}</button>
  </form>
  <div v-if="source==='rebost'" class="rebost-tabs" role="group" :aria-label="t('rebost.collection')">
   <template v-if="sound">
    <button type="button" class="button secondary" :aria-pressed="collection==='effects'" @click="changeCollection('effects')">{{t('rebost.effects')}}</button>
   </template>
   <template v-else>
    <button type="button" class="button secondary" :aria-pressed="collection==='catalog'" @click="changeCollection('catalog')">{{t('rebost.catalog')}}</button>
    <button type="button" class="button secondary" :aria-pressed="collection==='scratch'" @click="changeCollection('scratch')">{{t('rebost.scratch')}}</button>
   </template>
  </div>
  <div v-else class="rebost-bank-head">
   <label class="rebost-provider"><span>{{t('banks.provider')}}</span><select v-model="provider" @change="changeProvider"><option v-for="entry in providers" :key="entry.id" :value="entry.id">{{entry.name}}</option></select></label>
   <p class="rebost-bank-note">{{t('banks.note')}} <strong v-if="bankEnvelope&&!bankEnvelope.commercial_use">{{t('banks.nonCommercial')}}</strong><span v-if="providerInfo().license"> · {{providerInfo().license}}</span></p>
  </div>
  <div v-if="error" class="rebost-error" role="alert"><p class="error">{{error}}</p><button type="button" class="button secondary" :disabled="loading||!!busyId" @click="retry()">{{t('rebost.retry')}}</button></div>
  <p class="library-status" role="status">{{loading?t('rebost.loading'):error||items.length?'':t(source==='banks'&&!bankEnvelope?'banks.start':'rebost.empty')}}</p>
  <div class="rebost-grid">
   <article v-for="item in items" :key="item.id" class="rebost-card">
    <button v-if="sound" type="button" class="rebost-sound" :aria-label="t('rebost.play')+': '+item.name" :aria-pressed="playingId===item.id" @click="playSound(item)">
     <span aria-hidden="true">{{playingId===item.id?'❚❚':'▶'}}</span>
     <span>{{item.name}}</span>
    </button>
    <img v-else :src="source==='banks'?item.thumbnail_url:contentUrl(item.id)" :alt="item.title||item.name" loading="lazy">
    <p class="rebost-meta">{{sound?duration(item.duration_ms):(source==='banks'?item.title:item.name)}}</p>
    <p v-if="source==='banks'?item.credit:credit(item)" class="rebost-credit">{{source==='banks'?item.credit:credit(item)}}</p>
    <button type="button" class="button" :disabled="!!busyId" :aria-label="(busyId===item.id?t('rebost.loading'):t('rebost.pick'))+': '+(item.title||item.name)" @click="choose(item)">{{busyId===item.id?t('rebost.loading'):t('rebost.pick')}}</button>
   </article>
  </div>
  <div class="actions">
   <button v-if="source==='rebost'&&cursor" type="button" class="button secondary" :disabled="loading" @click="load(true)">{{t('rebost.more')}}</button>
  </div>
  <audio ref="player" hidden @ended="playingId=''"></audio>
 </dialog>
</template>
