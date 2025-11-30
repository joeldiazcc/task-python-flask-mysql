(function(){
  const Core = {};
  Core.initTheme = function(){
    const btn = document.getElementById('themeToggle');
    if(!btn) return;
    const key='sm_theme';
    const stored = localStorage.getItem(key);
    if(stored==='dark') document.body.setAttribute('data-theme','dark');
    function apply(dark){
      if(dark){ document.body.setAttribute('data-theme','dark'); localStorage.setItem(key,'dark'); }
      else { document.body.removeAttribute('data-theme'); localStorage.removeItem(key); }
    }
    btn.addEventListener('click', ()=>{
      const dark = document.body.getAttribute('data-theme')==='dark';
      apply(!dark);
    });
    const icons = btn.querySelectorAll('svg');
    function sync(){ const dark = document.body.getAttribute('data-theme')==='dark'; if(icons[0]) icons[0].style.display = dark?'none':'inline'; if(icons[1]) icons[1].style.display = dark?'inline':'none'; }
    const obs = new MutationObserver(sync); obs.observe(document.body,{attributes:true,attributeFilter:['data-theme']}); sync();
  };
  Core.initNavbarPadding = function(){
    function adjust(){ const nav=document.querySelector('nav.navbar.fixed-top'); if(!nav) return; document.body.style.paddingTop = nav.offsetHeight + 'px'; }
    window.addEventListener('load', adjust); window.addEventListener('resize', adjust); adjust();
  };
  Core.initUiScale = function(){
    const btn = document.getElementById('uiScaleToggle'); if(!btn) return; const key='sm_ui_scale';
    const states=['normal','compact','ultra']; let saved = localStorage.getItem(key); if(!states.includes(saved)) saved='normal';
    const mapTxt = {normal:'A', compact:'A-', ultra:'A--'};
    function apply(st){ document.body.classList.remove('ui-compact','ui-ultra'); if(st==='compact') document.body.classList.add('ui-compact'); if(st==='ultra') document.body.classList.add('ui-ultra'); btn.textContent = mapTxt[st]; }
    apply(saved);
    btn.addEventListener('click', ()=>{ const idx=states.indexOf(saved); saved=states[(idx+1)%states.length]; apply(saved); try{ localStorage.setItem(key,saved);}catch(_){ } });
  };
  Core.initSidebar = function(){
    const toggle=document.getElementById('sidebarToggle');
    const backdrop=document.getElementById('sidebarBackdrop');
    const aside=document.querySelector('aside.sm-sidebar-fixed');
    const STORAGE_KEY='sm_sidebar_state';
    if(!toggle || !backdrop || !aside) return;
    let lastFocusedBeforeOpen = null;
    function focusableElems(){ return Array.from(aside.querySelectorAll('a,button,input,select,textarea,[tabindex]:not([tabindex="-1"])')).filter(el=> !el.disabled && el.offsetParent !== null); }
    function trap(e){
      if(e.key !== 'Tab') return; const f = focusableElems(); if(!f.length) return; const first=f[0], last=f[f.length-1]; if(e.shiftKey && document.activeElement===first){ e.preventDefault(); last.focus(); } else if(!e.shiftKey && document.activeElement===last){ e.preventDefault(); first.focus(); }
    }
    function open(){ document.body.classList.add('sidebar-open'); document.body.classList.remove('sidebar-collapsed'); try{ localStorage.setItem(STORAGE_KEY,'open'); }catch(_){ } lastFocusedBeforeOpen = document.activeElement; setTimeout(()=>{ const f=focusableElems(); if(f[0]) f[0].focus(); }, 60); document.addEventListener('keydown', trap); }
    function close(){ document.body.classList.remove('sidebar-open'); document.body.classList.add('sidebar-collapsed'); try{ localStorage.setItem(STORAGE_KEY,'collapsed'); }catch(_){ } document.removeEventListener('keydown', trap); if(lastFocusedBeforeOpen) lastFocusedBeforeOpen.focus(); }
    toggle.addEventListener('click', ()=>{ document.body.classList.contains('sidebar-open')? close() : open(); });
    backdrop.addEventListener('click', close);
    document.addEventListener('keydown', e=>{ if(e.key==='Escape' && document.body.classList.contains('sidebar-open')) close(); });
    function bindAutoClose(){ document.querySelectorAll('aside.sm-sidebar-fixed a').forEach(a=> a.addEventListener('click', ()=>{ if(window.innerWidth < 992) close(); })); }
    function initState(){
      if(window.innerWidth >= 992){ document.body.classList.remove('sidebar-collapsed','sidebar-open'); return; }
      let saved; try{ saved=localStorage.getItem(STORAGE_KEY); }catch(_){ }
      if(saved==='open') open(); else close();
    }
    window.addEventListener('load', ()=>{ initState(); bindAutoClose(); });
    window.addEventListener('resize', initState);
  };
  Core.initDesktopSidebarCollapse = function(){
    const btn = document.getElementById('desktopAsideToggle');
    if(!btn) return; 
    const KEY='sm_sidebar_desktop_collapsed';
    function apply(coll){
      document.body.classList.toggle('sidebar-collapsed-desktop', coll);
      try{ localStorage.setItem(KEY, coll? '1':'0'); }catch(_){ }
      btn.setAttribute('aria-pressed', coll? 'true':'false');
      const hideLabel = btn.querySelector('.lbl-hide');
      const showLabel = btn.querySelector('.lbl-show');
      if(hideLabel && showLabel){ hideLabel.style.display = coll? 'none':'inline'; showLabel.style.display = coll? 'inline':'none'; }
    }
    let saved=false; try{ saved = localStorage.getItem(KEY)==='1'; }catch(_){ }
    apply(saved);
    btn.addEventListener('click', ()=>{ apply(!document.body.classList.contains('sidebar-collapsed-desktop')); });
    function syncOnResize(){
      if(window.innerWidth < 992){
        document.body.classList.remove('sidebar-collapsed-desktop');
      } else {
        let s=false; try{ s = localStorage.getItem(KEY)==='1'; }catch(_){ }
        apply(s);
      }
    }
    window.addEventListener('resize', syncOnResize);
  };
  Core.initCalendarRedirect = function(){
    const link=document.getElementById('btnCalMain'); if(!link) return;
    link.addEventListener('click', function(e){
      try {
        const last = localStorage.getItem('sm_last_cal_view');
        if(last === 'week' && !window.location.pathname.includes('/calendar/semana')){
          e.preventDefault();
          window.location.href='/calendar/semana';
        }
      } catch(_){}
    });
  };
  Core.initCalendarViewPref = function(){
    const anchors = document.querySelectorAll('a[data-cal-view]');
    if(!anchors.length) return;
    anchors.forEach(a=>{
      a.addEventListener('click', ()=>{
        const v=a.getAttribute('data-cal-view');
        if(v==='week' || v==='month'){
          try { localStorage.setItem('sm_last_cal_view', v); } catch(_){}
        }
      });
    });
  };
  Core.initRefLegend = function(){
    if(!document.querySelector('.ref-badge')) return; 
    let btn=document.getElementById('refLegendBtn');
    if(!btn){
      const targetContainer = document.querySelector('aside.sm-sidebar-fixed .d-flex') || document.querySelector('aside.sm-sidebar-fixed');
      if(targetContainer){
        const group = document.createElement('div'); group.className='btn-group btn-group-sm ms-1';
        btn=document.createElement('button'); btn.id='refLegendBtn'; btn.type='button'; btn.className='btn btn-outline-secondary'; btn.textContent='Ref'; btn.title='Leyenda referencias';
        group.appendChild(btn); targetContainer.appendChild(group);
      }
    }
    if(!btn) return;
    let modal=document.getElementById('refLegendModal');
    if(!modal){
      modal=document.createElement('div'); modal.id='refLegendModal'; modal.className='ref-legend-modal'; modal.innerHTML=`<div class='ref-legend-backdrop'></div><div class='ref-legend-box small'>
        <h6 class='mb-2'>Referencias</h6>
        <ul class='list-unstyled mb-2'>
          <li><span class='ref-dot ref-v'></span> V: Fecha de vencimiento</li>
          <li><span class='ref-dot ref-p'></span> P: Fecha planificada</li>
          <li><span class='ref-dot ref-c'></span> C: Fecha de creación</li>
        </ul>
        <button type='button' class='btn btn-sm btn-soft-accent w-100' id='refLegendClose'>Cerrar</button>
      </div>`;
      document.body.appendChild(modal);
      const css = document.createElement('style'); css.textContent = `
        .ref-legend-modal{position:fixed;inset:0;z-index:2050;display:none;align-items:center;justify-content:center;}
        .ref-legend-modal.active{display:flex;}
        .ref-legend-modal .ref-legend-backdrop{position:absolute;inset:0;background:rgba(0,0,0,.35);}
        .ref-legend-modal .ref-legend-box{position:relative;background:#fff;border:1px solid var(--sm-border,#d6e2e2);padding:.75rem .9rem;border-radius:.6rem;min-width:230px;box-shadow:0 4px 18px rgba(0,0,0,.25);} 
        body[data-theme='dark'] .ref-legend-modal .ref-legend-box{background:#132225;border-color:#284446;color:#cfe5e4;}
        .ref-dot{display:inline-block;width:14px;height:14px;border-radius:50%;margin-right:.4rem;vertical-align:middle;border:1px solid #999;}
        .ref-dot.ref-v{background:#ffcc33;}
        .ref-dot.ref-p{background:#3399ff;}
        .ref-dot.ref-c{background:#999;}
      `; document.head.appendChild(css);
    }
    function open(){ modal.classList.add('active'); }
    function close(){ modal.classList.remove('active'); }
    btn.addEventListener('click', open);
    modal.addEventListener('click', e=>{ if(e.target.id==='refLegendClose' || e.target.classList.contains('ref-legend-backdrop')) close(); });
  };
  Core.recalcMonthSummary = function(){
    const cont=document.getElementById('monthSummary'); if(!cont) return;
    const counts={pendiente:0,en_progreso:0,bloqueada:0,completada:0};
    let overdue=0; const todayStr=new Date().toISOString().slice(0,10);
    document.querySelectorAll('.cal-task').forEach(t=>{ const st=t.getAttribute('data-estado'); if(counts[st]!==undefined) counts[st]++; const fv=t.getAttribute('data-fv'); if(fv && fv < todayStr && st!=='completada') overdue++; });
    cont.textContent = `P:${counts.pendiente} · Pro:${counts.en_progreso} · Bloq:${counts.bloqueada} · Comp:${counts.completada} · Venc:${overdue}`;
    const oc=document.getElementById('overdueCount'); if(oc) oc.textContent = overdue;
  };
  Core.updateMonthCellDensity = function(cell){
    if(!cell) return; const tasks = cell.querySelectorAll('.cal-task').length; cell.setAttribute('data-count', tasks);
    const densities=[0,1,2,3,4,5]; densities.forEach(d=> cell.classList.remove('density-'+d));
    let d=0; if(tasks>0) d=1; if(tasks>2) d=2; if(tasks>4) d=3; if(tasks>6) d=4; if(tasks>10) d=5; cell.classList.add('density-'+d);
    const header=cell.querySelector('header'); if(header){ let badge=header.querySelector('.cell-total-badge'); if(tasks>3){ if(!badge){ badge=document.createElement('span'); badge.className='badge bg-light text-dark border small cell-total-badge'; header.querySelector('.d-flex')?.prepend(badge); } badge.textContent=tasks; } else if(badge){ badge.remove(); } }
  };
  Core.recalcWeekTotal = function(){
    const el=document.getElementById('weekTotal'); if(!el) return; const tasks=[...document.querySelectorAll('.wk-task')]; const total=tasks.length; const todayStr=new Date().toISOString().slice(0,10); let overdue=0; tasks.forEach(t=>{ const fv=t.getAttribute('data-fv'); if(fv && fv < todayStr && t.getAttribute('data-estado')!=='completada') overdue++; }); el.textContent = `Total: ${total} tareas · Venc:${overdue}`; const oc=document.getElementById('overdueCount'); if(oc) oc.textContent = overdue; };
  Core.markPastDueTasks = function(show){
    const todayStr=new Date().toISOString().slice(0,10);
    document.querySelectorAll('.cal-task, .wk-task').forEach(t=>{
      const fv=t.getAttribute('data-fv'); const isPast = fv && fv < todayStr && t.getAttribute('data-estado')!=='completada';
      if(isPast){ t.classList.add('cal-past-due'); if(!/Tarea vencida/.test(t.title||'')) t.title=(t.title||'')+' (Tarea vencida)'; }
    });
    document.body.classList.toggle('hide-overdue', !show);
  };
  Core.initOverdueToggle = function(){
    if(!document.querySelector('.cal-task') && !document.querySelector('.wk-task')) return;
    let group = document.getElementById('overdueToggleGroup');
    if(!group){
      const aside = document.querySelector('aside.sm-sidebar-fixed'); if(!aside) return;
      const criterioBlock = aside.querySelector('.cal-criterion-group');
      group = document.createElement('div'); group.id='overdueToggleGroup'; group.className='d-flex align-items-center justify-content-between mt-2 small';
      group.innerHTML = `<button type="button" id="overdueToggleBtn" class="btn btn-outline-secondary btn-sm" style="font-size:.6rem;">Vencidas</button><span class="text-muted" style="font-size:.65rem;">(<span id="overdueCount">0</span>)</span>`;
      if(criterioBlock){ criterioBlock.parentElement.appendChild(group); }
      else aside.appendChild(group);
    }
    const btn=document.getElementById('overdueToggleBtn');
    const key='sm_show_overdue';
    let show=true; try{ show = localStorage.getItem(key)!=='0'; }catch(_){ }
    Core.markPastDueTasks(show);
    Core.recalcMonthSummary(); Core.recalcWeekTotal();
    function syncBtn(){ btn.classList.toggle('btn-secondary', show); btn.classList.toggle('btn-outline-secondary', !show); }
    syncBtn();
    btn.addEventListener('click', ()=>{ show=!show; try{ localStorage.setItem(key, show? '1':'0'); }catch(_){ } Core.markPastDueTasks(show); syncBtn(); });
  };
  Core.balanceWeekHeights = function(){
    const cols=[...document.querySelectorAll('.week-grid .day-col')]; if(!cols.length) return; cols.forEach(c=> c.style.minHeight='');
    if(window.innerWidth < 640) return; 
    let max=0; cols.forEach(c=>{ max=Math.max(max, c.scrollHeight); });
    cols.forEach(c=>{ c.style.minHeight = max + 'px'; });
  };
  window.SMCore = Core;
  document.addEventListener('DOMContentLoaded', function(){
    Core.initTheme();
    Core.initNavbarPadding();
    Core.initSidebar();
    Core.initUiScale();
    Core.initCalendarRedirect();
    Core.initRefLegend();
  Core.initOverdueToggle();
    Core.initDesktopSidebarCollapse();
    Core.initCalendarViewPref();
    Core.recalcMonthSummary();
    Core.recalcWeekTotal();
    Core.balanceWeekHeights();
    window.addEventListener('resize', Core.balanceWeekHeights);
  });
})();
