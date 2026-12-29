if ('serviceWorker' in navigator) {
  window.addEventListener('load', () => {
    navigator.serviceWorker.register('./sw.js').catch(console.error);
  });
}

const DB_NAME = 'SigmaPulseDB';
const DB_VERSION = 1;
const STORE_NAME = 'entrevistas';
const SCRIPT_URL = 'https://script.google.com/macros/s/AKfycbyG50S0HMtQAthxcAx8dsecxojP4A1LTxMg6AdmMbeRZWQufLsRaVG7kqCX8KyefdjpRg/exec';
let db = null;
let startTime = Date.now();
let currentCoords = { lat: null, lng: null, accuracy: null };

function openDB() {
  return new Promise((resolve, reject) => {
    const req = indexedDB.open(DB_NAME, DB_VERSION);
    req.onupgradeneeded = (e) => {
      const database = e.target.result;
      if (!database.objectStoreNames.contains(STORE_NAME)) {
        database.createObjectStore(STORE_NAME, { keyPath: 'id' });
      }
    };
    req.onsuccess = (e) => {
      db = e.target.result;
      resolve(db);
    };
    req.onerror = (e) => reject(e.target.error);
  });
}

function saveInterview(record) {
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite');
    tx.objectStore(STORE_NAME).add(record);
    tx.oncomplete = () => resolve();
    tx.onerror = (e) => reject(e.target.error);
  });
}

function getAllInterviews() {
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readonly');
    const req = tx.objectStore(STORE_NAME).getAll();
    req.onsuccess = () => resolve(req.result);
    req.onerror = (e) => reject(e.target.error);
  });
}

function updateNetworkStatus() {
  const el = document.getElementById('network-status');
  if (navigator.onLine) {
    el.textContent = 'Online';
    el.className = 'badge online';
  } else {
    el.textContent = 'Offline (Salvo Local)';
    el.className = 'badge offline';
  }
}

function captureGPS() {
  const gpsEl = document.getElementById('gps-status');
  if (!navigator.geolocation) {
    gpsEl.textContent = 'GPS: Não suportado';
    return;
  }
  navigator.geolocation.getCurrentPosition(
    (pos) => {
      currentCoords = {
        lat: Number(pos.coords.latitude.toFixed(6)),
        lng: Number(pos.coords.longitude.toFixed(6)),
        accuracy: Math.round(pos.coords.accuracy)
      };
      gpsEl.textContent = `GPS: OK (±${currentCoords.accuracy}m)`;
    },
    () => {
      gpsEl.textContent = 'GPS: Sem permissão/sinal';
    },
    { enableHighAccuracy: true, timeout: 8000 }
  );
}

setInterval(() => {
  const elapsedSec = Math.floor((Date.now() - startTime) / 1000);
  const min = String(Math.floor(elapsedSec / 60)).padStart(2, '0');
  const sec = String(elapsedSec % 60).padStart(2, '0');
  document.getElementById('timer-display').textContent = `${min}:${sec}`;
}, 1000);

function showToast(msg) {
  const t = document.getElementById('toast');
  t.textContent = msg;
  t.style.display = 'block';
  setTimeout(() => { t.style.display = 'none'; }, 2800);
}

async function refreshStats() {
  const records = await getAllInterviews();
  document.getElementById('count-total').textContent = records.length;
  const pending = records.filter(r => !r.sincronizado).length;
  document.getElementById('count-pending').textContent = pending;

  const fem = records.filter(r => r.sexo === 'Feminino').length;
  const masc = records.filter(r => r.sexo === 'Masculino').length;
  document.getElementById('quota-hint').textContent = `Cota: Fem (${fem}) | Masc (${masc})`;
}

document.getElementById('survey-form').addEventListener('submit', async (e) => {
  e.preventDefault();
  const researcherInput = document.getElementById('pesquisador_id');
  const pesquisadorId = researcherInput.value.trim() || 'NAO-INFORMADO';
  localStorage.setItem('sigmaPulse_researcher', pesquisadorId);

  const formData = new FormData(e.target);
  const duracaoSegundos = Math.round((Date.now() - startTime) / 1000);

  const record = {
    id: crypto.randomUUID ? crypto.randomUUID() : `ent-${Date.now()}`,
    timestamp: new Date().toISOString(),
    pesquisador_id: pesquisadorId,
    duracao_segundos: duracaoSegundos,
    gps_lat: currentCoords.lat,
    gps_lng: currentCoords.lng,
    gps_precisao_m: currentCoords.accuracy,
    sincronizado: false,
    regiao: formData.get('regiao'),
    sexo: formData.get('sexo'),
    faixa_etaria: formData.get('faixa_etaria'),
    escolaridade: formData.get('escolaridade'),
    renda: formData.get('renda'),
    voto_espontaneo: formData.get('voto_espontaneo') || 'NS/NR',
    voto_estimulado: formData.get('voto_estimulado'),
    rejeicao: formData.get('rejeicao'),
    firmeza_voto: formData.get('firmeza_voto'),
    avaliacao_prefeito: formData.get('avaliacao_prefeito'),
    principal_problema: formData.get('principal_problema')
  };

  await saveInterview(record);
  await refreshStats();

  e.target.reset();
  startTime = Date.now();
  captureGPS();
  showToast('Entrevista salva offline com sucesso!');
});

function downloadFile(content, filename, type) {
  const blob = new Blob([content], { type });
  const url = URL.createObjectURL(blob);
  const a = document.createElement('a');
  a.href = url;
  a.download = filename;
  a.click();
  URL.revokeObjectURL(url);
}

document.getElementById('btn-export-json').addEventListener('click', async () => {
  const data = await getAllInterviews();
  if (!data.length) return showToast('Nenhuma entrevista para exportar.');
  downloadFile(JSON.stringify(data, null, 2), `sigma_pulse_municipal_${Date.now()}.json`, 'application/json');
});

document.getElementById('btn-export-csv').addEventListener('click', async () => {
  const data = await getAllInterviews();
  if (!data.length) return showToast('Nenhuma entrevista para exportar.');
  const headers = Object.keys(data[0]);
  const rows = data.map(row =>
    headers.map(h => `"${String(row[h] ?? '').replace(/"/g, '""')}"`).join(',')
  );
  const csv = [headers.join(','), ...rows].join('\n');
  downloadFile(csv, `sigma_pulse_municipal_${Date.now()}.csv`, 'text/csv;charset=utf-8;');
});
function markAsSynced(ids) {
  return new Promise((resolve, reject) => {
    const tx = db.transaction(STORE_NAME, 'readwrite');
    const store = tx.objectStore(STORE_NAME);
    ids.forEach((id) => {
      const req = store.get(id);
      req.onsuccess = () => {
        const rec = req.result;
        if (rec) {
          rec.sincronizado = true;
          store.put(rec);
        }
      };
    });
    tx.oncomplete = () => resolve();
    tx.onerror = (e) => reject(e.target.error);
  });
}

document.getElementById('btn-sync').addEventListener('click', async () => {
  if (!navigator.onLine) {
    return showToast('Sem internet. Conecte-se ao Wi-Fi ou 4G para sincronizar.');
  }

  const all = await getAllInterviews();
  const pending = all.filter(r => !r.sincronizado);
  if (!pending.length) {
    return showToast('Nenhuma entrevista pendente para enviar.');
  }

  const btn = document.getElementById('btn-sync');
  btn.disabled = true;
  btn.textContent = `Enviando ${pending.length} entrevista(s)...`;

  // Ajusta o campo "id" para "id_entrevista" esperado pelo Apps Script
  const payload = pending.map(r => ({
    ...r,
    id_entrevista: r.id
  }));

  try {
    await fetch(SCRIPT_URL, {
      method: 'POST',
      mode: 'no-cors', // Evita bloqueio de CORS do Google Apps Script
      headers: { 'Content-Type': 'text/plain;charset=utf-8' },
      body: JSON.stringify(payload)
    });

    await markAsSynced(pending.map(r => r.id));
    await refreshStats();
    showToast(`${pending.length} entrevista(s) enviada(s) para a planilha!`);
  } catch (err) {
    console.error(err);
    showToast('Erro ao sincronizar. Tente novamente.');
  } finally {
    btn.disabled = false;
    btn.textContent = 'Sincronizar com Nuvem (Google Sheets)';
  }
});
window.addEventListener('online', updateNetworkStatus);
window.addEventListener('offline', updateNetworkStatus);

(async () => {
  updateNetworkStatus();
  const savedResearcher = localStorage.getItem('sigmaPulse_researcher');
  if (savedResearcher) {
    document.getElementById('pesquisador_id').value = savedResearcher;
  }
  await openDB();
  await refreshStats();
  captureGPS();
})();
