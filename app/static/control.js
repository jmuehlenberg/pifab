(async function(){
  const grid = document.getElementById('grid');
  const status = document.getElementById('status');

  function setStatus(t){ status.textContent = t || ''; }
  function pill(on){ return `<span class="pill ${on?'on':'off'}">${on?'an':'aus'}</span>`; }
  async function fetchJSON(url, opts){ const r = await fetch(url, Object.assign({cache:'no-store'}, opts||{})); return r.json(); }

  async function refresh(){
    try{
      const [users, sessions, devs, live] = await Promise.all([
        fetchJSON('/api/users'),
        fetchJSON('/api/active_sessions'),
        fetchJSON('/api/devices'),
        fetchJSON('/api/mystrom_live')
      ]);

      const allowedKeys = new Set();
      for(const s of (sessions.active||[])){
        const u = users[s.uid]; if(!u) continue;
        const dmap = u.devices || {};
        for(const k in dmap) if(String(dmap[k])==='1') allowedKeys.add(String(k));
      }

      const ipByKey = {};
      for(const k in devs){
        const v = devs[k];
        if (v && typeof v === 'object'){ ipByKey[String(k)] = (v.ip||'').trim(); }
      }

      const rows = (live.devices||[]).filter(d => {
        const key = Object.keys(ipByKey).find(k => ipByKey[k] === d.ip);
        return key && allowedKeys.has(String(key));
      });

      grid.innerHTML = '';
      if (!rows.length){
        grid.innerHTML = '<div class="muted">Derzeit keine sichtbaren Geräte.</div>';
        setStatus('');
        return;
      }

      for(const d of rows){
        const key = Object.keys(ipByKey).find(k => ipByKey[k]===d.ip) || '?';
        const div = document.createElement('div');
        div.className = 'card-device';
        div.innerHTML = `
          <h4>${d.name}</h4>
          <div class="row small"><span>IP:</span><code>${d.ip}</code></div>
          <div class="row small"><span>Status:</span><span>${pill(!!d.relay)}</span></div>
          <div class="row small"><span>Leistung:</span><strong>${d.power ?? '–'}</strong> W</div>
          <div class="row">
            <button class="btn" data-key="${key}" data-ip="${d.ip}" data-state="1">Einschalten</button>
            <button class="btn" data-key="${key}" data-ip="${d.ip}" data-state="0">Ausschalten</button>
          </div>
        `;
        grid.appendChild(div);
      }

      grid.querySelectorAll('button[data-key]').forEach(btn=>{
        btn.onclick = async () => {
          const key = btn.getAttribute('data-key');
          const state = btn.getAttribute('data-state');
          setStatus(`Schalte Gerät ${key} → ${state==='1'?'an':'aus'} …`);
          try{
            const body = new URLSearchParams({id:key, state});
            const res = await fetchJSON('/api/mystrom_relay', {
              method:'POST',
              headers:{'Content-Type':'application/x-www-form-urlencoded'},
              body
            });
            if (!res.ok){
              setStatus(`Fehler: ${res.error||'unbekannt'}`);
            } else {
              setStatus(`OK: ${res.relay ? 'an' : 'aus'}`);
            }
          }catch(e){
            setStatus('Netzwerkfehler');
          }
          setTimeout(()=>setStatus(''),1000);
          refresh();
        };
      });

    }catch(e){
      setStatus('Fehler beim Laden.');
    }
  }

  setInterval(refresh, 1000);
  refresh();
})();
