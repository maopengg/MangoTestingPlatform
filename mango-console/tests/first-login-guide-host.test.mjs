import test from 'node:test'
import assert from 'node:assert/strict'
import path from 'node:path'
import * as vue from 'vue'
import { harness, flush } from './helpers/case-details-harness.mjs'
import { loadModule } from './helpers/auth-config-harness.mjs'

function setup(t) {
  const previous = Object.fromEntries(['window','document','ResizeObserver','requestAnimationFrame','cancelAnimationFrame','getComputedStyle'].map(key=>[key,globalThis[key]]))
  let otherDialog = false, calls = 0
  const mounts = [], unmounts = []
  globalThis.window = { addEventListener() {}, removeEventListener() {}, innerWidth:1900, innerHeight:950 }
  globalThis.document = { hidden:false, activeElement:null, querySelectorAll:()=>otherDialog?[{getBoundingClientRect:()=>({width:10})}]:[], addEventListener(){},removeEventListener(){} }
  globalThis.ResizeObserver = class { observe(){} disconnect(){} }
  globalThis.requestAnimationFrame = ()=>0; globalThis.cancelAnimationFrame=()=>{}
  globalThis.getComputedStyle = ()=>({visibility:'visible'})
  const user = vue.reactive({userId:1,token:'token-a'}), prefs=vue.reactive({ready:true,configSnapshot:{code:200,data:[]}})
  const guide = vue.reactive({visible:false,checked:false,loading:false,saving:false,phase:'welcome',step:0,direction:'overview',
    initialize(snapshot,page){assert.equal(snapshot,undefined);assert.ok(page);if(this.checked || page==='mcp')return;calls++;this.checked=true},
    reset(){this.checked=false;this.visible=false},finish(){},start(){}})
  const menu=vue.reactive({getPermissionSideBar:[{path:'/index/home',meta:{title:'首页'}}]})
  const route=vue.reactive({path:'/index/home',fullPath:'/index/home'})
  const state=harness('MangoOnboardingHost','maybeStart,keyboard,panel,steps',{
    filename:path.resolve('src/components/overlays/MangoOnboardingHost.vue'),
    modules:{
      vue:{...vue,onMounted:fn=>mounts.push(fn),onBeforeUnmount:fn=>unmounts.push(fn)},
      'vue-router':{useRoute:()=>route,useRouter:()=>({push:async()=>{}})},
      '@/store/modules/user-onboarding':{default:()=>guide},'@/store/modules/user':{default:()=>user},
      '@/store/modules/user-preferences':{default:()=>prefs},'@/store/modules/permission':{default:()=>menu},
      '@/hooks/app/useDisplayDensity':{scaleDensityPixels:value=>value},
      '@/components/forms/site-search':loadModule('src/components/forms/site-search.ts'),
      '@/views/index/config':{homeLinks:{help:'https://example.com/help'}},
    },
  })
  t.after(()=>{unmounts.forEach(fn=>fn());state.close();Object.assign(globalThis,previous)})
  return {...state,user,prefs,guide,menu,route,calls:()=>calls,other:()=>{otherDialog=true},free:()=>{otherDialog=false},async mount(){mounts.forEach(fn=>fn());await flush()}}
}

test('clearing the guide re-arms it, but only returning home starts another check',async t=>{
  const h=setup(t);await h.mount();assert.equal(h.calls(),1)
  h.route.path='/personal/info';h.route.fullPath='/personal/info';await flush()
  h.guide.reset();await h.maybeStart();assert.equal(h.calls(),1)
  h.route.path='/index/home';h.route.fullPath='/index/home';await flush()
  assert.equal(h.calls(),2)
})

test('host waits for preferences and menus, initializes once, and resets on account change',async t=>{
  const h=setup(t);h.prefs.ready=false;await h.mount();assert.equal(h.calls(),0)
  h.prefs.ready=true;await flush();assert.equal(h.calls(),1)
  await h.maybeStart();assert.equal(h.calls(),1)
  h.prefs.ready=false;h.user.userId=2;await flush();assert.equal(h.calls(),1)
  h.prefs.ready=true;await flush();assert.equal(h.calls(),2)
  assert.equal(h.steps.value[0].title,'认识首页工作台')
})

test('another dialog postpones the first check without claiming eligibility',async t=>{
  const h=setup(t);h.other();await h.mount();assert.equal(h.calls(),0)
  h.free();await h.maybeStart();assert.equal(h.calls(),1)
})

test('typing into an existing form postpones welcome until the user leaves the field',async t=>{
  const h=setup(t);globalThis.document.activeElement={matches:()=>true}
  await h.mount();assert.equal(h.calls(),0)
  globalThis.document.activeElement=null;await h.maybeStart();assert.equal(h.calls(),1)
})

test('route changes select the corresponding UI guide and unsupported pages do not claim',async t=>{
  const h=setup(t);await h.mount()
  h.route.path='/uitest/page/index';h.route.fullPath='/uitest/page/index';await flush()
  assert.equal(h.calls(),2)
  assert.equal(h.steps.value[1].title,'维护页面对象')
  h.route.path='/personal/info';h.route.fullPath='/personal/info';await flush()
  assert.equal(h.calls(),2)
})

test('keyboard wraps focus inside the step controls and Escape ends the guide',t=>{
  const h=setup(t), focused=[], buttons=[{focus:()=>focused.push('first')},{focus:()=>focused.push('last')}]
  h.panel.value={querySelectorAll:()=>buttons}
  globalThis.document.activeElement=buttons[1]
  let prevented=0,closed=0
  h.keyboard({key:'Tab',preventDefault:()=>prevented++})
  h.guide.finish=()=>{closed++}
  h.keyboard({key:'Escape',preventDefault:()=>prevented++,stopPropagation(){}})
  assert.deepEqual(focused,['first']);assert.equal(closed,1);assert.equal(prevented,2)
})
